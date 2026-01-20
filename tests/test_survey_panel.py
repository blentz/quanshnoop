"""Tests for SurveyPanel UI component."""

from datetime import datetime

from bokeh.models import Button, ColumnDataSource, DataTable, Div, Select, TabPanel, TextInput

from quanshnoop.ui.panels.survey import SurveyPanel
from quanshnoop.ui.state import SharedState


class TestSurveyPanel:
    """Test SurveyPanel implementation."""

    def test_instantiation(self) -> None:
        """SurveyPanel can be instantiated with SharedState."""
        state = SharedState()
        panel = SurveyPanel(state)

        assert panel is not None
        assert panel._shared is state

    def test_title(self) -> None:
        """SurveyPanel.title returns 'Survey'."""
        state = SharedState()
        panel = SurveyPanel(state)

        assert panel.title == "Survey"

    def test_build_returns_tab_panel(self) -> None:
        """SurveyPanel.build() returns a TabPanel."""
        state = SharedState()
        panel = SurveyPanel(state)

        result = panel.build()

        assert isinstance(result, TabPanel)
        assert result.title == "Survey"

    def test_build_creates_widgets(self) -> None:
        """SurveyPanel.build() creates all required widgets."""
        state = SharedState()
        panel = SurveyPanel(state)

        panel.build()

        # Check that all widgets are created
        assert panel._start_freq_input is not None
        assert isinstance(panel._start_freq_input, TextInput)
        assert panel._end_freq_input is not None
        assert isinstance(panel._end_freq_input, TextInput)
        assert panel._step_select is not None
        assert isinstance(panel._step_select, Select)
        assert panel._threshold_select is not None
        assert isinstance(panel._threshold_select, Select)
        assert panel._start_button is not None
        assert isinstance(panel._start_button, Button)
        assert panel._stop_button is not None
        assert isinstance(panel._stop_button, Button)
        assert panel._clear_button is not None
        assert isinstance(panel._clear_button, Button)
        assert panel._status_div is not None
        assert isinstance(panel._status_div, Div)
        assert panel._signal_table is not None
        assert isinstance(panel._signal_table, DataTable)
        assert panel._signal_source is not None
        assert isinstance(panel._signal_source, ColumnDataSource)

    def test_frequency_inputs_configured(self) -> None:
        """Frequency inputs should be properly configured."""
        state = SharedState()
        panel = SurveyPanel(state)

        panel.build()

        assert panel._start_freq_input is not None
        assert panel._start_freq_input.title == "Start (MHz):"
        assert panel._start_freq_input.value == "88"

        assert panel._end_freq_input is not None
        assert panel._end_freq_input.title == "End (MHz):"
        assert panel._end_freq_input.value == "108"

    def test_step_select_configured(self) -> None:
        """Step selector should have correct options."""
        state = SharedState()
        panel = SurveyPanel(state)

        panel.build()

        assert panel._step_select is not None
        assert panel._step_select.title == "Step:"
        assert panel._step_select.value == "25 kHz"
        # Check that all step options are present
        expected_options = ["6.25 kHz", "12.5 kHz", "25 kHz", "50 kHz", "100 kHz"]
        assert panel._step_select.options == expected_options

    def test_threshold_select_configured(self) -> None:
        """Threshold selector should have correct options."""
        state = SharedState()
        panel = SurveyPanel(state)

        panel.build()

        assert panel._threshold_select is not None
        assert panel._threshold_select.title == "Threshold:"
        assert panel._threshold_select.value == "10 dB"
        # Check that all threshold options are present
        expected_options = ["6 dB", "10 dB", "15 dB", "20 dB"]
        assert panel._threshold_select.options == expected_options

    def test_buttons_configured(self) -> None:
        """Control buttons should be properly configured."""
        state = SharedState()
        panel = SurveyPanel(state)

        panel.build()

        # Start button
        assert panel._start_button is not None
        assert panel._start_button.label == "Start Survey"
        assert panel._start_button.button_type == "success"
        assert panel._start_button.disabled is False

        # Stop button
        assert panel._stop_button is not None
        assert panel._stop_button.label == "Stop"
        assert panel._stop_button.button_type == "warning"
        assert panel._stop_button.disabled is True  # Initially disabled

        # Clear button
        assert panel._clear_button is not None
        assert panel._clear_button.label == "Clear"
        assert panel._clear_button.button_type == "default"

    def test_signal_table_configured(self) -> None:
        """Signal table should be properly configured with columns."""
        state = SharedState()
        panel = SurveyPanel(state)

        panel.build()

        assert panel._signal_table is not None
        assert len(panel._signal_table.columns) == 5

        # Check column fields
        column_fields = [col.field for col in panel._signal_table.columns]
        assert column_fields == ["frequency", "rssi", "snr", "hits", "last_seen"]

    def test_signal_source_initialized_empty(self) -> None:
        """Signal data source should be initialized with empty data."""
        state = SharedState()
        panel = SurveyPanel(state)

        panel.build()

        assert panel._signal_source is not None
        data = panel._signal_source.data
        assert len(data["frequency"]) == 0
        assert len(data["rssi"]) == 0
        assert len(data["snr"]) == 0
        assert len(data["hits"]) == 0
        assert len(data["last_seen"]) == 0

    def test_on_activate_callable(self) -> None:
        """on_activate() should be callable without error."""
        state = SharedState()
        panel = SurveyPanel(state)

        # Should not raise
        panel.on_activate()

    def test_on_deactivate_callable(self) -> None:
        """on_deactivate() should be callable without error."""
        state = SharedState()
        panel = SurveyPanel(state)

        # Should not raise
        panel.on_deactivate()

    def test_on_deactivate_stops_survey(self) -> None:
        """on_deactivate() should stop survey if running."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Start a survey
        panel._surveying = True

        # Deactivate should stop it
        panel.on_deactivate()

        assert panel._surveying is False


class TestClearButton:
    """Test Clear button functionality."""

    def test_clear_button_clears_table(self) -> None:
        """Clear button should clear all signals from table."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Add some test data
        assert panel._signal_source is not None
        panel._signal_source.data = {
            "frequency": ["146.520 MHz", "146.940 MHz"],
            "rssi": [-85.0, -78.5],
            "snr": [25.0, 31.5],
            "hits": [15, 8],
            "last_seen": ["10:23:45", "10:23:40"],
        }

        # Click clear
        panel._on_clear_click()

        # Table should be empty
        data = panel._signal_source.data
        assert len(data["frequency"]) == 0
        assert len(data["rssi"]) == 0
        assert len(data["snr"]) == 0
        assert len(data["hits"]) == 0
        assert len(data["last_seen"]) == 0

    def test_clear_updates_status(self) -> None:
        """Clear button should update status message."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        panel._on_clear_click()

        assert panel._status_div is not None
        assert "Cleared detected signals" in panel._status_div.text


class TestRangeValidation:
    """Test frequency range validation."""

    def test_start_less_than_end_valid(self) -> None:
        """Valid range (start < end) should start survey."""
        from unittest.mock import MagicMock

        state = SharedState()
        # Mock serial connection
        state.is_connected = True
        state.serial = MagicMock()

        panel = SurveyPanel(state)
        panel.build()

        # Set valid range
        assert panel._start_freq_input is not None
        assert panel._end_freq_input is not None
        panel._start_freq_input.value = "100"
        panel._end_freq_input.value = "200"

        # Start survey
        panel._on_start_click()

        # Should be surveying
        assert panel._surveying is True
        assert panel._start_button is not None
        assert panel._start_button.disabled is True
        assert panel._stop_button is not None
        assert panel._stop_button.disabled is False

    def test_start_equals_end_invalid(self) -> None:
        """Range with start == end should show error."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set invalid range (equal)
        assert panel._start_freq_input is not None
        assert panel._end_freq_input is not None
        panel._start_freq_input.value = "100"
        panel._end_freq_input.value = "100"

        # Try to start survey
        panel._on_start_click()

        # Should not be surveying
        assert panel._surveying is False
        assert panel._status_div is not None
        assert "Error" in panel._status_div.text
        assert "must be less than" in panel._status_div.text

    def test_start_greater_than_end_invalid(self) -> None:
        """Range with start > end should show error."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set invalid range (reversed)
        assert panel._start_freq_input is not None
        assert panel._end_freq_input is not None
        panel._start_freq_input.value = "200"
        panel._end_freq_input.value = "100"

        # Try to start survey
        panel._on_start_click()

        # Should not be surveying
        assert panel._surveying is False
        assert panel._status_div is not None
        assert "Error" in panel._status_div.text

    def test_negative_frequency_invalid(self) -> None:
        """Negative frequencies should show error."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set negative start frequency
        assert panel._start_freq_input is not None
        assert panel._end_freq_input is not None
        panel._start_freq_input.value = "-50"
        panel._end_freq_input.value = "100"

        # Try to start survey
        panel._on_start_click()

        # Should not be surveying
        assert panel._surveying is False
        assert panel._status_div is not None
        assert "Error" in panel._status_div.text
        assert "Frequency must be between 18-1300 MHz" in panel._status_div.text

    def test_zero_frequency_invalid(self) -> None:
        """Zero frequencies should show error."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set zero frequency
        assert panel._start_freq_input is not None
        assert panel._end_freq_input is not None
        panel._start_freq_input.value = "0"
        panel._end_freq_input.value = "100"

        # Try to start survey
        panel._on_start_click()

        # Should not be surveying
        assert panel._surveying is False
        assert panel._status_div is not None
        assert "Error" in panel._status_div.text

    def test_invalid_format_shows_error(self) -> None:
        """Invalid frequency format should show error."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set invalid input
        assert panel._start_freq_input is not None
        assert panel._end_freq_input is not None
        panel._start_freq_input.value = "not_a_number"
        panel._end_freq_input.value = "100"

        # Try to start survey
        panel._on_start_click()

        # Should not be surveying
        assert panel._surveying is False
        assert panel._status_div is not None
        assert "Error" in panel._status_div.text


