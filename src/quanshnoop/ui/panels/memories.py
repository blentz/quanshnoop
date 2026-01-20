"""Memories mode panel for EEPROM channel browsing."""

import logging

from bokeh.layouts import column, row
from bokeh.models import (
    Button,
    ColumnDataSource,
    DataTable,
    Div,
    NumberFormatter,
    StringFormatter,
    TableColumn,
    TabPanel,
    TextInput,
)

from quanshnoop.radio.channels import Channel, get_valid_channels
from quanshnoop.ui.modes import BaseModePanel
from quanshnoop.ui.state import SharedState

logger = logging.getLogger(__name__)


class MemoriesPanel(BaseModePanel):
    """Panel for browsing and selecting EEPROM channels."""

    def __init__(self, shared_state: SharedState) -> None:
        """
        Initialize the memories panel.

        Args:
            shared_state: Shared state for cross-panel communication
        """
        super().__init__(shared_state)

        # UI widgets
        self._load_button: Button | None = None
        self._refresh_button: Button | None = None
        self._filter_input: TextInput | None = None
        self._channel_table: DataTable | None = None
        self._channel_source: ColumnDataSource | None = None
        self._selection_div: Div | None = None
        self._tune_button: Button | None = None
        self._status_div: Div | None = None

        # State
        self._channels: list[Channel] = []
        self._filtered_channels: list[Channel] = []

    @property
    def title(self) -> str:
        """Tab title for this mode."""
        return "Memories"

    def build(self) -> TabPanel:
        """Build and return the Bokeh TabPanel for this mode."""
        # Create load and refresh buttons
        self._load_button = Button(
            label="Load from Radio",
            button_type="primary",
            sizing_mode="stretch_width",
        )
        self._load_button.on_click(self._on_load_click)

        self._refresh_button = Button(
            label="Refresh",
            button_type="default",
            sizing_mode="stretch_width",
        )
        self._refresh_button.on_click(self._on_refresh_click)

        # Create filter input
        self._filter_input = TextInput(
            title="Filter:",
            placeholder="Search by name...",
            sizing_mode="stretch_width",
        )
        self._filter_input.on_change("value", self._on_filter_change)

        # Create controls row
        controls_row = row(
            self._load_button,
            self._refresh_button,
            self._filter_input,
            sizing_mode="stretch_width",
        )

        # Create status div
        self._status_div = Div(
            text="<b style='color: #eaeaea;'>Channels:</b> <span style='color: #a0a0a0;'>No channels loaded. Click 'Load from Radio' to begin.</span>",
            styles={"padding": "10px"},
            sizing_mode="stretch_width",
        )

        # Create channel data source and table
        self._channel_source = ColumnDataSource(
            data={
                "ch_num": [],
                "name": [],
                "rx_freq_mhz": [],
                "tx_freq_mhz": [],
                "mode": [],
            }
        )

        columns = [
            TableColumn(
                field="ch_num",
                title="CH",
                width=60,
                formatter=StringFormatter(),
            ),
            TableColumn(
                field="name",
                title="Name",
                width=120,
                formatter=StringFormatter(),
            ),
            TableColumn(
                field="rx_freq_mhz",
                title="RX Freq (MHz)",
                width=120,
                formatter=NumberFormatter(format="0.00000"),
            ),
            TableColumn(
                field="tx_freq_mhz",
                title="TX Freq (MHz)",
                width=120,
                formatter=NumberFormatter(format="0.00000"),
            ),
            TableColumn(
                field="mode",
                title="Mode",
                width=80,
                formatter=StringFormatter(),
            ),
        ]

        self._channel_table = DataTable(
            source=self._channel_source,
            columns=columns,
            height=400,
            selectable="checkbox",
            index_position=None,
            sizing_mode="stretch_width",
        )

        # Subscribe to row selection changes
        self._channel_source.selected.on_change("indices", self._on_row_select)

        # Create selection display and tune button
        self._selection_div = Div(
            text="<b style='color: #eaeaea;'>Selected:</b> <span style='color: #a0a0a0;'>None</span>",
            styles={"padding": "10px"},
            sizing_mode="stretch_width",
        )

        self._tune_button = Button(
            label="Tune to Monitor",
            button_type="success",
            sizing_mode="stretch_width",
            disabled=True,
        )
        self._tune_button.on_click(self._on_tune_click)

        selection_row = row(
            self._selection_div,
            self._tune_button,
            sizing_mode="stretch_width",
        )

        # Build layout
        layout = column(
            controls_row,
            self._status_div,
            self._channel_table,
            selection_row,
            sizing_mode="stretch_width",
        )

        return TabPanel(child=layout, title=self.title)

    def on_activate(self) -> None:
        """Called when this mode's tab becomes active."""
        logger.info("Memories panel activated")

    def on_deactivate(self) -> None:
        """Called when switching away from this mode."""
        logger.info("Memories panel deactivated")

    def _on_load_click(self) -> None:
        """Handle Load from Radio button click."""
        logger.info("Load from Radio clicked")

        # Check if connected to radio
        if not self._shared.is_connected or not self._shared.serial:
            self._update_status("Error: Not connected to radio", error=True)
            logger.warning("Cannot load channels: not connected to radio")
            return

        self._update_status("Loading channels from radio...")

        try:
            from quanshnoop.radio.channels import read_channels_sync  # noqa: PLC0415

            # Temporarily increase timeout for EEPROM reads
            original_timeout = self._shared.serial.timeout
            try:
                self._shared.serial.timeout = 2.0

                # Read all channels from EEPROM
                channels = read_channels_sync(
                    self._shared.serial,
                    progress_callback=self._on_load_progress,
                    timeout_per_read=2.0,
                )

                # Load channels into panel (this filters to valid channels automatically)
                self.load_channels(channels)

            finally:
                # Restore original timeout
                self._shared.serial.timeout = original_timeout

        except Exception as e:
            logger.exception("Failed to load channels")
            self._update_status(f"Error: {e}", error=True)

    def _on_load_progress(self, current: int, total: int) -> None:
        """
        Update status with loading progress.

        Args:
            current: Current progress (number of chunks read)
            total: Total progress (total chunks to read)
        """
        percent = int(current / total * 100)
        self._update_status(f"Loading channels... {percent}%")

    def _on_refresh_click(self) -> None:
        """Handle Refresh button click."""
        logger.info("Refresh clicked")
        self._update_channel_table()
        self._update_status(f"Refreshed - {len(self._filtered_channels)} channels displayed")

    def _on_filter_change(self, _attr: str, old: str, new: str) -> None:
        """
        Handle filter input change.

        Args:
            _attr: Attribute name ('value')
            old: Old filter text
            new: New filter text
        """
        logger.debug("Filter changed: %r -> %r", old, new)

        # Filter channels by name (case-insensitive)
        filter_text = new.lower().strip()
        if not filter_text:
            # No filter - show all valid channels
            self._filtered_channels = get_valid_channels(self._channels)
        else:
            # Filter by name or channel number
            self._filtered_channels = [
                ch
                for ch in get_valid_channels(self._channels)
                if filter_text in ch.display_name.lower() or filter_text in f"{ch.number + 1:03d}"
            ]

        self._update_channel_table()
        self._update_status(
            f"Channels ({len(self._filtered_channels)} matching filter):"
            if filter_text
            else f"Channels ({len(self._filtered_channels)} valid):"
        )

    def _on_row_select(self, _attr: str, old: list, new: list) -> None:
        """
        Handle row selection change.

        Args:
            _attr: Attribute name ('indices')
            old: Old selected indices
            new: New selected indices
        """
        logger.debug("Row selection changed: %r -> %r", old, new)

        if not new or not self._filtered_channels:
            # No selection
            self._update_selection(None)
            return

        # Get first selected row index
        selected_idx = new[0]
        if 0 <= selected_idx < len(self._filtered_channels):
            selected_channel = self._filtered_channels[selected_idx]
            self._update_selection(selected_channel)
        else:
            self._update_selection(None)

    def _on_tune_click(self) -> None:
        """Handle Tune to Monitor button click."""
        # Get selected channel
        if not self._channel_source or not self._channel_source.selected.indices:
            logger.warning("Tune clicked but no channel selected")
            return

        selected_idx = self._channel_source.selected.indices[0]
        if not (0 <= selected_idx < len(self._filtered_channels)):
            logger.warning("Tune clicked but invalid selection index: %d", selected_idx)
            return

        channel = self._filtered_channels[selected_idx]
        center_hz = channel.rx_frequency_hz

        logger.info(
            "Tuning to channel %d (%s) at %.5f MHz",
            channel.number + 1,
            channel.display_name,
            channel.frequency_mhz,
        )

        # Publish tune request event
        # The monitor panel will pick this up and switch to the frequency
        self._shared.publish(
            "tune_request",
            center_hz=center_hz,
            switch_to_monitor=True,
        )

    def _update_channel_table(self) -> None:
        """Update the channel table with current filtered channels."""
        if not self._channel_source:
            return

        # Build table data
        ch_nums = []
        names = []
        rx_freqs = []
        tx_freqs = []
        modes = []

        for ch in self._filtered_channels:
            ch_nums.append(f"{ch.number + 1:03d}")
            names.append(ch.display_name)
            rx_freqs.append(ch.frequency_mhz)

            # Calculate TX frequency (RX + offset)
            tx_freq_hz = ch.rx_frequency_hz + ch.tx_offset_hz
            tx_freqs.append(tx_freq_hz / 1_000_000.0)

            # Convert modulation to string
            mode_str = {0: "FM", 1: "AM", 2: "USB"}.get(ch.modulation, "??")
            modes.append(mode_str)

        # Update data source
        self._channel_source.data = {
            "ch_num": ch_nums,
            "name": names,
            "rx_freq_mhz": rx_freqs,
            "tx_freq_mhz": tx_freqs,
            "mode": modes,
        }

    def _update_selection(self, channel: Channel | None) -> None:
        """
        Update selection display and tune button state.

        Args:
            channel: Selected channel, or None if no selection
        """
        if not self._selection_div or not self._tune_button:
            return

        if channel is None:
            self._selection_div.text = (
                "<b style='color: #eaeaea;'>Selected:</b> <span style='color: #a0a0a0;'>None</span>"
            )
            self._tune_button.disabled = True
        else:
            self._selection_div.text = (
                f"<b style='color: #eaeaea;'>Selected:</b> "
                f"<span style='color: #00ff88;'>CH {channel.number + 1:03d} - "
                f"{channel.display_name} ({channel.frequency_mhz:.3f} MHz)</span>"
            )
            self._tune_button.disabled = False

    def _update_status(self, message: str, error: bool = False) -> None:
        """
        Update status message.

        Args:
            message: Status message to display
            error: Whether this is an error message (changes color)
        """
        if not self._status_div:
            return

        color = "#ff6b6b" if error else "#eaeaea"
        self._status_div.text = f"<b style='color: {color};'>{message}</b>"
        self._status_div.styles = {"padding": "10px"}

    def load_channels(self, channels: list[Channel]) -> None:
        """
        Load channels into the panel (can be called externally).

        Args:
            channels: List of Channel objects to display
        """
        logger.info("Loading %d channels into memories panel", len(channels))
        self._channels = channels
        self._filtered_channels = get_valid_channels(channels)

        # Reset filter
        if self._filter_input:
            self._filter_input.value = ""

        self._update_channel_table()
        self._update_status(f"Channels ({len(self._filtered_channels)} valid):")
        logger.info("Loaded %d valid channels", len(self._filtered_channels))
