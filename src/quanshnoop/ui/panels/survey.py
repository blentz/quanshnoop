"""Survey mode panel for range scanning."""

import logging
from datetime import datetime

from bokeh.layouts import column, row
from bokeh.models import (
    Button,
    Checkbox,
    ColumnDataSource,
    DataTable,
    Div,
    HoverTool,
    InlineStyleSheet,
    NumberFormatter,
    Select,
    TableColumn,
    TabPanel,
    TextInput,
)
from bokeh.plotting import figure

from quanshnoop.analyzer.peak_detector import PeakDetector
from quanshnoop.ui.modes import BaseModePanel
from quanshnoop.ui.state import SharedState

logger = logging.getLogger(__name__)


class SurveyPanel(BaseModePanel):
    """Panel for surveying frequency ranges and cataloging signals."""

    # Step size options in Hz
    STEP_OPTIONS = [
        ("6.25 kHz", 6250),
        ("12.5 kHz", 12500),
        ("25 kHz", 25000),
        ("50 kHz", 50000),
        ("100 kHz", 100000),
    ]

    # Threshold options in dB
    THRESHOLD_OPTIONS = [
        ("6 dB", 6.0),
        ("10 dB", 10.0),
        ("15 dB", 15.0),
        ("20 dB", 20.0),
    ]

    def __init__(self, shared_state: SharedState) -> None:
        """
        Initialize the survey panel.

        Args:
            shared_state: Shared state for cross-panel communication
        """
        super().__init__(shared_state)

        # UI widgets
        self._start_freq_input: TextInput | None = None
        self._end_freq_input: TextInput | None = None
        self._step_select: Select | None = None
        self._threshold_select: Select | None = None
        self._continuous_checkbox: Checkbox | None = None
        self._start_button: Button | None = None
        self._stop_button: Button | None = None
        self._clear_button: Button | None = None
        self._status_div: Div | None = None
        self._signal_table: DataTable | None = None
        self._signal_source: ColumnDataSource | None = None
        self._histogram_source: ColumnDataSource | None = None
        self._histogram_figure = None

        # Scanning state
        self._surveying = False
        self._continuous_mode = False
        self._current_pass = 0
        self._current_freq_hz: int = 0
        self._end_freq_hz: int = 0
        self._step_hz: int = 25000
        self._detector = PeakDetector()

        # Track seen frequencies for deduplication (separate from ColumnDataSource)
        self._seen_frequencies: dict[str, int] = {}  # freq_str -> index in table

        # Subscribe to events from bokeh_app
        self._shared.subscribe("survey_ready", self._on_survey_ready)
        self._shared.subscribe("survey_scan_result", self._on_survey_scan_result)
        self._shared.subscribe("survey_error", self._on_survey_error)

    @property
    def title(self) -> str:
        """Tab title for this mode."""
        return "Survey"

    def build(self) -> TabPanel:
        """
        Build and return the Bokeh TabPanel for this mode.

        Returns:
            Configured Bokeh TabPanel ready to be added to tabs
        """
        # Frequency range inputs
        self._start_freq_input = TextInput(
            title="Start (MHz):",
            placeholder="18",
            value="88",
            sizing_mode="stretch_width",
        )

        self._end_freq_input = TextInput(
            title="End (MHz):",
            placeholder="1300",
            value="108",
            sizing_mode="stretch_width",
        )

        # Step size selector
        self._step_select = Select(
            title="Step:",
            options=[label for label, _ in self.STEP_OPTIONS],
            value="25 kHz",
            sizing_mode="stretch_width",
        )

        # Threshold selector
        self._threshold_select = Select(
            title="Threshold:",
            options=[label for label, _ in self.THRESHOLD_OPTIONS],
            value="10 dB",
            sizing_mode="stretch_width",
        )

        # Continuous mode checkbox
        self._continuous_checkbox = Checkbox(
            label="Continuous",
            active=False,
        )

        # Control buttons
        self._start_button = Button(
            label="Start Survey",
            button_type="success",
            sizing_mode="stretch_width",
        )
        self._start_button.on_click(self._on_start_click)

        self._stop_button = Button(
            label="Stop",
            button_type="warning",
            sizing_mode="stretch_width",
            disabled=True,
        )
        self._stop_button.on_click(self._on_stop_click)

        self._clear_button = Button(
            label="Clear",
            button_type="default",
            sizing_mode="stretch_width",
        )
        self._clear_button.on_click(self._on_clear_click)

        # Controls row
        controls_row1 = row(
            self._start_freq_input,
            Div(text="to", styles={"padding": "25px 10px 0 10px"}),
            self._end_freq_input,
            self._step_select,
            sizing_mode="stretch_width",
        )

        controls_row2 = row(
            self._threshold_select,
            column(
                Div(text="", height=10),  # Spacer to align checkbox with buttons
                self._continuous_checkbox,
            ),
            self._start_button,
            self._stop_button,
            self._clear_button,
            sizing_mode="stretch_width",
        )

        # Status display
        self._status_div = Div(
            text='<div style="padding: 10px; background: #2a2a4a; '
            'border-radius: 4px; margin: 10px 0; color: #eaeaea;">Status: Ready</div>',
            sizing_mode="stretch_width",
        )

        # Signal table data source
        self._signal_source = ColumnDataSource(
            data={
                "frequency": [],
                "rssi": [],
                "snr": [],
                "hits": [],
                "last_seen": [],
            }
        )

        # Signal table columns
        columns = [
            TableColumn(
                field="frequency",
                title="Frequency",
                width=150,
            ),
            TableColumn(
                field="rssi",
                title="RSSI (dBm)",
                formatter=NumberFormatter(format="0.0"),
                width=120,
            ),
            TableColumn(
                field="snr",
                title="SNR (dB)",
                formatter=NumberFormatter(format="0.0"),
                width=120,
            ),
            TableColumn(
                field="hits",
                title="Hits",
                width=80,
            ),
            TableColumn(
                field="last_seen",
                title="Last Seen",
                width=150,
            ),
        ]

        # Dark theme CSS for the DataTable
        dark_table_css = InlineStyleSheet(
            css="""
            .slick-header-column {
                background-color: #2a2a4a !important;
                color: #eaeaea !important;
                border-color: #3a3a5a !important;
            }
            .slick-row {
                background-color: #1a1a2e !important;
                color: #eaeaea !important;
            }
            .slick-row.odd {
                background-color: #252540 !important;
            }
            .slick-row:hover {
                background-color: #3a3a5a !important;
            }
            .slick-cell {
                border-color: #3a3a5a !important;
                color: #eaeaea !important;
            }
            .slick-header {
                border-color: #3a3a5a !important;
            }
            .bk-data-table {
                background-color: #1a1a2e !important;
            }
            """
        )

        # Signal table
        self._signal_table = DataTable(
            source=self._signal_source,
            columns=columns,
            height=400,
            index_position=None,
            sizing_mode="stretch_width",
            stylesheets=[dark_table_css],
        )

        # Table header
        table_header = Div(
            text='<div style="padding: 5px; font-weight: bold; color: #eaeaea;">Detected Signals (0 found):</div>',
            sizing_mode="stretch_width",
        )

        # Histogram data source (shares frequency with signal table, but sorted for display)
        self._histogram_source = ColumnDataSource(
            data={
                "frequency": [],
                "frequency_mhz": [],  # Numeric for x-axis positioning
                "hits": [],
            }
        )

        # Histogram figure
        self._histogram_figure = figure(
            title="Signal Hits by Frequency",
            x_axis_label="Frequency (MHz)",
            y_axis_label="Hits",
            height=200,
            sizing_mode="stretch_width",
            tools="pan,wheel_zoom,box_zoom,reset",
            background_fill_color="#1a1a2e",
            border_fill_color="#1a1a2e",
        )

        # Style the histogram for dark theme
        self._histogram_figure.title.text_color = "#eaeaea"
        self._histogram_figure.xaxis.axis_label_text_color = "#eaeaea"
        self._histogram_figure.yaxis.axis_label_text_color = "#eaeaea"
        self._histogram_figure.xaxis.major_label_text_color = "#eaeaea"
        self._histogram_figure.yaxis.major_label_text_color = "#eaeaea"
        self._histogram_figure.xaxis.axis_line_color = "#3a3a5a"
        self._histogram_figure.yaxis.axis_line_color = "#3a3a5a"
        self._histogram_figure.xaxis.major_tick_line_color = "#3a3a5a"
        self._histogram_figure.yaxis.major_tick_line_color = "#3a3a5a"
        self._histogram_figure.xgrid.grid_line_color = "#2a2a4a"
        self._histogram_figure.ygrid.grid_line_color = "#2a2a4a"

        # Add bars - width in MHz units (adjust based on typical step size)
        self._histogram_figure.vbar(
            x="frequency_mhz",
            top="hits",
            width=0.5,  # Width in MHz
            source=self._histogram_source,
            fill_color="#00ff88",
            line_color="#00cc66",
            fill_alpha=0.7,
        )

        # Add hover tooltip
        hover = HoverTool(
            tooltips=[
                ("Frequency", "@frequency"),
                ("Hits", "@hits"),
            ],
            mode="vline",
        )
        self._histogram_figure.add_tools(hover)

        # Main layout
        layout = column(
            controls_row1,
            controls_row2,
            self._status_div,
            table_header,
            self._signal_table,
            self._histogram_figure,
            sizing_mode="stretch_width",
        )

        return TabPanel(child=layout, title=self.title)

    def on_activate(self) -> None:
        """Called when this mode's tab becomes active."""
        logger.info("Survey panel activated")

    def on_deactivate(self) -> None:
        """Called when switching away from this mode."""
        # Stop surveying if running
        if self._surveying:
            self._stop_survey()
        logger.info("Survey panel deactivated")

    def _on_start_click(self) -> None:
        """Handle Start Survey button click."""
        # Parse and validate frequency range
        try:
            if not self._start_freq_input or not self._end_freq_input:
                return

            start_mhz = float(self._start_freq_input.value)
            end_mhz = float(self._end_freq_input.value)

            # Convert to Hz
            start_hz = int(start_mhz * 1_000_000)
            end_hz = int(end_mhz * 1_000_000)

            # Validate range
            if start_hz >= end_hz:
                self._update_status(
                    "Error: Start frequency must be less than end frequency",
                    "error",
                )
                return

            # Validate radio frequency limits (18-1300 MHz)
            if start_hz < 18_000_000 or end_hz > 1_300_000_000:
                self._update_status(
                    "Error: Frequency must be between 18-1300 MHz",
                    "error",
                )
                return

            # Get step size
            step_hz = self._get_selected_step_size()

            # Get threshold
            threshold_db = self._get_selected_threshold()

            # Update detector threshold
            self._detector.threshold_db = threshold_db

            # Start survey
            self._start_survey(start_hz, end_hz, step_hz)

        except (ValueError, OverflowError) as e:
            self._update_status(f"Error: Invalid frequency values - {e}", "error")
            logger.error(f"Invalid frequency input: {e}")

    def _on_stop_click(self) -> None:
        """Handle Stop button click."""
        self._stop_survey()

    def _on_clear_click(self) -> None:
        """Handle Clear button click."""
        # Clear signal table
        if self._signal_source:
            self._signal_source.data = {
                "frequency": [],
                "rssi": [],
                "snr": [],
                "hits": [],
                "last_seen": [],
            }
        # Clear histogram
        if self._histogram_source:
            self._histogram_source.data = {
                "frequency": [],
                "frequency_mhz": [],
                "hits": [],
            }
        # Clear tracking dict
        self._seen_frequencies.clear()
        self._update_status("Cleared detected signals", "info")

    def _start_survey(self, start_hz: int, end_hz: int, step_hz: int) -> None:
        """
        Start surveying frequency range.

        Args:
            start_hz: Start frequency in Hz
            end_hz: End frequency in Hz
            step_hz: Step size in Hz
        """
        # Check connection via shared state
        if not self._shared.is_connected:
            self._update_status("Error: Not connected to radio", "error")
            return

        self._surveying = True
        self._current_freq_hz = start_hz
        self._end_freq_hz = end_hz
        self._step_hz = step_hz
        self._survey_start_hz = start_hz  # Store for progress calculation

        # Capture continuous mode setting at start
        self._continuous_mode = (
            self._continuous_checkbox.active if self._continuous_checkbox else False
        )
        self._current_pass = 1

        # Update button states
        if self._start_button:
            self._start_button.disabled = True
        if self._stop_button:
            self._stop_button.disabled = False

        # Update status
        freq_mhz = start_hz / 1_000_000
        self._update_status(f"Starting survey from {freq_mhz:.3f} MHz...", "scanning")

        logger.info(f"Started survey: {start_hz} Hz to {end_hz} Hz, step {step_hz} Hz")

        # Publish start request to bokeh_app
        self._shared.publish("survey_start_request")

    def _on_survey_ready(self) -> None:
        """Handle survey ready signal from bokeh_app."""
        if self._surveying:
            # Request first scan
            self._request_next_scan()

    def _on_survey_error(self, message: str) -> None:
        """Handle survey error from bokeh_app."""
        self._update_status(f"Error: {message}", "error")
        self._stop_survey()

    def _stop_survey(self) -> None:
        """Stop the survey."""
        self._surveying = False

        # Notify bokeh_app to stop survey mode
        self._shared.publish("survey_stop_request")

        # Update button states
        if self._start_button:
            self._start_button.disabled = False
        if self._stop_button:
            self._stop_button.disabled = True

        self._update_status("Stopped", "info")
        logger.info("Stopped survey")

    def _update_status(self, message: str, status_type: str = "info") -> None:
        """
        Update status display.

        Args:
            message: Status message to display
            status_type: Type of status (info, scanning, error)
        """
        if not self._status_div:
            return

        # Choose colors based on status type (dark theme)
        colors = {
            "info": ("#3a3a5a", "#eaeaea"),  # bg, text
            "scanning": ("#2a4a3a", "#00ff88"),  # green tint
            "error": ("#4a2a2a", "#ff6b6b"),  # red tint
        }
        bg_color, text_color = colors.get(status_type, ("#2a2a4a", "#eaeaea"))

        self._status_div.text = (
            f'<div style="padding: 10px; background: {bg_color}; '
            f'border-radius: 4px; margin: 10px 0; color: {text_color};">Status: {message}</div>'
        )

    def _add_detected_signal(
        self, freq_hz: int, rssi: float, snr: float, timestamp: datetime | None = None
    ) -> None:
        """
        Add or update a detected signal in the table.

        Args:
            freq_hz: Signal frequency in Hz
            rssi: Signal strength in dBm
            snr: Signal-to-noise ratio in dB
            timestamp: Detection timestamp (defaults to now)
        """
        if not self._signal_source:
            return

        if timestamp is None:
            timestamp = datetime.now()

        # Snap frequency to step grid to avoid duplicates from grid alignment differences
        # Round to nearest step size
        step_hz = self._step_hz if self._step_hz > 0 else 25000
        snapped_freq_hz = round(freq_hz / step_hz) * step_hz

        # Format frequency as MHz string
        freq_mhz = snapped_freq_hz / 1_000_000
        freq_str = f"{freq_mhz:.3f} MHz"

        # Format timestamp
        time_str = timestamp.strftime("%H:%M:%S")

        # Get current data as lists
        frequencies = list(self._signal_source.data["frequency"])
        rssi_values = list(self._signal_source.data["rssi"])
        snr_values = list(self._signal_source.data["snr"])
        hits = list(self._signal_source.data["hits"])
        last_seen = list(self._signal_source.data["last_seen"])

        # Check if signal already exists using our tracking dict
        # (ColumnDataSource data types can be unreliable for string comparison)
        if freq_str in self._seen_frequencies:
            # Update existing signal
            idx = self._seen_frequencies[freq_str]
            rssi_values[idx] = rssi
            snr_values[idx] = snr
            hits[idx] += 1
            last_seen[idx] = time_str
            logger.debug(f"Updated existing signal at {freq_str}, hits={hits[idx]}")
        else:
            # Add new signal
            idx = len(frequencies)
            self._seen_frequencies[freq_str] = idx
            frequencies.append(freq_str)
            rssi_values.append(rssi)
            snr_values.append(snr)
            hits.append(1)
            last_seen.append(time_str)
            logger.debug(f"Added new signal at {freq_str}")

        # Update the data source (triggers table refresh)
        self._signal_source.data = {
            "frequency": frequencies,
            "rssi": rssi_values,
            "snr": snr_values,
            "hits": hits,
            "last_seen": last_seen,
        }

        # Update histogram
        self._update_histogram(frequencies, hits)

    def _update_histogram(self, frequencies: list[str], hits: list[int]) -> None:
        """
        Update the histogram with current signal data.

        Args:
            frequencies: List of frequency strings (e.g., "146.520 MHz")
            hits: List of hit counts corresponding to each frequency
        """
        if not self._histogram_source:
            return

        if not frequencies:
            self._histogram_source.data = {
                "frequency": [],
                "frequency_mhz": [],
                "hits": [],
            }
            return

        # Parse frequency strings to numeric MHz values for x-axis positioning
        freq_mhz_values = []
        for freq_str in frequencies:
            # Parse "146.520 MHz" -> 146.520
            try:
                mhz = float(freq_str.replace(" MHz", ""))
                freq_mhz_values.append(mhz)
            except ValueError:
                freq_mhz_values.append(0.0)

        # Sort by frequency for better visualization
        sorted_data = sorted(zip(frequencies, freq_mhz_values, hits), key=lambda x: x[1])
        sorted_freqs, sorted_mhz, sorted_hits = zip(*sorted_data) if sorted_data else ([], [], [])

        self._histogram_source.data = {
            "frequency": list(sorted_freqs),
            "frequency_mhz": list(sorted_mhz),
            "hits": list(sorted_hits),
        }

    def _get_selected_step_size(self) -> int:
        """
        Get the currently selected step size in Hz.

        Returns:
            Step size in Hz
        """
        if not self._step_select:
            return 25000  # Default

        selected_label = self._step_select.value
        for label, value_hz in self.STEP_OPTIONS:
            if label == selected_label:
                return value_hz

        return 25000  # Default fallback

    def _get_selected_threshold(self) -> float:
        """
        Get the currently selected threshold in dB.

        Returns:
            Threshold in dB
        """
        if not self._threshold_select:
            return 10.0  # Default

        selected_label = self._threshold_select.value
        for label, value_db in self.THRESHOLD_OPTIONS:
            if label == selected_label:
                return value_db

        return 10.0  # Default fallback

    def _schedule_scan_chunk(self) -> None:
        """Schedule the next scan chunk - deprecated, use _request_next_scan."""
        # This method is kept for compatibility but now uses the event system
        self._request_next_scan()

    def _request_next_scan(self) -> None:
        """Request the next scan chunk from bokeh_app via events."""
        if not self._surveying:
            return

        # Check if we've finished the range
        if self._current_freq_hz > self._end_freq_hz:
            if self._continuous_mode:
                # Loop back to start for next pass
                self._current_pass += 1
                self._current_freq_hz = self._survey_start_hz
                logger.info(f"Starting pass {self._current_pass}")
                # Continue scanning - don't return
            else:
                # Single pass complete - stop
                self._surveying = False
                self._update_status("Survey complete!", "info")
                logger.info("Survey complete")

                # Notify bokeh_app to stop survey mode
                self._shared.publish("survey_stop_request")

                # Update button states
                if self._start_button:
                    self._start_button.disabled = False
                if self._stop_button:
                    self._stop_button.disabled = True
                return

        # Calculate scan parameters
        # Radio returns up to 81 points per scan centered on the frequency
        # We'll scan 81 points at a time, stepping through the range
        center_hz = self._current_freq_hz
        num_steps = 81  # Radio's maximum

        # Calculate progress - how far through the survey range are we?
        # Use the start frequency we stored when survey began
        start_hz = getattr(self, "_survey_start_hz", self._current_freq_hz)
        total_range = self._end_freq_hz - start_hz
        current_progress = self._current_freq_hz - start_hz
        progress_pct = int(current_progress / total_range * 100) if total_range > 0 else 0
        progress_pct = max(0, min(100, progress_pct))  # Clamp to 0-100

        # Update status
        freq_mhz = center_hz / 1_000_000
        if self._continuous_mode:
            self._update_status(
                f"Pass {self._current_pass}: {freq_mhz:.3f} MHz ({progress_pct}%)",
                "scanning",
            )
        else:
            self._update_status(
                f"Scanning {freq_mhz:.3f} MHz ({progress_pct}% complete)", "scanning"
            )

        # Store current scan parameters for processing the response
        self._pending_center_hz = center_hz
        self._pending_num_steps = num_steps

        # Publish scan request to bokeh_app
        self._shared.publish(
            "survey_scan_request",
            center_hz=center_hz,
            step_hz=self._step_hz,
            num_steps=num_steps,
        )

    def _on_survey_scan_result(self, rssi_values: list[int], dbm_values: list[float]) -> None:
        """Handle scan result from bokeh_app.

        Args:
            rssi_values: Raw RSSI values from scan
            dbm_values: Converted dBm values
        """
        if not self._surveying:
            return

        # Get the scan parameters we stored
        center_hz = getattr(self, "_pending_center_hz", self._current_freq_hz)
        num_steps = getattr(self, "_pending_num_steps", 81)

        # Process the response
        self._process_scan_response_from_event(rssi_values, dbm_values, center_hz, num_steps)

        # Move to next chunk
        self._current_freq_hz += num_steps * self._step_hz

        # Request next scan (small delay to prevent overwhelming)
        self._request_next_scan()

    def _process_scan_response_from_event(
        self, rssi_values: list[int], dbm_values: list[float], center_hz: int, num_steps: int
    ) -> None:
        """
        Process scan results received via event.

        Args:
            rssi_values: Raw RSSI values
            dbm_values: Converted dBm values
            center_hz: Center frequency that was scanned
            num_steps: Number of frequency steps in scan
        """
        if not rssi_values:
            return

        # Generate frequency list
        # Scan is centered on center_hz with num_steps points
        start_freq_hz = center_hz - (num_steps * self._step_hz // 2)
        frequencies_hz = [start_freq_hz + i * self._step_hz for i in range(len(rssi_values))]

        # Run peak detection
        peaks = self._detector.detect(frequencies_hz, dbm_values)

        # Add detected peaks to signal table
        timestamp = datetime.now()
        for peak in peaks:
            self._add_detected_signal(
                freq_hz=peak.frequency_hz,
                rssi=peak.rssi_dbm,
                snr=peak.snr_db,
                timestamp=timestamp,
            )
            # Persist to database
            self._shared.publish(
                "persist_signal",
                frequency_hz=peak.frequency_hz,
                rssi_dbm=peak.rssi_dbm,
                noise_floor_dbm=peak.noise_floor_dbm,
                bucket_size_hz=self._step_hz,
            )

        logger.debug(f"Processed {len(rssi_values)} points, detected {len(peaks)} peaks")