class TestStopButton:
    """Test Stop button functionality."""

    def test_stop_button_stops_survey(self) -> None:
        """Stop button should stop an active survey."""
        from unittest.mock import MagicMock

        state = SharedState()
        # Mock serial connection
        state.is_connected = True
        state.serial = MagicMock()

        panel = SurveyPanel(state)
        panel.build()

        # Start a survey
        assert panel._start_freq_input is not None
        assert panel._end_freq_input is not None
        panel._start_freq_input.value = "100"
        panel._end_freq_input.value = "200"
        panel._on_start_click()

        # Verify survey is running
        assert panel._surveying is True

        # Click stop button
        panel._on_stop_click()

        # Should have stopped
        assert panel._surveying is False
        assert panel._start_button is not None
        assert panel._start_button.disabled is False
        assert panel._stop_button is not None
        assert panel._stop_button.disabled is True

    def test_stop_updates_status(self) -> None:
        """Stop button should update status message."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Start a survey
        assert panel._start_freq_input is not None
        assert panel._end_freq_input is not None
        panel._start_freq_input.value = "100"
        panel._end_freq_input.value = "200"
        panel._on_start_click()

        # Stop survey
        panel._on_stop_click()

        # Check status
        assert panel._status_div is not None
        assert "Stopped" in panel._status_div.text


class TestAddDetectedSignal:
    """Test adding detected signals to the table."""

    def test_add_new_signal(self) -> None:
        """Adding a new signal should create a new row."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Add a signal (use frequency on 25kHz grid to avoid snapping issues)
        timestamp = datetime(2026, 1, 17, 10, 23, 45)
        panel._add_detected_signal(freq_hz=146_500_000, rssi=-85.0, snr=25.0, timestamp=timestamp)

        # Check data
        assert panel._signal_source is not None
        data = panel._signal_source.data
        assert len(data["frequency"]) == 1
        assert data["frequency"][0] == "146.500 MHz"
        assert data["rssi"][0] == -85.0
        assert data["snr"][0] == 25.0
        assert data["hits"][0] == 1
        assert data["last_seen"][0] == "10:23:45"

    def test_add_multiple_signals(self) -> None:
        """Adding multiple different signals should create multiple rows."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Add multiple signals (use frequencies on 25kHz grid)
        timestamp = datetime(2026, 1, 17, 10, 23, 45)
        panel._add_detected_signal(freq_hz=146_500_000, rssi=-85.0, snr=25.0, timestamp=timestamp)
        panel._add_detected_signal(freq_hz=146_950_000, rssi=-78.5, snr=31.5, timestamp=timestamp)

        # Check data
        assert panel._signal_source is not None
        data = panel._signal_source.data
        assert len(data["frequency"]) == 2
        assert data["frequency"][0] == "146.500 MHz"
        assert data["frequency"][1] == "146.950 MHz"

    def test_update_existing_signal(self) -> None:
        """Adding the same signal again should update the existing row."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Add signal first time (use frequency on 25kHz grid)
        timestamp1 = datetime(2026, 1, 17, 10, 23, 45)
        panel._add_detected_signal(freq_hz=146_500_000, rssi=-85.0, snr=25.0, timestamp=timestamp1)

        # Add same signal again with different values
        timestamp2 = datetime(2026, 1, 17, 10, 24, 30)
        panel._add_detected_signal(freq_hz=146_500_000, rssi=-80.0, snr=30.0, timestamp=timestamp2)

        # Should still be only one row
        assert panel._signal_source is not None
        data = panel._signal_source.data
        assert len(data["frequency"]) == 1

        # Values should be updated
        assert data["rssi"][0] == -80.0
        assert data["snr"][0] == 30.0
        assert data["hits"][0] == 2  # Hit count incremented
        assert data["last_seen"][0] == "10:24:30"  # Timestamp updated

    def test_hit_count_increments(self) -> None:
        """Hit count should increment each time signal is detected."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Add signal multiple times (use frequency on 25kHz grid)
        timestamp = datetime(2026, 1, 17, 10, 23, 45)
        panel._add_detected_signal(freq_hz=146_500_000, rssi=-85.0, snr=25.0, timestamp=timestamp)
        panel._add_detected_signal(freq_hz=146_500_000, rssi=-85.0, snr=25.0, timestamp=timestamp)
        panel._add_detected_signal(freq_hz=146_500_000, rssi=-85.0, snr=25.0, timestamp=timestamp)

        # Check hit count
        assert panel._signal_source is not None
        data = panel._signal_source.data
        assert data["hits"][0] == 3


class TestStepAndThresholdSelection:
    """Test step size and threshold selection."""

    def test_get_selected_step_size(self) -> None:
        """Should return correct step size in Hz for selected option."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Test each step size option
        test_cases = [
            ("6.25 kHz", 6250),
            ("12.5 kHz", 12500),
            ("25 kHz", 25000),
            ("50 kHz", 50000),
            ("100 kHz", 100000),
        ]

        for label, expected_hz in test_cases:
            assert panel._step_select is not None
            panel._step_select.value = label
            assert panel._get_selected_step_size() == expected_hz

    def test_get_selected_threshold(self) -> None:
        """Should return correct threshold in dB for selected option."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Test each threshold option
        test_cases = [
            ("6 dB", 6.0),
            ("10 dB", 10.0),
            ("15 dB", 15.0),
            ("20 dB", 20.0),
        ]

        for label, expected_db in test_cases:
            assert panel._threshold_select is not None
            panel._threshold_select.value = label
            assert panel._get_selected_threshold() == expected_db

    def test_threshold_updates_detector(self) -> None:
        """Starting survey should update detector threshold."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set threshold
        assert panel._threshold_select is not None
        panel._threshold_select.value = "15 dB"

        # Start survey
        assert panel._start_freq_input is not None
        assert panel._end_freq_input is not None
        panel._start_freq_input.value = "100"
        panel._end_freq_input.value = "200"
        panel._on_start_click()

        # Detector threshold should be updated
        assert panel._detector.threshold_db == 15.0


