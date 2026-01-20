"""
Tests for signal detection in spectrum data.

This module tests the SignalDetector class including threshold-based
detection, hysteresis, bandwidth estimation, and configuration.
"""

from datetime import datetime

import pytest

from quanshnoop.analyzer.detector import DetectedSignal, SignalDetector
from quanshnoop.radio.commands import SpectrumData


class TestDetectedSignal:
    """Test suite for DetectedSignal dataclass."""

    def test_detected_signal_creation(self):
        """Test creating DetectedSignal with all fields."""
        signal = DetectedSignal(
            frequency_hz=146_520_000,
            peak_rssi=120,
            peak_dbm=-100.0,
            bandwidth_hz=25_000,
            start_freq_hz=146_507_500,
            end_freq_hz=146_532_500,
        )

        assert signal.frequency_hz == 146_520_000
        assert signal.peak_rssi == 120
        assert signal.peak_dbm == -100.0
        assert signal.bandwidth_hz == 25_000
        assert signal.start_freq_hz == 146_507_500
        assert signal.end_freq_hz == 146_532_500


class TestSignalDetectorInit:
    """Test suite for SignalDetector initialization."""

    def test_default_initialization(self):
        """Test SignalDetector with default parameters."""
        detector = SignalDetector()

        assert detector.threshold_dbm == -100.0
        assert detector.min_signal_width == 1
        assert detector.hysteresis_dbm == 3.0

    def test_custom_initialization(self):
        """Test SignalDetector with custom parameters."""
        detector = SignalDetector(
            threshold_dbm=-90.0,
            min_signal_width=3,
            hysteresis_dbm=5.0,
        )

        assert detector.threshold_dbm == -90.0
        assert detector.min_signal_width == 3
        assert detector.hysteresis_dbm == 5.0

    def test_invalid_min_signal_width_zero(self):
        """Test that min_signal_width of 0 raises ValueError."""
        with pytest.raises(ValueError, match="min_signal_width must be >= 1"):
            SignalDetector(min_signal_width=0)

    def test_invalid_min_signal_width_negative(self):
        """Test that negative min_signal_width raises ValueError."""
        with pytest.raises(ValueError, match="min_signal_width must be >= 1"):
            SignalDetector(min_signal_width=-1)

    def test_invalid_hysteresis_negative(self):
        """Test that negative hysteresis_dbm raises ValueError."""
        with pytest.raises(ValueError, match="hysteresis_dbm must be >= 0"):
            SignalDetector(hysteresis_dbm=-1.0)

    def test_zero_hysteresis_allowed(self):
        """Test that zero hysteresis is allowed."""
        detector = SignalDetector(hysteresis_dbm=0.0)
        assert detector.hysteresis_dbm == 0.0


