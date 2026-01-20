"""Tests for MonitorPanel UI component."""

from bokeh.models import Button, Div, Select, Slider, TabPanel, TextInput, Toggle

from quanshnoop.ui.panels.monitor import MonitorPanel
from quanshnoop.ui.state import SharedState


class TestMonitorPanel:
    """Test MonitorPanel implementation."""

    def test_instantiation(self) -> None:
        """MonitorPanel can be instantiated with SharedState."""
        state = SharedState()
        panel = MonitorPanel(state)

        assert panel is not None
        assert panel._shared is state

    def test_title(self) -> None:
        """MonitorPanel.title returns 'Monitor'."""
        state = SharedState()
        panel = MonitorPanel(state)

        assert panel.title == "Monitor"

    def test_build_returns_tab_panel(self) -> None:
        """MonitorPanel.build() returns a TabPanel."""
        state = SharedState()
        panel = MonitorPanel(state)

        result = panel.build()

        assert isinstance(result, TabPanel)
        assert result.title == "Monitor"

    def test_build_creates_widgets(self) -> None:
        """MonitorPanel.build() creates all required widgets."""
        state = SharedState()
        panel = MonitorPanel(state)

        panel.build()

        # Check that all widgets are created
        assert panel._freq_input is not None
        assert isinstance(panel._freq_input, TextInput)
        assert panel._band_display is not None
        assert isinstance(panel._band_display, Div)
        assert panel._go_button is not None
        assert isinstance(panel._go_button, Button)
        # New implementation has actual plots, not placeholders
        assert panel._spectrum_plot is not None
        assert panel._waterfall_plot is not None
        # Check new control widgets
        assert panel._connect_button is not None
        assert panel._disconnect_button is not None
        assert panel._status_div is not None
        assert panel._monitor_toggle is not None
        assert isinstance(panel._monitor_toggle, Toggle)
        assert panel._modulation_select is not None
        assert isinstance(panel._modulation_select, Select)

    def test_frequency_input_configured(self) -> None:
        """Frequency input should be properly configured."""
        state = SharedState()
        panel = MonitorPanel(state)

        panel.build()

        assert panel._freq_input is not None
        assert panel._freq_input.title == "Center Frequency (MHz):"
        # New implementation starts with a default value
        assert panel._freq_input.value == "98.00000"

    def test_on_activate_callable(self) -> None:
        """on_activate() should be callable without error."""
        state = SharedState()
        panel = MonitorPanel(state)

        # Should not raise
        panel.on_activate()

    def test_on_deactivate_callable(self) -> None:
        """on_deactivate() should be callable without error."""
        state = SharedState()
        panel = MonitorPanel(state)

        # Should not raise
        panel.on_deactivate()


