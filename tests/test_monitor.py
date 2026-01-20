"""
Tests for automatic signal monitoring.

This module tests the MonitorMode class including signal detection logic,
state transitions, timeout handling, and blacklist filtering.
"""

from unittest.mock import patch
import time

import pytest

from quanshnoop.analyzer.monitor import MonitorConfig, MonitorMode, MonitorState


class TestMonitorConfig:
    """Test suite for MonitorConfig dataclass."""

    def test_default_config(self):
        """Test MonitorConfig with default values."""
        config = MonitorConfig()

        assert config.threshold_dbm == -100.0
        assert config.rx_timeout_seconds == 10.0
        assert config.total_timeout_seconds == 120.0
        assert config.blacklist_hz == set()
        assert config.min_signal_count == 3

    def test_custom_config(self):
        """Test MonitorConfig with custom values."""
        blacklist = {146_520_000, 146_540_000}
        config = MonitorConfig(
            threshold_dbm=-90.0,
            rx_timeout_seconds=5.0,
            total_timeout_seconds=60.0,
            blacklist_hz=blacklist,
            min_signal_count=2,
        )

        assert config.threshold_dbm == -90.0
        assert config.rx_timeout_seconds == 5.0
        assert config.total_timeout_seconds == 60.0
        assert config.blacklist_hz == blacklist
        assert config.min_signal_count == 2


class TestMonitorModeInit:
    """Test suite for MonitorMode initialization."""

    def test_default_initialization(self):
        """Test MonitorMode with default config."""
        monitor = MonitorMode()

        assert monitor.state == MonitorState.IDLE
        assert monitor.config.threshold_dbm == -100.0
        assert monitor.monitoring_frequency_hz is None

    def test_custom_config_initialization(self):
        """Test MonitorMode with custom config."""
        config = MonitorConfig(threshold_dbm=-85.0, min_signal_count=1)
        monitor = MonitorMode(config)

        assert monitor.state == MonitorState.IDLE
        assert monitor.config.threshold_dbm == -85.0
        assert monitor.config.min_signal_count == 1


class TestMonitorModeStateTransitions:
    """Test suite for state transitions."""

    def test_start_transitions_to_scanning(self):
        """Test that start() transitions from IDLE to SCANNING."""
        monitor = MonitorMode()
        assert monitor.state == MonitorState.IDLE

        monitor.start()
        assert monitor.state == MonitorState.SCANNING

    def test_stop_transitions_to_idle(self):
        """Test that stop() transitions to IDLE."""
        monitor = MonitorMode()
        monitor.start()
        assert monitor.state == MonitorState.SCANNING

        monitor.stop()
        assert monitor.state == MonitorState.IDLE

    def test_stop_clears_state(self):
        """Test that stop() clears all internal state."""
        monitor = MonitorMode()
        monitor.start()
        monitor._monitoring_freq_hz = 146_520_000
        monitor._signal_count = 5

        monitor.stop()

        assert monitor._monitoring_freq_hz is None
        assert monitor._signal_count == 0