class TestSignalDetectorConfigure:
    """Test suite for SignalDetector.configure()."""

    def test_configure_threshold_dbm(self):
        """Test configuring threshold_dbm."""
        detector = SignalDetector()
        detector.configure(threshold_dbm=-95.0)

        assert detector.threshold_dbm == -95.0
        assert detector.min_signal_width == 1  # Unchanged
        assert detector.hysteresis_dbm == 3.0  # Unchanged

    def test_configure_min_signal_width(self):
        """Test configuring min_signal_width."""
        detector = SignalDetector()
        detector.configure(min_signal_width=5)

        assert detector.threshold_dbm == -100.0  # Unchanged
        assert detector.min_signal_width == 5
        assert detector.hysteresis_dbm == 3.0  # Unchanged

    def test_configure_hysteresis_dbm(self):
        """Test configuring hysteresis_dbm."""
        detector = SignalDetector()
        detector.configure(hysteresis_dbm=10.0)

        assert detector.threshold_dbm == -100.0  # Unchanged
        assert detector.min_signal_width == 1  # Unchanged
        assert detector.hysteresis_dbm == 10.0

    def test_configure_multiple_parameters(self):
        """Test configuring multiple parameters at once."""
        detector = SignalDetector()
        detector.configure(threshold_dbm=-85.0, min_signal_width=2, hysteresis_dbm=4.0)

        assert detector.threshold_dbm == -85.0
        assert detector.min_signal_width == 2
        assert detector.hysteresis_dbm == 4.0

    def test_configure_no_parameters(self):
        """Test configure with no parameters leaves settings unchanged."""
        detector = SignalDetector(threshold_dbm=-90.0, min_signal_width=3, hysteresis_dbm=5.0)
        detector.configure()

        assert detector.threshold_dbm == -90.0
        assert detector.min_signal_width == 3
        assert detector.hysteresis_dbm == 5.0

    def test_configure_invalid_min_signal_width(self):
        """Test configure with invalid min_signal_width raises ValueError."""
        detector = SignalDetector()

        with pytest.raises(ValueError, match="min_signal_width must be >= 1"):
            detector.configure(min_signal_width=0)

    def test_configure_invalid_hysteresis(self):
        """Test configure with invalid hysteresis raises ValueError."""
        detector = SignalDetector()

        with pytest.raises(ValueError, match="hysteresis_dbm must be >= 0"):
            detector.configure(hysteresis_dbm=-1.0)