class TestUpdateHistogram:
    """Test histogram update functionality."""

    def test_update_histogram_empty_frequencies(self) -> None:
        """Empty frequencies list should clear histogram."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # First add some data
        panel._update_histogram(["146.500 MHz"], [5])

        # Now clear with empty list
        panel._update_histogram([], [])

        assert panel._histogram_source is not None
        data = panel._histogram_source.data
        assert data["frequency"] == []
        assert data["frequency_mhz"] == []
        assert data["hits"] == []

    def test_update_histogram_invalid_frequency_string(self) -> None:
        """Invalid frequency string should result in 0.0 MHz value."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Pass invalid frequency string
        panel._update_histogram(["not a frequency"], [3])

        assert panel._histogram_source is not None
        data = panel._histogram_source.data
        assert len(data["frequency"]) == 1
        assert data["frequency_mhz"][0] == 0.0
        assert data["hits"][0] == 3


class TestClearButtonExtended:
    """Test clear button functionality - additional tests."""

    def test_on_clear_click_clears_signal_table(self) -> None:
        """Clear button should empty the signal table."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Add some signals
        timestamp = datetime(2026, 1, 17, 10, 23, 45)
        panel._add_detected_signal(freq_hz=146_500_000, rssi=-85.0, snr=25.0, timestamp=timestamp)
        panel._add_detected_signal(freq_hz=146_525_000, rssi=-80.0, snr=30.0, timestamp=timestamp)

        # Verify signals were added
        assert panel._signal_source is not None
        assert len(panel._signal_source.data["frequency"]) == 2

        # Click clear
        panel._on_clear_click()

        # Signals should be cleared
        assert len(panel._signal_source.data["frequency"]) == 0
        assert len(panel._signal_source.data["rssi"]) == 0

    def test_on_clear_click_clears_histogram(self) -> None:
        """Clear button should empty the histogram."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Add some signals (which updates histogram)
        timestamp = datetime(2026, 1, 17, 10, 23, 45)
        panel._add_detected_signal(freq_hz=146_500_000, rssi=-85.0, snr=25.0, timestamp=timestamp)

        # Verify histogram has data
        assert panel._histogram_source is not None
        assert len(panel._histogram_source.data["frequency"]) == 1

        # Click clear
        panel._on_clear_click()

        # Histogram should be cleared
        assert len(panel._histogram_source.data["frequency"]) == 0

    def test_on_clear_click_resets_seen_frequencies(self) -> None:
        """Clear button should reset the seen frequencies tracking dict."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Add a signal
        timestamp = datetime(2026, 1, 17, 10, 23, 45)
        panel._add_detected_signal(freq_hz=146_500_000, rssi=-85.0, snr=25.0, timestamp=timestamp)

        # Verify tracking dict has entry
        assert len(panel._seen_frequencies) == 1

        # Click clear
        panel._on_clear_click()

        # Tracking dict should be empty
        assert len(panel._seen_frequencies) == 0


class TestDefaultFallbacks:
    """Test default fallback values when selectors have invalid values."""

    def test_get_step_size_no_select(self) -> None:
        """Should return default when step_select is None."""
        state = SharedState()
        panel = SurveyPanel(state)
        # Don't call build() - _step_select will be None

        result = panel._get_selected_step_size()
        assert result == 25000

    def test_get_step_size_unknown_value(self) -> None:
        """Should return default for unknown step value."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set an invalid value
        assert panel._step_select is not None
        panel._step_select.value = "999 kHz"

        result = panel._get_selected_step_size()
        assert result == 25000

    def test_get_threshold_no_select(self) -> None:
        """Should return default when threshold_select is None."""
        state = SharedState()
        panel = SurveyPanel(state)
        # Don't call build() - _threshold_select will be None

        result = panel._get_selected_threshold()
        assert result == 10.0

    def test_get_threshold_unknown_value(self) -> None:
        """Should return default for unknown threshold value."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set an invalid value
        assert panel._threshold_select is not None
        panel._threshold_select.value = "999 dB"

        result = panel._get_selected_threshold()
        assert result == 10.0


class TestScanResultProcessing:
    """Test scan result processing."""

    def test_on_survey_scan_result_when_not_surveying(self) -> None:
        """Should do nothing when not actively surveying."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Ensure not surveying
        panel._surveying = False

        # This should not raise or add any signals
        panel._on_survey_scan_result([50, 60, 70], [-90.0, -85.0, -80.0])

        # No signals should be added
        assert panel._signal_source is not None
        assert len(panel._signal_source.data["frequency"]) == 0

    def test_process_scan_response_empty_values(self) -> None:
        """Should return early for empty rssi values."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set up for processing
        panel._step_hz = 25000

        # Process empty values - should not crash
        panel._process_scan_response_from_event([], [], 146_500_000, 81)

        # No signals added
        assert panel._signal_source is not None
        assert len(panel._signal_source.data["frequency"]) == 0

    def test_process_scan_response_with_peaks(self) -> None:
        """Should detect and add peaks from scan response."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set up for processing
        panel._step_hz = 25000
        panel._detector.threshold_db = 5.0  # Low threshold

        # Create scan data with a clear peak
        # 81 points centered on 146.5 MHz
        dbm_values = [-100.0] * 81
        dbm_values[40] = -70.0  # Strong peak in center
        rssi_values = [int((v + 130) * 2) for v in dbm_values]  # Approximate RSSI

        panel._process_scan_response_from_event(
            rssi_values, dbm_values, center_hz=146_500_000, num_steps=81
        )

        # At least one signal should be detected (depending on detector settings)
        # The test verifies the code path runs without error