class TestSignalDetection:
    """Test suite for signal detection logic."""

    def test_no_signal_detected_below_threshold(self):
        """Test that weak signals below threshold are ignored."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=1)
        monitor = MonitorMode(config)
        monitor.start()

        frequencies = [146_000_000, 146_010_000, 146_020_000]
        dbm_values = [-120.0, -115.0, -110.0]

        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)

        assert state == MonitorState.SCANNING
        assert freq is None

    def test_signal_detected_above_threshold(self):
        """Test that strong signal above threshold triggers monitoring."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=1)
        monitor = MonitorMode(config)
        monitor.start()

        frequencies = [146_000_000, 146_010_000, 146_020_000]
        dbm_values = [-120.0, -95.0, -110.0]

        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)

        assert state == MonitorState.MONITORING
        assert freq == 146_010_000

    def test_min_signal_count_requirement(self):
        """Test that signal must be detected min_signal_count times."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=3)
        monitor = MonitorMode(config)
        monitor.start()

        frequencies = [146_000_000]
        dbm_values = [-95.0]

        # First detection
        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)
        assert state == MonitorState.SCANNING
        assert freq is None

        # Second detection
        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)
        assert state == MonitorState.SCANNING
        assert freq is None

        # Third detection - should trigger
        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)
        assert state == MonitorState.MONITORING
        assert freq == 146_000_000

    def test_signal_count_resets_on_no_signal(self):
        """Test that signal counter resets when signal disappears."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=3)
        monitor = MonitorMode(config)
        monitor.start()

        frequencies = [146_000_000]
        strong = [-95.0]
        weak = [-120.0]

        # Two detections
        monitor.analyze_spectrum(frequencies, strong)
        monitor.analyze_spectrum(frequencies, strong)
        assert monitor._signal_count == 2

        # Signal disappears
        monitor.analyze_spectrum(frequencies, weak)
        assert monitor._signal_count == 0

    def test_strongest_signal_selected(self):
        """Test that the strongest signal is selected when multiple present."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=1)
        monitor = MonitorMode(config)
        monitor.start()

        frequencies = [146_000_000, 146_010_000, 146_020_000]
        dbm_values = [-95.0, -85.0, -90.0]

        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)

        assert freq == 146_010_000  # Strongest signal (-85 dBm)


class TestBlacklist:
    """Test suite for blacklist filtering."""

    def test_blacklisted_frequency_ignored(self):
        """Test that blacklisted frequencies are ignored."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=1, blacklist_hz={146_010_000})
        monitor = MonitorMode(config)
        monitor.start()

        frequencies = [146_000_000, 146_010_000, 146_020_000]
        dbm_values = [-120.0, -85.0, -95.0]

        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)

        # Should tune to 146_020_000, not the stronger blacklisted 146_010_000
        assert freq == 146_020_000

    def test_add_to_blacklist(self):
        """Test adding frequency to blacklist."""
        monitor = MonitorMode()

        monitor.add_to_blacklist(146_520_000)

        assert 146_520_000 in monitor.config.blacklist_hz

    def test_remove_from_blacklist(self):
        """Test removing frequency from blacklist."""
        monitor = MonitorMode()
        monitor.add_to_blacklist(146_520_000)

        monitor.remove_from_blacklist(146_520_000)

        assert 146_520_000 not in monitor.config.blacklist_hz

    def test_remove_nonexistent_from_blacklist(self):
        """Test that removing nonexistent frequency doesn't error."""
        monitor = MonitorMode()

        # Should not raise
        monitor.remove_from_blacklist(146_520_000)

        assert 146_520_000 not in monitor.config.blacklist_hz


class TestMonitoringState:
    """Test suite for MONITORING state behavior."""

    def test_signal_present_remains_monitoring(self):
        """Test that monitoring continues when signal is present."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=1)
        monitor = MonitorMode(config)
        monitor.start()

        frequencies = [146_010_000]
        dbm_values = [-95.0]

        # Initial detection
        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)
        assert state == MonitorState.MONITORING

        # Signal still present
        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)
        assert state == MonitorState.MONITORING
        assert freq is None  # No tune command needed

    def test_frequency_drift_tolerance(self):
        """Test that small frequency drifts are tolerated."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=1)
        monitor = MonitorMode(config)
        monitor.start()

        # Initial detection at 146.010 MHz
        frequencies = [146_010_000]
        dbm_values = [-95.0]
        monitor.analyze_spectrum(frequencies, dbm_values)
        assert monitor.state == MonitorState.MONITORING

        # Signal drifted to 146.030 MHz (20 kHz drift - within 50 kHz tolerance)
        frequencies = [146_030_000]
        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)

        assert state == MonitorState.MONITORING
        assert freq is None


class TestTimeouts:
    """Test suite for timeout handling."""

    @patch("quanshnoop.analyzer.monitor.time.monotonic")
    def test_rx_timeout_returns_to_scanning(self, mock_time):
        """Test that RX timeout returns to scanning."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=1, rx_timeout_seconds=10.0)
        monitor = MonitorMode(config)
        monitor.start()

        # Initial detection at t=0
        mock_time.return_value = 0.0
        frequencies = [146_010_000]
        dbm_values = [-95.0]
        monitor.analyze_spectrum(frequencies, dbm_values)
        assert monitor.state == MonitorState.MONITORING

        # Signal lost, check at t=5 (within timeout)
        mock_time.return_value = 5.0
        weak = [-120.0]
        state, freq = monitor.analyze_spectrum(frequencies, weak)
        assert state == MonitorState.MONITORING

        # Still no signal at t=11 (past timeout)
        mock_time.return_value = 11.0
        state, freq = monitor.analyze_spectrum(frequencies, weak)
        assert state == MonitorState.SCANNING

    @patch("quanshnoop.analyzer.monitor.time.monotonic")
    def test_total_timeout_returns_to_scanning(self, mock_time):
        """Test that total timeout returns to scanning even with signal present."""
        config = MonitorConfig(
            threshold_dbm=-100.0, min_signal_count=1, total_timeout_seconds=120.0
        )
        monitor = MonitorMode(config)
        monitor.start()

        # Initial detection at t=0
        mock_time.return_value = 0.0
        frequencies = [146_010_000]
        dbm_values = [-95.0]
        monitor.analyze_spectrum(frequencies, dbm_values)
        assert monitor.state == MonitorState.MONITORING

        # Signal still present at t=100 (within timeout)
        mock_time.return_value = 100.0
        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)
        assert state == MonitorState.MONITORING

        # Signal still present at t=130 (past total timeout)
        mock_time.return_value = 130.0
        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)
        assert state == MonitorState.SCANNING

    @patch("quanshnoop.analyzer.monitor.time.monotonic")
    def test_signal_reappears_before_timeout(self, mock_time):
        """Test that signal reappearing resets RX timeout."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=1, rx_timeout_seconds=10.0)
        monitor = MonitorMode(config)
        monitor.start()

        # Initial detection at t=0
        mock_time.return_value = 0.0
        frequencies = [146_010_000]
        strong = [-95.0]
        weak = [-120.0]
        monitor.analyze_spectrum(frequencies, strong)
        assert monitor.state == MonitorState.MONITORING

        # Signal lost at t=5
        mock_time.return_value = 5.0
        monitor.analyze_spectrum(frequencies, weak)

        # Signal returns at t=8 (before timeout at t=15)
        mock_time.return_value = 8.0
        state, freq = monitor.analyze_spectrum(frequencies, strong)
        assert state == MonitorState.MONITORING

        # Still monitoring at t=20 (would have timed out at t=15 without reappearance)
        mock_time.return_value = 20.0
        state, freq = monitor.analyze_spectrum(frequencies, strong)
        assert state == MonitorState.MONITORING