class TestSignalDetectorDetect:
    """Test suite for SignalDetector.detect()."""

    def test_detect_empty_spectrum(self):
        """Test detection on empty spectrum returns empty list."""
        detector = SignalDetector()
        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=148_000_000,
            step_hz=25_000,
            rssi_values=[],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert signals == []

    def test_detect_no_signals_all_below_threshold(self):
        """Test detection when all values are below threshold."""
        detector = SignalDetector(threshold_dbm=-100.0)
        # RSSI values that convert to dBm below -100
        # dBm = (rssi / 2) - 160, so rssi < 120 gives dBm < -100
        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_100_000,
            step_hz=25_000,
            rssi_values=[10, 20, 30, 40, 50],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 0

    def test_detect_single_signal_single_bin(self):
        """Test detection of single signal in one bin."""
        detector = SignalDetector(threshold_dbm=-100.0, min_signal_width=1)
        # RSSI 120 -> dBm = (120/2) - 160 = -100.0
        # RSSI 130 -> dBm = (130/2) - 160 = -95.0 (above threshold)
        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_100_000,
            step_hz=25_000,
            rssi_values=[10, 10, 130, 10, 10],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 1
        assert signals[0].frequency_hz == 144_050_000
        assert signals[0].peak_rssi == 130
        assert signals[0].peak_dbm == -95.0
        assert signals[0].bandwidth_hz == 25_000
        assert signals[0].start_freq_hz == 144_050_000
        assert signals[0].end_freq_hz == 144_050_000

    def test_detect_single_signal_multiple_bins(self):
        """Test detection of signal spanning multiple bins."""
        detector = SignalDetector(threshold_dbm=-100.0, min_signal_width=1)
        # Create a signal that spans 3 bins
        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_100_000,
            step_hz=25_000,
            rssi_values=[10, 140, 160, 140, 10],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 1
        # Peak should be at index 2 (RSSI 160)
        assert signals[0].frequency_hz == 144_050_000
        assert signals[0].peak_rssi == 160
        assert signals[0].peak_dbm == -80.0
        # Bandwidth: 3 bins * 25kHz = 75kHz
        assert signals[0].bandwidth_hz == 75_000
        assert signals[0].start_freq_hz == 144_025_000
        assert signals[0].end_freq_hz == 144_075_000

    def test_detect_multiple_signals(self):
        """Test detection of multiple distinct signals."""
        detector = SignalDetector(threshold_dbm=-100.0, min_signal_width=1)
        # Two signals separated by low RSSI
        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_200_000,
            step_hz=25_000,
            rssi_values=[10, 140, 10, 10, 150, 10, 10, 160, 10],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 3
        # First signal
        assert signals[0].frequency_hz == 144_025_000
        assert signals[0].peak_rssi == 140
        # Second signal
        assert signals[1].frequency_hz == 144_100_000
        assert signals[1].peak_rssi == 150
        # Third signal
        assert signals[2].frequency_hz == 144_175_000
        assert signals[2].peak_rssi == 160

    def test_detect_hysteresis_extends_signal(self):
        """Test that hysteresis extends signal below main threshold."""
        # Threshold -100.0, hysteresis 3.0 -> hysteresis threshold -103.0
        # RSSI 120 -> -100.0 dBm (at main threshold)
        # RSSI 114 -> -103.0 dBm (at hysteresis threshold)
        # RSSI 115 -> -102.5 dBm (above hysteresis, below main)
        detector = SignalDetector(threshold_dbm=-100.0, hysteresis_dbm=3.0, min_signal_width=1)

        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_125_000,
            step_hz=25_000,
            rssi_values=[10, 140, 115, 115, 10, 10],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 1
        # Signal should extend through bins with RSSI 115 (above hysteresis threshold)
        assert signals[0].bandwidth_hz == 75_000  # 3 bins
        assert signals[0].start_freq_hz == 144_025_000
        assert signals[0].end_freq_hz == 144_075_000

    def test_detect_hysteresis_separates_signals(self):
        """Test that dip below hysteresis threshold separates signals."""
        detector = SignalDetector(threshold_dbm=-100.0, hysteresis_dbm=3.0, min_signal_width=1)

        # Two peaks with a dip below hysteresis threshold between them
        # RSSI 113 -> -103.5 dBm (below hysteresis threshold)
        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_100_000,
            step_hz=25_000,
            rssi_values=[10, 140, 113, 140, 10],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        # Should detect as two separate signals
        assert len(signals) == 2

    def test_detect_min_signal_width_filter(self):
        """Test that signals below min_signal_width are filtered out."""
        detector = SignalDetector(threshold_dbm=-100.0, min_signal_width=3)

        # Two potential signals: one 2 bins wide, one 3 bins wide
        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_200_000,
            step_hz=25_000,
            rssi_values=[10, 140, 140, 10, 10, 150, 150, 150, 10],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        # Only the 3-bin signal should be detected
        assert len(signals) == 1
        assert signals[0].bandwidth_hz == 75_000
        # Peak at index 5 (first occurrence of RSSI 150)
        assert signals[0].frequency_hz == 144_125_000

    def test_detect_signal_at_start_of_spectrum(self):
        """Test detection of signal at start of spectrum."""
        detector = SignalDetector(threshold_dbm=-100.0, min_signal_width=1)

        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_100_000,
            step_hz=25_000,
            rssi_values=[140, 140, 10, 10, 10],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 1
        assert signals[0].start_freq_hz == 144_000_000
        assert signals[0].bandwidth_hz == 50_000

    def test_detect_signal_at_end_of_spectrum(self):
        """Test detection of signal at end of spectrum."""
        detector = SignalDetector(threshold_dbm=-100.0, min_signal_width=1)

        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_100_000,
            step_hz=25_000,
            rssi_values=[10, 10, 10, 140, 140],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 1
        assert signals[0].end_freq_hz == 144_100_000
        assert signals[0].bandwidth_hz == 50_000

    def test_detect_entire_spectrum_is_signal(self):
        """Test detection when entire spectrum is above threshold."""
        detector = SignalDetector(threshold_dbm=-100.0, min_signal_width=1)

        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_100_000,
            step_hz=25_000,
            rssi_values=[140, 150, 160, 150, 140],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 1
        assert signals[0].start_freq_hz == 144_000_000
        assert signals[0].end_freq_hz == 144_100_000
        assert signals[0].bandwidth_hz == 125_000  # 5 bins
        assert signals[0].peak_rssi == 160
        assert signals[0].frequency_hz == 144_050_000  # Peak at center

    def test_detect_zero_hysteresis(self):
        """Test detection with zero hysteresis."""
        detector = SignalDetector(threshold_dbm=-100.0, hysteresis_dbm=0.0)

        # With zero hysteresis, threshold and hysteresis threshold are the same
        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_100_000,
            step_hz=25_000,
            rssi_values=[10, 140, 120, 140, 10],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        # RSSI 120 -> -100.0 dBm (exactly at threshold)
        # With zero hysteresis, this should extend the signal
        assert len(signals) == 1
        assert signals[0].bandwidth_hz == 75_000

    def test_detect_peak_finding(self):
        """Test that peak is correctly identified in multi-bin signal."""
        detector = SignalDetector(threshold_dbm=-100.0, min_signal_width=1)

        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_125_000,
            step_hz=25_000,
            rssi_values=[10, 140, 180, 160, 140, 10],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 1
        # Peak should be at index 2 (RSSI 180)
        assert signals[0].peak_rssi == 180
        assert signals[0].peak_dbm == -70.0
        assert signals[0].frequency_hz == 144_050_000

    def test_detect_different_threshold_levels(self):
        """Test detection with different threshold levels."""
        spectrum = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_100_000,
            step_hz=25_000,
            rssi_values=[10, 130, 150, 170, 10],
            timestamp=datetime.now(),
        )

        # Low threshold: detects signal
        detector_low = SignalDetector(threshold_dbm=-100.0)
        signals_low = detector_low.detect(spectrum)
        assert len(signals_low) == 1

        # High threshold: no signal detected
        # RSSI 170 -> -75.0 dBm
        detector_high = SignalDetector(threshold_dbm=-70.0)
        signals_high = detector_high.detect(spectrum)
        assert len(signals_high) == 0

    def test_detect_frequency_calculation(self):
        """Test that frequencies are correctly calculated."""
        detector = SignalDetector(threshold_dbm=-100.0, min_signal_width=1)

        spectrum = SpectrumData(
            start_hz=146_000_000,
            end_hz=146_100_000,
            step_hz=10_000,  # 10 kHz steps
            rssi_values=[10, 10, 10, 140, 10, 10, 10, 10, 10, 10, 10],
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 1
        # Peak at index 3: 146_000_000 + (3 * 10_000) = 146_030_000
        assert signals[0].frequency_hz == 146_030_000
        assert signals[0].start_freq_hz == 146_030_000
        assert signals[0].end_freq_hz == 146_030_000
        assert signals[0].bandwidth_hz == 10_000

    def test_detect_realistic_fm_broadcast(self):
        """Test detection on realistic FM broadcast band scenario."""
        detector = SignalDetector(threshold_dbm=-90.0, min_signal_width=2)

        # Simulate FM broadcast: strong signals at typical FM stations
        # with noise floor at RSSI ~10-20
        # RSSI 140 -> -90 dBm (at threshold)
        # RSSI 160 -> -80 dBm (strong)
        spectrum = SpectrumData(
            start_hz=88_000_000,
            end_hz=108_000_000,
            step_hz=100_000,  # 100 kHz steps
            rssi_values=(
                [15] * 30  # Noise floor
                + [140, 160, 180, 160, 140]  # Strong station at 91 MHz
                + [15] * 50
                + [140, 160, 140]  # Weaker station at 96.5 MHz (RSSI 140 = -90 dBm)
                + [15] * 116
            ),
            timestamp=datetime.now(),
        )

        signals = detector.detect(spectrum)

        assert len(signals) == 2
        # Strong station
        assert signals[0].peak_rssi == 180
        assert signals[0].bandwidth_hz == 500_000  # 5 bins * 100kHz
        # Weaker station
        assert signals[1].peak_rssi == 160
        assert signals[1].bandwidth_hz == 300_000  # 3 bins * 100kHz
