"""Monitor mode panel for spectrum analyzer.

This panel provides real-time spectrum visualization with:
- Spectrum plot showing signal strength vs frequency
- Waterfall plot showing signal history over time
- Connection controls (Connect/Disconnect)
- Frequency tuning controls
- Channel selection
- Monitor mode (auto-tune to active signals)
- Modulation selection
"""

import logging

from bokeh.layouts import column, row
from bokeh.models import (
    Button,
    Div,
    Select,
    Slider,
    TabPanel,
    TextInput,
    Toggle,
)
from bokeh.plotting import figure

from quanshnoop.radio.bands import DEFAULT_SPAN_HZ, detect_band, get_scan_range
from quanshnoop.ui.modes import BaseModePanel
from quanshnoop.ui.state import SharedState

logger = logging.getLogger(__name__)


class MonitorPanel(BaseModePanel):
    """Panel for monitoring a single frequency with spectrum visualization."""

    def __init__(self, shared_state: SharedState) -> None:
        """
        Initialize the monitor panel.

        Args:
            shared_state: Shared state for cross-panel communication
        """
        super().__init__(shared_state)

        # UI widgets (initialized in build())
        self._freq_input: TextInput | None = None
        self._band_display: Div | None = None
        self._go_button: Button | None = None
        self._connect_button: Button | None = None
        self._disconnect_button: Button | None = None
        self._status_div: Div | None = None
        self._load_channels_button: Button | None = None
        self._channel_select: Select | None = None
        self._tune_button: Button | None = None
        self._monitor_toggle: Toggle | None = None
        self._monitor_threshold_slider: Slider | None = None
        self._monitor_status_div: Div | None = None
        self._blacklist_button: Button | None = None
        self._modulation_select: Select | None = None

        # Plot references
        self._spectrum_plot = None
        self._waterfall_plot = None

        # Subscribe to tune requests from other panels
        self._shared.subscribe("tune_request", self._on_tune_request)

    @property
    def title(self) -> str:
        """Tab title for this mode."""
        return "Monitor"

    def build(self) -> TabPanel:
        """
        Build and return the Bokeh TabPanel for this mode.

        Returns:
            Configured Bokeh TabPanel ready to be added to tabs
        """
        # Create spectrum plot using shared data source
        plot = figure(
            title="UV-K5 Spectrum Analyzer",
            x_axis_label="Frequency (MHz)",
            y_axis_label="Signal Strength (dBm)",
            height=400,
            tools="pan,box_zoom,wheel_zoom,reset,save",
            background_fill_color="#0d0d1a",
            border_fill_color="#1a1a2e",
            sizing_mode="stretch_width",
        )

        # Style the plot
        plot.title.text_color = "#eaeaea"
        plot.xaxis.axis_label_text_color = "#a0a0a0"
        plot.yaxis.axis_label_text_color = "#a0a0a0"
        plot.xaxis.major_label_text_color = "#a0a0a0"
        plot.yaxis.major_label_text_color = "#a0a0a0"
        plot.xgrid.grid_line_color = "#2a2a4a"
        plot.ygrid.grid_line_color = "#2a2a4a"
        plot.xaxis.axis_line_color = "#2a2a4a"
        plot.yaxis.axis_line_color = "#2a2a4a"

        # Set Y range for typical signal levels
        plot.y_range.start = -160
        plot.y_range.end = -30

        # Add spectrum line using shared data source
        if self._shared.spectrum_source:
            plot.line(
                "frequency",
                "dbm",
                source=self._shared.spectrum_source,
                line_width=2,
                line_color="#00ff88",
                alpha=0.8,
            )

            # Add filled area
            plot.varea(
                x="frequency",
                y1=-160,
                y2="dbm",
                source=self._shared.spectrum_source,
                fill_color="#00ff88",
                fill_alpha=0.2,
            )

        self._spectrum_plot = plot

        # Create waterfall plot (spectrogram)
        waterfall_plot = figure(
            title="Waterfall (Signal History)",
            x_axis_label="Frequency (MHz)",
            y_axis_label="Time (scans ago)",
            height=200,
            tools="pan,box_zoom,reset",
            background_fill_color="#0d0d1a",
            border_fill_color="#1a1a2e",
            x_range=plot.x_range,  # Link X axis to spectrum plot
            sizing_mode="stretch_width",
        )

        # Style waterfall plot
        waterfall_plot.title.text_color = "#eaeaea"
        waterfall_plot.xaxis.axis_label_text_color = "#a0a0a0"
        waterfall_plot.yaxis.axis_label_text_color = "#a0a0a0"
        waterfall_plot.xaxis.major_label_text_color = "#a0a0a0"
        waterfall_plot.yaxis.major_label_text_color = "#a0a0a0"
        waterfall_plot.xgrid.grid_line_color = "#2a2a4a"
        waterfall_plot.ygrid.grid_line_color = "#2a2a4a"
        waterfall_plot.xaxis.axis_line_color = "#2a2a4a"
        waterfall_plot.yaxis.axis_line_color = "#2a2a4a"

        # Add image glyph for waterfall using shared data source
        if self._shared.waterfall_source:
            waterfall_plot.image(
                image="image",
                x="x",
                y="y",
                dw="dw",
                dh="dh",
                source=self._shared.waterfall_source,
                palette="Viridis256",
            )

        # Set Y range for waterfall
        waterfall_plot.y_range.start = 0
        waterfall_plot.y_range.end = 100  # Default max rows

        self._waterfall_plot = waterfall_plot

        # Build control widgets
        controls = self._build_controls()

        # Layout: plots stacked above controls (all stretch to fill width)
        layout = column(
            plot,
            waterfall_plot,
            controls,
            sizing_mode="stretch_width",
        )

        return TabPanel(child=layout, title=self.title)

    def _build_controls(self) -> column:
        """Build and return the control panel widgets."""
        # Connection controls - no fixed widths
        self._connect_button = Button(
            label="Connect", button_type="success", sizing_mode="stretch_width"
        )
        self._connect_button.on_click(self._on_connect_click)

        self._disconnect_button = Button(
            label="Disconnect", button_type="danger", sizing_mode="stretch_width"
        )
        self._disconnect_button.on_click(self._on_disconnect_click)

        self._status_div = Div(
            text='<span style="color: #a0a0a0;">Status: Disconnected</span>',
            sizing_mode="stretch_width",
        )

        # Channel selection controls
        self._load_channels_button = Button(
            label="Load Channels", button_type="primary", sizing_mode="stretch_width"
        )
        self._load_channels_button.on_click(self._on_load_channels_click)

        self._channel_select = Select(
            title="Channel:",
            value="",
            options=[("", "-- Load channels first --")],
            sizing_mode="stretch_width",
        )

        self._tune_button = Button(
            label="Tune", button_type="warning", sizing_mode="stretch_width", disabled=True
        )
        self._tune_button.on_click(self._on_tune_channel_click)

        # Frequency input controls
        self._freq_input = TextInput(
            title="Center Frequency (MHz):",
            value="98.00000",
            sizing_mode="stretch_width",
        )
        self._freq_input.on_change("value", self._on_freq_change)

        self._go_button = Button(label="Go", button_type="success", sizing_mode="stretch_width")
        self._go_button.on_click(self._on_go_click)

        # Band display
        self._band_display = Div(
            text='<div style="padding: 8px; background: #2a2a4a; border-radius: 4px; font-size: 12px;">'
            "<strong>Band:</strong> FM Broadcast<br>"
            "<strong>Span:</strong> +/-500 kHz"
            "</div>",
            sizing_mode="stretch_width",
        )

        # Monitor Mode Controls
        self._monitor_toggle = Toggle(
            label="Monitor Mode", button_type="success", sizing_mode="stretch_width", active=False
        )
        self._monitor_toggle.on_click(self._on_monitor_toggle)

        self._monitor_threshold_slider = Slider(
            title="Threshold (dBm):",
            start=-160,
            end=-50,
            value=-100,
            step=1,
            sizing_mode="stretch_width",
        )
        self._monitor_threshold_slider.on_change("value", self._on_threshold_change)

        self._monitor_status_div = Div(
            text='<span style="color: #a0a0a0;">Monitor: Idle</span>',
            sizing_mode="stretch_width",
        )

        self._blacklist_button = Button(
            label="Blacklist", button_type="warning", sizing_mode="stretch_width", disabled=True
        )
        self._blacklist_button.on_click(self._on_blacklist_click)

        # Modulation Mode Controls
        self._modulation_select = Select(
            title="Modulation:",
            value="FM",
            options=["FM", "AM", "USB", "LSB"],
            sizing_mode="stretch_width",
        )
        self._modulation_select.on_change("value", self._on_modulation_change)

        # Build responsive grid layout - controls flow horizontally in rows
        # Row 1: Connection
        connection_section = column(
            Div(text="<b style='color: #eaeaea;'>Connection</b>", sizing_mode="stretch_width"),
            row(
                self._connect_button,
                self._disconnect_button,
                sizing_mode="stretch_width",
            ),
            self._status_div,
            sizing_mode="stretch_width",
        )

        # Row 2: Frequency
        frequency_section = column(
            Div(text="<b style='color: #eaeaea;'>Frequency</b>", sizing_mode="stretch_width"),
            row(
                self._freq_input,
                self._go_button,
                sizing_mode="stretch_width",
            ),
            self._band_display,
            sizing_mode="stretch_width",
        )

        # Row 3: Channels
        channels_section = column(
            Div(text="<b style='color: #eaeaea;'>Channels</b>", sizing_mode="stretch_width"),
            self._channel_select,
            row(
                self._load_channels_button,
                self._tune_button,
                sizing_mode="stretch_width",
            ),
            sizing_mode="stretch_width",
        )

        # Row 4: Monitor
        monitor_section = column(
            Div(text="<b style='color: #eaeaea;'>Monitor</b>", sizing_mode="stretch_width"),
            row(
                self._monitor_toggle,
                self._blacklist_button,
                sizing_mode="stretch_width",
            ),
            self._monitor_threshold_slider,
            self._monitor_status_div,
            sizing_mode="stretch_width",
        )

        # Row 5: Modulation
        modulation_section = column(
            Div(text="<b style='color: #eaeaea;'>Modulation</b>", sizing_mode="stretch_width"),
            self._modulation_select,
            sizing_mode="stretch_width",
        )

        # Arrange sections in a responsive grid (2-3 columns on wide screens)
        controls_row = row(
            connection_section,
            frequency_section,
            channels_section,
            monitor_section,
            modulation_section,
            sizing_mode="stretch_width",
        )

        return column(
            controls_row,
            sizing_mode="stretch_width",
        )

    def on_activate(self) -> None:
        """Called when this mode's tab becomes active."""
        logger.info("Monitor panel activated")

    def on_deactivate(self) -> None:
        """Called when switching away from this mode."""
        logger.info("Monitor panel deactivated")

    # --- Event handlers that publish to SharedState ---

    def _on_connect_click(self) -> None:
        """Handle Connect button click."""
        logger.info("Connect button clicked")
        self._shared.publish("connect_request")

    def _on_disconnect_click(self) -> None:
        """Handle Disconnect button click."""
        logger.info("Disconnect button clicked")
        self._shared.publish("disconnect_request")

    def _on_load_channels_click(self) -> None:
        """Handle Load Channels button click."""
        logger.info("Load Channels button clicked")
        self._shared.publish("load_channels_request")

    def _on_tune_channel_click(self) -> None:
        """Handle Tune button click for selected channel."""
        if not self._channel_select or not self._channel_select.value:
            return
        logger.info("Tune to channel: %s", self._channel_select.value)
        self._shared.publish("tune_channel_request", channel_label=self._channel_select.value)

    def _on_go_click(self) -> None:
        """Handle Go button click - tune to entered frequency."""
        logger.info("=== GO BUTTON CALLBACK FIRED ===")
        if not self._freq_input or not self._freq_input.value.strip():
            logger.warning("Go button: no freq_input or empty value")
            return

        try:
            freq_mhz = float(self._freq_input.value)
            freq_hz = int(freq_mhz * 1_000_000)

            if freq_hz <= 0:
                return

            # Get scan range for this frequency
            start_hz, end_hz = get_scan_range(freq_hz)

            logger.info("Go to frequency: %.5f MHz", freq_mhz)
            self._shared.publish(
                "frequency_change_request",
                center_hz=freq_hz,
                start_hz=start_hz,
                end_hz=end_hz,
            )

        except (ValueError, OverflowError):
            logger.warning("Invalid frequency input: %s", self._freq_input.value)

    def _on_freq_change(self, _attr: str, _old: str, new: str) -> None:
        """Update band display when frequency input changes."""
        if not new.strip():
            if self._band_display:
                self._band_display.text = (
                    '<div style="padding: 8px; background: #2a2a4a; border-radius: 4px; '
                    'font-size: 12px; color: #a0a0a0;">'
                    "<strong style='color: #eaeaea;'>Band:</strong> (Enter frequency)<br>"
                    "<strong style='color: #eaeaea;'>Span:</strong> +/-500 kHz"
                    "</div>"
                )
            return

        try:
            freq_mhz = float(new)
            freq_hz = int(freq_mhz * 1_000_000)

            band = detect_band(freq_hz)
            start_hz, end_hz = get_scan_range(freq_hz)
            span_hz = end_hz - start_hz

            if band:
                band_name = band.name
                half_span_khz = (span_hz / 2) / 1000
                display_text = (
                    '<div style="padding: 8px; background: #2a4a3a; '
                    'border: 1px solid #3a5a4a; border-radius: 4px; font-size: 12px;">'
                    f"<strong style='color: #eaeaea;'>Band:</strong> "
                    f"<span style='color: #00ff88;'>{band_name}</span><br>"
                    f"<strong style='color: #eaeaea;'>Span:</strong> "
                    f"<span style='color: #a0a0a0;'>+/-{half_span_khz:.0f} kHz</span>"
                    "</div>"
                )
            else:
                half_span_khz = (DEFAULT_SPAN_HZ / 2) / 1000
                display_text = (
                    '<div style="padding: 8px; background: #4a4a2a; '
                    'border: 1px solid #5a5a3a; border-radius: 4px; font-size: 12px;">'
                    "<strong style='color: #eaeaea;'>Band:</strong> "
                    "<span style='color: #ffcc00;'>Unknown</span><br>"
                    f"<strong style='color: #eaeaea;'>Span:</strong> "
                    f"<span style='color: #a0a0a0;'>+/-{half_span_khz:.0f} kHz (default)</span>"
                    "</div>"
                )

            if self._band_display:
                self._band_display.text = display_text

        except (ValueError, OverflowError):
            if self._band_display:
                self._band_display.text = (
                    '<div style="padding: 8px; background: #4a2a2a; '
                    'border: 1px solid #5a3a3a; border-radius: 4px; font-size: 12px;">'
                    "<strong style='color: #eaeaea;'>Band:</strong> "
                    "<span style='color: #ff6b6b;'>Invalid frequency</span><br>"
                    "<strong style='color: #eaeaea;'>Span:</strong> "
                    "<span style='color: #a0a0a0;'>N/A</span>"
                    "</div>"
                )

    def _on_monitor_toggle(self, active: bool) -> None:
        """Handle Monitor Mode toggle."""
        logger.info("Monitor mode toggle: %s", "ON" if active else "OFF")
        self._shared.publish("monitor_toggle_request", active=active)

    def _on_threshold_change(self, _attr: str, _old: float, new: float) -> None:
        """Handle threshold slider change."""
        logger.info("Monitor threshold changed to %.1f dBm", new)
        self._shared.publish("threshold_change_request", threshold_dbm=new)

    def _on_blacklist_click(self) -> None:
        """Handle Blacklist Current button click."""
        logger.info("Blacklist current frequency")
        self._shared.publish("blacklist_current_request")

    def _on_modulation_change(self, _attr: str, _old: str, new: str) -> None:
        """Handle modulation mode change."""
        logger.info("Modulation changed to %s", new)
        self._shared.publish("modulation_change_request", mode=new)

    # --- Event handlers for incoming events from SharedState ---

    def _on_tune_request(self, center_hz: int, **_kwargs) -> None:
        """Handle tune request from other panels (e.g., Memories).

        Note: switch_to_monitor is handled by SpectrumApp, not MonitorPanel.
        """
        freq_mhz = center_hz / 1_000_000
        if self._freq_input:
            self._freq_input.value = f"{freq_mhz:.5f}"
            # Trigger the frequency change handler to update band display
            self._on_freq_change("value", "", self._freq_input.value)
        logger.info("Tuned to %.5f MHz from tune_request", freq_mhz)

    # --- Public methods for SpectrumApp to update UI ---

    def update_status(self, message: str, color: str) -> None:
        """Update the status display."""
        if self._status_div:
            self._status_div.text = f'<span style="color: {color};">Status: {message}</span>'

    def update_monitor_status(self, message: str, color: str) -> None:
        """Update the monitor status display."""
        if self._monitor_status_div:
            self._monitor_status_div.text = (
                f'<span style="color: {color};">Monitor: {message}</span>'
            )

    def update_freq_display(self, freq_mhz: float) -> None:
        """Update the frequency input field."""
        if self._freq_input:
            self._freq_input.value = f"{freq_mhz:.5f}"

    def update_channel_list(self, options: list[tuple[str, str]]) -> None:
        """Update the channel dropdown options."""
        if self._channel_select:
            self._channel_select.options = options
            self._channel_select.value = ""
        if self._tune_button:
            self._tune_button.disabled = len(options) <= 1

    def set_blacklist_button_enabled(self, enabled: bool) -> None:
        """Enable or disable the blacklist button."""
        if self._blacklist_button:
            self._blacklist_button.disabled = not enabled

    def get_selected_channel(self) -> str:
        """Get the currently selected channel label."""
        if self._channel_select:
            return self._channel_select.value
        return ""