class TestMonitoringFrequencyProperty:
    """Test suite for monitoring_frequency_hz property."""

    def test_property_none_when_not_monitoring(self):
        """Test that property returns None when not monitoring."""
        monitor = MonitorMode()
        assert monitor.monitoring_frequency_hz is None

        monitor.start()
        assert monitor.monitoring_frequency_hz is None

    def test_property_returns_frequency_when_monitoring(self):
        """Test that property returns frequency when monitoring."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=1)
        monitor = MonitorMode(config)
        monitor.start()

        frequencies = [146_010_000]
        dbm_values = [-95.0]
        monitor.analyze_spectrum(frequencies, dbm_values)

        assert monitor.monitoring_frequency_hz == 146_010_000

    def test_property_clears_after_stop(self):
        """Test that property clears when monitoring stops."""
        config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=1)
        monitor = MonitorMode(config)
        monitor.start()

        frequencies = [146_010_000]
        dbm_values = [-95.0]
        monitor.analyze_spectrum(frequencies, dbm_values)
        assert monitor.monitoring_frequency_hz == 146_010_000

        monitor.stop()
        assert monitor.monitoring_frequency_hz is None


class TestIdleState:
    """Test suite for IDLE state behavior."""

    def test_analyze_in_idle_returns_idle(self):
        """Test that analyzing spectrum in IDLE state does nothing."""
        monitor = MonitorMode()
        assert monitor.state == MonitorState.IDLE

        frequencies = [146_010_000]
        dbm_values = [-95.0]
        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)

        assert state == MonitorState.IDLE
        assert freq is None

    def test_start_resets_signal_count(self):
        """Test that start() resets signal counter."""
        monitor = MonitorMode()
        monitor._signal_count = 5

        monitor.start()

        assert monitor._signal_count == 0


class TestEdgeCases:
    """Test suite for edge cases."""

    def test_empty_spectrum_data(self):
        """Test handling of empty frequency/dbm lists."""
        monitor = MonitorMode()
        monitor.start()

        state, freq = monitor.analyze_spectrum([], [])

        assert state == MonitorState.SCANNING
        assert freq is None

    def test_all_frequencies_blacklisted(self):
        """Test when all detected frequencies are blacklisted."""
        config = MonitorConfig(
            threshold_dbm=-100.0,
            min_signal_count=1,
            blacklist_hz={146_000_000, 146_010_000, 146_020_000},
        )
        monitor = MonitorMode(config)
        monitor.start()

        frequencies = [146_000_000, 146_010_000, 146_020_000]
        dbm_values = [-95.0, -90.0, -85.0]

        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)

        # Should not tune since all are blacklisted
        assert state == MonitorState.SCANNING
        assert freq is None

    def test_mismatched_frequencies_dbm_lengths(self):
        """Test handling of mismatched input list lengths."""
        monitor = MonitorMode()
        monitor.start()

        frequencies = [146_000_000, 146_010_000]
        dbm_values = [-95.0]  # Shorter list

        # Should handle gracefully (zip will stop at shortest)
        state, freq = monitor.analyze_spectrum(frequencies, dbm_values)

        assert state == MonitorState.SCANNING  # or whatever appropriate behavior