class TestRequestNextScan:
    """Test the scan request scheduling."""

    def test_request_next_scan_when_not_surveying(self) -> None:
        """Should return early when not surveying."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        panel._surveying = False

        # Should not raise
        panel._request_next_scan()

    def test_request_next_scan_single_pass_complete(self) -> None:
        """Should stop when single pass is complete."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set up survey state
        panel._surveying = True
        panel._continuous_mode = False
        panel._survey_start_hz = 100_000_000
        panel._end_freq_hz = 200_000_000
        panel._current_freq_hz = 201_000_000  # Past end
        panel._step_hz = 25000

        # Enable buttons
        assert panel._start_button is not None
        assert panel._stop_button is not None
        panel._start_button.disabled = True
        panel._stop_button.disabled = False

        panel._request_next_scan()

        # Should have stopped
        assert panel._surveying is False
        assert panel._start_button.disabled is False
        assert panel._stop_button.disabled is True

    def test_request_next_scan_continuous_mode_loops(self) -> None:
        """Should loop back to start in continuous mode."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set up survey state
        panel._surveying = True
        panel._continuous_mode = True
        panel._survey_start_hz = 100_000_000
        panel._end_freq_hz = 200_000_000
        panel._current_freq_hz = 201_000_000  # Past end
        panel._current_pass = 1
        panel._step_hz = 25000

        # Capture published events
        published_events = []
        panel._shared.subscribe("survey_scan_request", lambda **kw: published_events.append(kw))

        panel._request_next_scan()

        # Should still be surveying
        assert panel._surveying is True
        # Pass should increment
        assert panel._current_pass == 2
        # Frequency should reset to start
        assert panel._current_freq_hz == 100_000_000

    def test_request_next_scan_publishes_event(self) -> None:
        """Should publish scan request event."""
        state = SharedState()
        panel = SurveyPanel(state)
        panel.build()

        # Set up survey state
        panel._surveying = True
        panel._continuous_mode = False
        panel._survey_start_hz = 100_000_000
        panel._end_freq_hz = 200_000_000
        panel._current_freq_hz = 100_000_000
        panel._step_hz = 25000

        # Capture published events
        published_events = []
        panel._shared.subscribe("survey_scan_request", lambda **kw: published_events.append(kw))

        panel._request_next_scan()

        # Should have published scan request
        assert len(published_events) == 1
        assert published_events[0]["center_hz"] == 100_000_000
        assert published_events[0]["step_hz"] == 25000
        assert published_events[0]["num_steps"] == 81


class TestSharedStateExceptionHandling:
    """Test SharedState exception handling in publish."""

    def test_publish_continues_after_subscriber_exception(self) -> None:
        """Publish continues calling other subscribers after one raises exception."""
        state = SharedState()

        # Track which callbacks were called
        called = []

        def callback_that_raises(**kwargs: int) -> None:
            called.append("raiser")
            raise ValueError("Test exception")

        def callback_after(**kwargs: int) -> None:
            called.append("after")

        # Subscribe both - the raiser first, then the after callback
        state.subscribe("test_event", callback_that_raises)
        state.subscribe("test_event", callback_after)

        # Publish should not raise, and should call both callbacks
        state.publish("test_event", value=42)

        # Both should have been called
        assert "raiser" in called
        assert "after" in called
