"""Tests for MemoriesPanel UI component."""

from bokeh.models import Button, ColumnDataSource, DataTable, Div, TabPanel, TextInput

from quanshnoop.radio.commands import Channel
from quanshnoop.ui.panels.memories import MemoriesPanel
from quanshnoop.ui.state import SharedState


class TestMemoriesPanel:
    """Test MemoriesPanel implementation."""

    def test_instantiation(self) -> None:
        """MemoriesPanel can be instantiated with SharedState."""
        state = SharedState()
        panel = MemoriesPanel(state)

        assert panel is not None
        assert panel._shared is state

    def test_title(self) -> None:
        """MemoriesPanel.title returns 'Memories'."""
        state = SharedState()
        panel = MemoriesPanel(state)

        assert panel.title == "Memories"

    def test_build_returns_tab_panel(self) -> None:
        """MemoriesPanel.build() returns a TabPanel."""
        state = SharedState()
        panel = MemoriesPanel(state)

        result = panel.build()

        assert isinstance(result, TabPanel)
        assert result.title == "Memories"

    def test_build_creates_widgets(self) -> None:
        """MemoriesPanel.build() creates all required widgets."""
        state = SharedState()
        panel = MemoriesPanel(state)

        panel.build()

        # Check that all widgets are created
        assert panel._load_button is not None
        assert isinstance(panel._load_button, Button)
        assert panel._refresh_button is not None
        assert isinstance(panel._refresh_button, Button)
        assert panel._filter_input is not None
        assert isinstance(panel._filter_input, TextInput)
        assert panel._channel_table is not None
        assert isinstance(panel._channel_table, DataTable)
        assert panel._channel_source is not None
        assert isinstance(panel._channel_source, ColumnDataSource)
        assert panel._selection_div is not None
        assert isinstance(panel._selection_div, Div)
        assert panel._tune_button is not None
        assert isinstance(panel._tune_button, Button)
        assert panel._status_div is not None
        assert isinstance(panel._status_div, Div)

    def test_load_button_configured(self) -> None:
        """Load button should be properly configured."""
        state = SharedState()
        panel = MemoriesPanel(state)

        panel.build()

        assert panel._load_button is not None
        assert panel._load_button.label == "Load from Radio"
        assert panel._load_button.button_type == "primary"

    def test_filter_input_configured(self) -> None:
        """Filter input should be properly configured."""
        state = SharedState()
        panel = MemoriesPanel(state)

        panel.build()

        assert panel._filter_input is not None
        assert panel._filter_input.title == "Filter:"
        assert panel._filter_input.placeholder == "Search by name..."

    def test_tune_button_initially_disabled(self) -> None:
        """Tune button should be disabled initially."""
        state = SharedState()
        panel = MemoriesPanel(state)

        panel.build()

        assert panel._tune_button is not None
        assert panel._tune_button.disabled is True

    def test_on_activate_callable(self) -> None:
        """on_activate() should be callable without error."""
        state = SharedState()
        panel = MemoriesPanel(state)

        # Should not raise
        panel.on_activate()

    def test_on_deactivate_callable(self) -> None:
        """on_deactivate() should be callable without error."""
        state = SharedState()
        panel = MemoriesPanel(state)

        # Should not raise
        panel.on_deactivate()