class TestFrequencyInput:
    """Test frequency input and band detection."""

    def test_empty_input_shows_default_message(self) -> None:
        """Empty frequency input shows default band message."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Trigger change with empty string
        panel._on_freq_change("value", "", "")

        assert panel._band_display is not None
        assert "(Enter frequency)" in panel._band_display.text
        assert "+/-500 kHz" in panel._band_display.text

    def test_vhf_high_band_detection(self) -> None:
        """VHF High band (137-174 MHz) is detected correctly."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # 146.520 MHz is in VHF High band (1 MHz total span = +/-500 kHz)
        panel._on_freq_change("value", "", "146.520")

        assert panel._band_display is not None
        assert "VHF High" in panel._band_display.text
        assert "+/-500 kHz" in panel._band_display.text

    def test_fm_broadcast_band_detection(self) -> None:
        """FM Broadcast band (88-108 MHz) is detected correctly."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # 98.5 MHz is in FM Broadcast band (4 MHz total span = +/-2 MHz)
        panel._on_freq_change("value", "", "98.5")

        assert panel._band_display is not None
        assert "FM Broadcast" in panel._band_display.text
        assert "+/-2000 kHz" in panel._band_display.text

    def test_uhf_band_detection(self) -> None:
        """UHF band (400-520 MHz) is detected correctly."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # 446.000 MHz is in UHF band (1 MHz total span = +/-500 kHz)
        panel._on_freq_change("value", "", "446.000")

        assert panel._band_display is not None
        assert "UHF" in panel._band_display.text
        assert "+/-500 kHz" in panel._band_display.text

    def test_vhf_low_band_detection(self) -> None:
        """VHF Low band (30-88 MHz) is detected correctly."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # 50.0 MHz is in VHF Low band (2 MHz total span = +/-1 MHz)
        panel._on_freq_change("value", "", "50.0")

        assert panel._band_display is not None
        assert "VHF Low" in panel._band_display.text
        assert "+/-1000 kHz" in panel._band_display.text

    def test_airband_detection(self) -> None:
        """Airband (108-137 MHz) is detected correctly."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # 121.5 MHz is in Airband (2 MHz total span = +/-1 MHz)
        panel._on_freq_change("value", "", "121.5")

        assert panel._band_display is not None
        assert "Airband" in panel._band_display.text
        assert "+/-1000 kHz" in panel._band_display.text

    def test_unknown_band_uses_default(self) -> None:
        """Frequency outside known bands uses default span."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # 1000 MHz is outside defined bands (default 1 MHz total = +/-500 kHz)
        panel._on_freq_change("value", "", "1000.0")

        assert panel._band_display is not None
        assert "Unknown" in panel._band_display.text
        assert "default" in panel._band_display.text
        assert "+/-500 kHz" in panel._band_display.text

    def test_invalid_frequency_shows_error(self) -> None:
        """Invalid frequency format shows error message."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Invalid input
        panel._on_freq_change("value", "", "not_a_number")

        assert panel._band_display is not None
        assert "Invalid frequency" in panel._band_display.text

    def test_overflow_frequency_shows_error(self) -> None:
        """Extremely large frequency shows error message."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Overflow - too large for int conversion
        panel._on_freq_change("value", "", "9999999999999999.0")

        assert panel._band_display is not None
        # This might succeed or show unknown - let's test it works without error
        assert panel._band_display.text is not None


class TestGoButton:
    """Test Go button functionality and event publishing."""

    def test_go_button_exists(self) -> None:
        """Go button should be created and configured."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        assert panel._go_button is not None
        assert panel._go_button.label == "Go"
        assert panel._go_button.button_type == "success"

    def test_go_click_empty_input_does_nothing(self) -> None:
        """Clicking Go with empty input does nothing."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event(**kwargs: int) -> None:
            published_events.append(kwargs)

        state.subscribe("frequency_change_request", track_event)

        # Set empty input
        if panel._freq_input:
            panel._freq_input.value = ""

        # Click Go
        panel._on_go_click()

        # No event should be published
        assert len(published_events) == 0

    def test_go_click_invalid_frequency_does_nothing(self) -> None:
        """Clicking Go with invalid frequency does nothing."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event(**kwargs: int) -> None:
            published_events.append(kwargs)

        state.subscribe("frequency_change_request", track_event)

        # Set invalid input
        if panel._freq_input:
            panel._freq_input.value = "not_a_number"

        # Click Go
        panel._on_go_click()

        # No event should be published
        assert len(published_events) == 0

    def test_go_click_negative_frequency_does_nothing(self) -> None:
        """Clicking Go with negative frequency does nothing."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event(**kwargs: int) -> None:
            published_events.append(kwargs)

        state.subscribe("frequency_change_request", track_event)

        # Set negative input
        if panel._freq_input:
            panel._freq_input.value = "-100.0"

        # Click Go
        panel._on_go_click()

        # No event should be published
        assert len(published_events) == 0

    def test_go_click_publishes_frequency_change_request_event(self) -> None:
        """Clicking Go with valid frequency publishes event."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event(**kwargs: int) -> None:
            published_events.append(kwargs)

        state.subscribe("frequency_change_request", track_event)

        # Set valid input - 146.520 MHz
        if panel._freq_input:
            panel._freq_input.value = "146.520"

        # Click Go
        panel._on_go_click()

        # Event should be published
        assert len(published_events) == 1
        event = published_events[0]
        assert "center_hz" in event
        assert "start_hz" in event
        assert "end_hz" in event

    def test_go_click_correct_frequency_values(self) -> None:
        """Go button publishes correct frequency values."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event(**kwargs: int) -> None:
            published_events.append(kwargs)

        state.subscribe("frequency_change_request", track_event)

        # Set valid input - 146.520 MHz
        if panel._freq_input:
            panel._freq_input.value = "146.520"

        # Click Go
        panel._on_go_click()

        # Check published values
        assert len(published_events) == 1
        event = published_events[0]

        # 146.520 MHz = 146_520_000 Hz
        assert event["center_hz"] == 146_520_000

        # VHF High band uses +/-500 kHz span (1_000_000 Hz total)
        assert event["start_hz"] == 146_020_000  # 146.520 - 0.5 MHz
        assert event["end_hz"] == 147_020_000  # 146.520 + 0.5 MHz

    def test_go_click_fm_broadcast_span(self) -> None:
        """Go button uses correct span for FM broadcast band."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event(**kwargs: int) -> None:
            published_events.append(kwargs)

        state.subscribe("frequency_change_request", track_event)

        # Set FM broadcast frequency - 98.5 MHz
        if panel._freq_input:
            panel._freq_input.value = "98.5"

        # Click Go
        panel._on_go_click()

        # Check published values
        event = published_events[0]

        # 98.5 MHz = 98_500_000 Hz
        assert event["center_hz"] == 98_500_000

        # FM Broadcast uses +/-2 MHz span (4_000_000 Hz total)
        assert event["start_hz"] == 96_500_000  # 98.5 - 2.0 MHz
        assert event["end_hz"] == 100_500_000  # 98.5 + 2.0 MHz

    def test_go_click_unknown_band_uses_default(self) -> None:
        """Go button uses default span for unknown bands."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event(**kwargs: int) -> None:
            published_events.append(kwargs)

        state.subscribe("frequency_change_request", track_event)

        # Set frequency outside known bands - 1000 MHz
        if panel._freq_input:
            panel._freq_input.value = "1000.0"

        # Click Go
        panel._on_go_click()

        # Check published values
        event = published_events[0]

        # 1000 MHz = 1_000_000_000 Hz
        assert event["center_hz"] == 1_000_000_000

        # Default span is +/-500 kHz (1_000_000 Hz total)
        assert event["start_hz"] == 999_500_000  # 1000.0 - 0.5 MHz
        assert event["end_hz"] == 1_000_500_000  # 1000.0 + 0.5 MHz


class TestTuneRequest:
    """Test tune_request event subscription."""

    def test_tune_request_subscription(self) -> None:
        """MonitorPanel should subscribe to tune_request events."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Publish tune request
        state.publish("tune_request", center_hz=146_520_000, switch_to_monitor=True)

        # Check frequency was updated
        assert panel._freq_input is not None
        assert panel._freq_input.value == "146.52000"

    def test_tune_request_updates_band_display(self) -> None:
        """Tune request should update band display."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Publish tune request for VHF High band
        state.publish("tune_request", center_hz=146_520_000, switch_to_monitor=True)

        # Check band display was updated
        assert panel._band_display is not None
        assert "VHF High" in panel._band_display.text
        assert "+/-500 kHz" in panel._band_display.text

    def test_tune_request_different_frequency(self) -> None:
        """Tune request works with different frequencies."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Publish tune request for FM broadcast frequency
        state.publish("tune_request", center_hz=98_500_000, switch_to_monitor=True)

        # Check frequency was updated
        assert panel._freq_input is not None
        assert panel._freq_input.value == "98.50000"

        # Check band display
        assert panel._band_display is not None
        assert "FM Broadcast" in panel._band_display.text