class TestLoadChannels:
    """Test load_channels functionality."""

    def test_load_channels_populates_table(self) -> None:
        """load_channels() populates the channel table."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Create test channels
        channels = [
            Channel(
                number=0,
                rx_frequency_hz=146_520_000,
                tx_offset_hz=0,
                name="SIMPLEX",
                band=3,
                modulation=0,
            ),
            Channel(
                number=4,
                rx_frequency_hz=146_940_000,
                tx_offset_hz=-600_000,
                name="REPEATER1",
                band=3,
                modulation=0,
            ),
        ]

        panel.load_channels(channels)

        # Check that table is populated
        assert panel._channel_source is not None
        data = panel._channel_source.data

        assert len(data["ch_num"]) == 2
        assert data["ch_num"][0] == "001"
        assert data["ch_num"][1] == "005"
        assert data["name"][0] == "SIMPLEX"
        assert data["name"][1] == "REPEATER1"

    def test_load_channels_filters_invalid(self) -> None:
        """load_channels() filters out invalid channels."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Create channels - mix of valid and invalid
        channels = [
            Channel(
                number=0,
                rx_frequency_hz=146_520_000,
                name="VALID1",
                band=3,
            ),
            Channel(
                number=1,
                rx_frequency_hz=0,  # Invalid - empty
                name="",
                band=15,
            ),
            Channel(
                number=2,
                rx_frequency_hz=444_700_000,
                name="VALID2",
                band=5,
            ),
        ]

        panel.load_channels(channels)

        # Should only show 2 valid channels
        assert panel._channel_source is not None
        data = panel._channel_source.data

        assert len(data["ch_num"]) == 2
        assert data["name"][0] == "VALID1"
        assert data["name"][1] == "VALID2"

    def test_load_channels_calculates_tx_frequency(self) -> None:
        """load_channels() correctly calculates TX frequency."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Create channel with offset
        channels = [
            Channel(
                number=0,
                rx_frequency_hz=146_940_000,  # 146.940 MHz
                tx_offset_hz=-600_000,  # -0.6 MHz offset
                name="REPEATER",
                band=3,
            ),
        ]

        panel.load_channels(channels)

        # Check TX frequency calculation
        assert panel._channel_source is not None
        data = panel._channel_source.data

        # RX = 146.940, TX = 146.940 - 0.6 = 146.340
        assert data["rx_freq_mhz"][0] == 146.940
        assert data["tx_freq_mhz"][0] == 146.340

    def test_load_channels_converts_modulation(self) -> None:
        """load_channels() converts modulation codes to strings."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Create channels with different modulations
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, band=3, modulation=0),  # FM
            Channel(number=1, rx_frequency_hz=7_200_000, band=1, modulation=1),  # AM
            Channel(number=2, rx_frequency_hz=14_200_000, band=2, modulation=2),  # USB
        ]

        panel.load_channels(channels)

        # Check mode strings
        assert panel._channel_source is not None
        data = panel._channel_source.data

        assert data["mode"][0] == "FM"
        assert data["mode"][1] == "AM"
        assert data["mode"][2] == "USB"


class TestFilterChannels:
    """Test channel filtering functionality."""

    def test_filter_by_name(self) -> None:
        """Filter input filters channels by name."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Load test channels
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX", band=3),
            Channel(number=1, rx_frequency_hz=146_940_000, name="REPEATER1", band=3),
            Channel(number=2, rx_frequency_hz=444_700_000, name="UHF-RPT", band=5),
        ]

        panel.load_channels(channels)

        # Filter by "REPEATER"
        if panel._filter_input:
            panel._filter_input.value = "REPEATER"
            panel._on_filter_change("value", "", "REPEATER")

        # Should only show REPEATER1
        assert panel._channel_source is not None
        data = panel._channel_source.data

        assert len(data["ch_num"]) == 1
        assert data["name"][0] == "REPEATER1"

    def test_filter_case_insensitive(self) -> None:
        """Filter is case-insensitive."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Load test channels
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX", band=3),
            Channel(number=1, rx_frequency_hz=146_940_000, name="REPEATER1", band=3),
        ]

        panel.load_channels(channels)

        # Filter with lowercase
        if panel._filter_input:
            panel._filter_input.value = "simplex"
            panel._on_filter_change("value", "", "simplex")

        # Should find SIMPLEX
        assert panel._channel_source is not None
        data = panel._channel_source.data

        assert len(data["ch_num"]) == 1
        assert data["name"][0] == "SIMPLEX"

    def test_filter_by_channel_number(self) -> None:
        """Filter can search by channel number."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Load test channels
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX", band=3),
            Channel(number=4, rx_frequency_hz=146_940_000, name="REPEATER1", band=3),
            Channel(number=22, rx_frequency_hz=444_700_000, name="UHF-RPT", band=5),
        ]

        panel.load_channels(channels)

        # Filter by "005" (channel 5, which is index 4)
        if panel._filter_input:
            panel._filter_input.value = "005"
            panel._on_filter_change("value", "", "005")

        # Should find channel 005
        assert panel._channel_source is not None
        data = panel._channel_source.data

        assert len(data["ch_num"]) == 1
        assert data["ch_num"][0] == "005"
        assert data["name"][0] == "REPEATER1"

    def test_empty_filter_shows_all(self) -> None:
        """Empty filter shows all valid channels."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Load test channels
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX", band=3),
            Channel(number=1, rx_frequency_hz=146_940_000, name="REPEATER1", band=3),
        ]

        panel.load_channels(channels)

        # Apply filter
        if panel._filter_input:
            panel._filter_input.value = "SIMPLEX"
            panel._on_filter_change("value", "", "SIMPLEX")

        # Should show 1 channel
        assert panel._channel_source is not None
        assert len(panel._channel_source.data["ch_num"]) == 1

        # Clear filter
        if panel._filter_input:
            panel._filter_input.value = ""
            panel._on_filter_change("value", "SIMPLEX", "")

        # Should show all channels
        assert len(panel._channel_source.data["ch_num"]) == 2