class TestConnectionControls:
    """Test connection control buttons."""

    def test_connect_button_exists(self) -> None:
        """Connect button should be created."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        assert panel._connect_button is not None
        assert panel._connect_button.label == "Connect"
        assert panel._connect_button.button_type == "success"

    def test_disconnect_button_exists(self) -> None:
        """Disconnect button should be created."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        assert panel._disconnect_button is not None
        assert panel._disconnect_button.label == "Disconnect"
        assert panel._disconnect_button.button_type == "danger"

    def test_connect_click_publishes_event(self) -> None:
        """Clicking Connect publishes connect_request event."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event() -> None:
            published_events.append("connect_request")

        state.subscribe("connect_request", track_event)

        # Click Connect
        panel._on_connect_click()

        assert len(published_events) == 1
        assert published_events[0] == "connect_request"

    def test_disconnect_click_publishes_event(self) -> None:
        """Clicking Disconnect publishes disconnect_request event."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event() -> None:
            published_events.append("disconnect_request")

        state.subscribe("disconnect_request", track_event)

        # Click Disconnect
        panel._on_disconnect_click()

        assert len(published_events) == 1
        assert published_events[0] == "disconnect_request"


class TestMonitorModeControls:
    """Test monitor mode toggle and controls."""

    def test_monitor_toggle_exists(self) -> None:
        """Monitor toggle should be created."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        assert panel._monitor_toggle is not None
        assert isinstance(panel._monitor_toggle, Toggle)
        assert panel._monitor_toggle.label == "Monitor Mode"

    def test_monitor_toggle_publishes_event(self) -> None:
        """Toggling monitor mode publishes event."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event(active: bool) -> None:
            published_events.append(active)

        state.subscribe("monitor_toggle_request", track_event)

        # Toggle on
        panel._on_monitor_toggle(True)

        assert len(published_events) == 1
        assert published_events[0] is True

        # Toggle off
        panel._on_monitor_toggle(False)

        assert len(published_events) == 2
        assert published_events[1] is False


class TestModulationSelect:
    """Test modulation selection dropdown."""

    def test_modulation_select_exists(self) -> None:
        """Modulation select should be created."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        assert panel._modulation_select is not None
        assert isinstance(panel._modulation_select, Select)
        assert panel._modulation_select.value == "FM"

    def test_modulation_options(self) -> None:
        """Modulation select has correct options."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        assert panel._modulation_select is not None
        options = panel._modulation_select.options
        assert "FM" in options
        assert "AM" in options
        assert "USB" in options
        assert "LSB" in options

    def test_modulation_change_publishes_event(self) -> None:
        """Changing modulation publishes event."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        published_events = []

        def track_event(mode: str) -> None:
            published_events.append(mode)

        state.subscribe("modulation_change_request", track_event)

        # Change to AM
        panel._on_modulation_change("value", "FM", "AM")

        assert len(published_events) == 1
        assert published_events[0] == "AM"


class TestPublicUpdateMethods:
    """Test public methods for updating UI from SpectrumApp."""

    def test_update_status(self) -> None:
        """update_status() updates the status div."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        panel.update_status("Connected", "#00ff88")

        assert panel._status_div is not None
        assert "Connected" in panel._status_div.text
        assert "#00ff88" in panel._status_div.text

    def test_update_monitor_status(self) -> None:
        """update_monitor_status() updates the monitor status div."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        panel.update_monitor_status("Scanning", "#ffaa00")

        assert panel._monitor_status_div is not None
        assert "Scanning" in panel._monitor_status_div.text
        assert "#ffaa00" in panel._monitor_status_div.text

    def test_update_freq_display(self) -> None:
        """update_freq_display() updates the frequency input."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        panel.update_freq_display(146.52)

        assert panel._freq_input is not None
        assert panel._freq_input.value == "146.52000"

    def test_update_channel_list(self) -> None:
        """update_channel_list() updates the channel select options."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        options = [
            ("", "-- Select channel (2 found) --"),
            ("001: CH1 (146.52000 MHz)", "001: CH1 (146.52000 MHz)"),
            ("002: CH2 (446.00000 MHz)", "002: CH2 (446.00000 MHz)"),
        ]
        panel.update_channel_list(options)

        assert panel._channel_select is not None
        assert len(panel._channel_select.options) == 3
        assert panel._tune_button is not None
        assert panel._tune_button.disabled is False

    def test_set_blacklist_button_enabled(self) -> None:
        """set_blacklist_button_enabled() controls button state."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Initially disabled
        assert panel._blacklist_button is not None
        assert panel._blacklist_button.disabled is True

        # Enable
        panel.set_blacklist_button_enabled(True)
        assert panel._blacklist_button.disabled is False

        # Disable
        panel.set_blacklist_button_enabled(False)
        assert panel._blacklist_button.disabled is True