class TestChannelSelection:
    """Test channel selection functionality."""

    def test_row_selection_updates_display(self) -> None:
        """Selecting a row updates the selection display."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Load test channels
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX", band=3),
            Channel(number=4, rx_frequency_hz=146_940_000, name="REPEATER1", band=3),
        ]

        panel.load_channels(channels)

        # Simulate row selection (first row)
        if panel._channel_source:
            panel._channel_source.selected.indices = [0]
            panel._on_row_select("indices", [], [0])

        # Check selection display
        assert panel._selection_div is not None
        assert "CH 001" in panel._selection_div.text
        assert "SIMPLEX" in panel._selection_div.text
        assert "146.520" in panel._selection_div.text

    def test_row_selection_enables_tune_button(self) -> None:
        """Selecting a row enables the tune button."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Load test channels
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX", band=3),
        ]

        panel.load_channels(channels)

        # Initially disabled
        assert panel._tune_button is not None
        assert panel._tune_button.disabled is True

        # Simulate row selection
        if panel._channel_source:
            panel._channel_source.selected.indices = [0]
            panel._on_row_select("indices", [], [0])

        # Should be enabled
        assert panel._tune_button.disabled is False

    def test_no_selection_disables_tune_button(self) -> None:
        """Deselecting all rows disables the tune button."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Load test channels
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX", band=3),
        ]

        panel.load_channels(channels)

        # Select then deselect
        if panel._channel_source:
            panel._channel_source.selected.indices = [0]
            panel._on_row_select("indices", [], [0])
            panel._channel_source.selected.indices = []
            panel._on_row_select("indices", [0], [])

        # Should be disabled
        assert panel._tune_button is not None
        assert panel._tune_button.disabled is True


class TestTuneButton:
    """Test tune button functionality."""

    def test_tune_button_publishes_event(self) -> None:
        """Clicking Tune button publishes tune_request event."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Load test channels
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX", band=3),
        ]

        panel.load_channels(channels)

        # Track published events
        published_events = []

        def track_event(**kwargs: int | bool) -> None:
            published_events.append(kwargs)

        state.subscribe("tune_request", track_event)

        # Select channel and click tune
        if panel._channel_source:
            panel._channel_source.selected.indices = [0]
            panel._on_row_select("indices", [], [0])

        panel._on_tune_click()

        # Check event was published
        assert len(published_events) == 1
        event = published_events[0]
        assert "center_hz" in event
        assert "switch_to_monitor" in event

    def test_tune_button_correct_frequency(self) -> None:
        """Tune button publishes correct frequency."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Load test channels
        channels = [
            Channel(
                number=22,
                rx_frequency_hz=444_700_000,
                name="UHF-RPT",
                band=5,
            ),
        ]

        panel.load_channels(channels)

        # Track published events
        published_events = []

        def track_event(**kwargs: int | bool) -> None:
            published_events.append(kwargs)

        state.subscribe("tune_request", track_event)

        # Select channel and click tune
        if panel._channel_source:
            panel._channel_source.selected.indices = [0]
            panel._on_row_select("indices", [], [0])

        panel._on_tune_click()

        # Check frequency
        event = published_events[0]
        assert event["center_hz"] == 444_700_000
        assert event["switch_to_monitor"] is True


class TestLoadButton:
    """Test load button functionality."""

    def test_load_button_checks_connection(self) -> None:
        """Load button checks for radio connection."""
        state = SharedState()
        state.is_connected = False
        panel = MemoriesPanel(state)
        panel.build()

        # Click load button
        panel._on_load_click()

        # Should show error message
        assert panel._status_div is not None
        assert "Error" in panel._status_div.text
        assert "not connected" in panel._status_div.text.lower()

    def test_load_button_when_connected_but_no_serial(self) -> None:
        """Load button shows error when connected but serial is None."""
        state = SharedState()
        state.is_connected = True
        state.serial = None  # No serial port object
        panel = MemoriesPanel(state)
        panel.build()

        # Click load button
        panel._on_load_click()

        # Should show error message
        assert panel._status_div is not None
        assert "Error" in panel._status_div.text
        assert "not connected" in panel._status_div.text.lower()


class TestMemoriesPanelSelectionEdgeCases:
    """Test selection edge cases."""

    def test_on_selection_change_empty_indices(self) -> None:
        """Selection change with empty indices should clear selection."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Set up some channels
        panel._filtered_channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="Test Channel", band=0),
        ]

        # Create a mock channel source with empty selection
        assert panel._channel_source is not None
        panel._channel_source.selected.indices = []

        panel._on_row_select("indices", [0], [])

        # Selection should be cleared
        assert panel._selection_div is not None
        assert "None" in panel._selection_div.text

    def test_on_selection_change_invalid_index(self) -> None:
        """Selection change with out-of-bounds index should clear selection."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Set up some channels
        panel._filtered_channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="Test Channel", band=0),
        ]

        # Create a selection with invalid index
        assert panel._channel_source is not None
        panel._channel_source.selected.indices = [999]  # Out of bounds

        panel._on_row_select("indices", [], [999])

        # Selection should be cleared (or show None)
        assert panel._selection_div is not None
        assert "None" in panel._selection_div.text


class TestMemoriesPanelTuneClickEdgeCases:
    """Test tune click edge cases."""

    def test_on_tune_click_no_source(self) -> None:
        """Tune click with no source should return early."""
        state = SharedState()
        panel = MemoriesPanel(state)
        # Don't build - _channel_source will be None

        # Should not crash
        panel._on_tune_click()

    def test_on_tune_click_no_selection(self) -> None:
        """Tune click with no selection should return early."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Ensure no selection
        assert panel._channel_source is not None
        panel._channel_source.selected.indices = []

        # Track events
        events = []
        state.subscribe("tune_request", lambda **kw: events.append(kw))

        panel._on_tune_click()

        # No event should be published
        assert len(events) == 0

    def test_on_tune_click_invalid_selection_index(self) -> None:
        """Tune click with invalid selection index should return early."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Set up one channel
        panel._filtered_channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="Test Channel", band=0),
        ]

        # Set invalid selection index
        assert panel._channel_source is not None
        panel._channel_source.selected.indices = [100]  # Out of bounds

        # Track events
        events = []
        state.subscribe("tune_request", lambda **kw: events.append(kw))

        panel._on_tune_click()

        # No event should be published
        assert len(events) == 0


class TestMemoriesPanelUpdateSelectionEdgeCases:
    """Test _update_selection edge cases."""

    def test_update_selection_no_widgets(self) -> None:
        """Update selection with no widgets should return early."""
        state = SharedState()
        panel = MemoriesPanel(state)
        # Don't build - widgets will be None

        # Should not crash
        panel._update_selection(None)


class TestMemoriesPanelUpdateStatusEdgeCases:
    """Test _update_status edge cases."""

    def test_update_status_no_widget(self) -> None:
        """Update status with no widget should return early."""
        state = SharedState()
        panel = MemoriesPanel(state)
        # Don't build - _status_div will be None

        # Should not crash
        panel._update_status("Test message")


class TestLoadChannelsSuccess:
    """Test successful channel loading."""

    def test_on_load_click_success(self) -> None:
        """Load button successfully loads channels from radio."""
        from unittest.mock import MagicMock, patch

        state = SharedState()
        state.is_connected = True
        state.serial = MagicMock()
        state.serial.timeout = 1.0
        panel = MemoriesPanel(state)
        panel.build()

        # Create mock channels
        test_channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="Test CH", band=0),
            Channel(number=1, rx_frequency_hz=146_550_000, name="Test CH2", band=0),
        ]

        with patch("quanshnoop.radio.channels.read_channels_sync", return_value=test_channels):
            panel._on_load_click()

        # Should have loaded channels
        assert len(panel._filtered_channels) == 2
        assert panel._status_div is not None
        assert "loaded" in panel._status_div.text.lower() or "2" in panel._status_div.text

    def test_on_load_click_exception(self) -> None:
        """Load button handles exception during channel read."""
        from unittest.mock import MagicMock, patch

        state = SharedState()
        state.is_connected = True
        state.serial = MagicMock()
        state.serial.timeout = 1.0
        panel = MemoriesPanel(state)
        panel.build()

        with patch(
            "quanshnoop.radio.channels.read_channels_sync",
            side_effect=Exception("Serial timeout"),
        ):
            panel._on_load_click()

        # Should show error
        assert panel._status_div is not None
        assert "Error" in panel._status_div.text

    def test_on_load_progress(self) -> None:
        """Load progress callback updates status."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        panel._on_load_progress(50, 100)

        assert panel._status_div is not None
        assert "50%" in panel._status_div.text


class TestRefreshButton:
    """Test refresh button functionality."""

    def test_on_refresh_click(self) -> None:
        """Refresh click updates the channel table."""
        state = SharedState()
        panel = MemoriesPanel(state)
        panel.build()

        # Load some test channels first
        test_channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="Test CH", band=0),
        ]
        panel.load_channels(test_channels)

        # Click refresh
        panel._on_refresh_click()

        assert panel._status_div is not None
        assert "Refreshed" in panel._status_div.text
        assert "1" in panel._status_div.text


class TestUpdateChannelTableEarlyReturn:
    """Test _update_channel_table early return."""

    def test_update_channel_table_no_source(self) -> None:
        """Update channel table returns early when no source."""
        state = SharedState()
        panel = MemoriesPanel(state)
        # Don't build - _channel_source will be None

        # Should not crash
        panel._update_channel_table()