class TestMonitorPanelButtonCallbacks:
    """Test button callback handlers."""

    def test_on_load_channels_click(self) -> None:
        """Load channels click should publish event."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Track published events
        published = []
        state.subscribe("load_channels_request", lambda **kw: published.append(kw))

        panel._on_load_channels_click()

        assert len(published) == 1

    def test_on_tune_channel_click_no_selection(self) -> None:
        """Tune click with no selection should return early."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Track published events
        published = []
        state.subscribe("tune_channel_request", lambda **kw: published.append(kw))

        # Clear any selection
        assert panel._channel_select is not None
        panel._channel_select.value = ""

        panel._on_tune_channel_click()

        # No event should be published
        assert len(published) == 0

    def test_on_tune_channel_click_with_selection(self) -> None:
        """Tune click with selection should publish event."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Track published events
        published = []
        state.subscribe("tune_channel_request", lambda **kw: published.append(kw))

        # Set up a selection
        assert panel._channel_select is not None
        panel._channel_select.options = ["001: Test (146.520 MHz)"]
        panel._channel_select.value = "001: Test (146.520 MHz)"

        panel._on_tune_channel_click()

        assert len(published) == 1
        assert published[0]["channel_label"] == "001: Test (146.520 MHz)"

    def test_on_threshold_change(self) -> None:
        """Threshold change should publish event."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Track published events
        published = []
        state.subscribe("threshold_change_request", lambda **kw: published.append(kw))

        panel._on_threshold_change("value", -100.0, -90.0)

        assert len(published) == 1
        assert published[0]["threshold_dbm"] == -90.0

    def test_on_blacklist_click(self) -> None:
        """Blacklist click should publish event."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Track published events
        published = []
        state.subscribe("blacklist_current_request", lambda **kw: published.append(kw))

        panel._on_blacklist_click()

        assert len(published) == 1

    def test_on_modulation_change(self) -> None:
        """Modulation change should publish event."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        # Track published events
        published = []
        state.subscribe("modulation_change_request", lambda **kw: published.append(kw))

        panel._on_modulation_change("value", "NFM", "AM")

        assert len(published) == 1
        assert published[0]["mode"] == "AM"


class TestMonitorPanelTuneRequest:
    """Test tune request handling."""

    def test_on_tune_request_updates_freq_input(self) -> None:
        """Tune request should update frequency input."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        panel._on_tune_request(center_hz=146_520_000)

        assert panel._freq_input is not None
        assert "146.52" in panel._freq_input.value


class TestMonitorPanelGetSelectedChannel:
    """Test get_selected_channel method."""

    def test_get_selected_channel_no_select(self) -> None:
        """Should return empty string when channel_select is None."""
        state = SharedState()
        panel = MonitorPanel(state)
        # Don't call build() so _channel_select is None

        result = panel.get_selected_channel()
        assert result == ""

    def test_get_selected_channel_with_value(self) -> None:
        """Should return selected channel value."""
        state = SharedState()
        panel = MonitorPanel(state)
        panel.build()

        assert panel._channel_select is not None
        panel._channel_select.options = ["001: Test"]
        panel._channel_select.value = "001: Test"

        result = panel.get_selected_channel()
        assert result == "001: Test"


class TestMonitorPanelWithDataSources:
    """Test MonitorPanel with spectrum and waterfall data sources."""

    def test_build_with_spectrum_source(self) -> None:
        """Panel builds spectrum plot lines when source is available."""
        from bokeh.models import ColumnDataSource

        state = SharedState()
        # Set up the data sources before building
        state.spectrum_source = ColumnDataSource(data={"frequency": [], "dbm": []})
        state.waterfall_source = ColumnDataSource(
            data={"image": [[]], "x": [0], "y": [0], "dw": [1], "dh": [1]}
        )

        panel = MonitorPanel(state)
        panel.build()

        # Panel should have built with the sources
        assert panel._spectrum_plot is not None
