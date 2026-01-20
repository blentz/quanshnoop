"""
Tests for peak detection with rolling noise floor.

This module tests the PeakDetector and RollingNoiseFloor classes for
spectrum survey mode signal detection.
"""

import pytest

from quanshnoop.analyzer.peak_detector import DetectedPeak, PeakDetector, RollingNoiseFloor


class TestDetectedPeak:
    """Test suite for DetectedPeak dataclass."""

    def test_detected_peak_creation(self) -> None:
        """Test creating DetectedPeak with all fields."""
        peak = DetectedPeak(
            frequency_hz=146_520_000,
            rssi_dbm=-85.0,
            noise_floor_dbm=-100.0,
            snr_db=15.0,
        )

        assert peak.frequency_hz == 146_520_000
        assert peak.rssi_dbm == -85.0
        assert peak.noise_floor_dbm == -100.0
        assert peak.snr_db == 15.0

    def test_detected_peak_immutable(self) -> None:
        """Test that DetectedPeak is immutable (frozen)."""
        peak = DetectedPeak(
            frequency_hz=146_520_000,
            rssi_dbm=-85.0,
            noise_floor_dbm=-100.0,
            snr_db=15.0,
        )

        with pytest.raises(AttributeError):
            peak.frequency_hz = 146_525_000  # type: ignore


class TestRollingNoiseFloor:
    """Test suite for RollingNoiseFloor."""

    def test_init_default_window(self) -> None:
        """Test RollingNoiseFloor with default window size."""
        nf = RollingNoiseFloor()
        assert nf._window_size == 20

    def test_init_custom_window(self) -> None:
        """Test RollingNoiseFloor with custom window size."""
        nf = RollingNoiseFloor(window_size=10)
        assert nf._window_size == 10

    def test_init_invalid_window_zero(self) -> None:
        """Test that window_size of 0 raises ValueError."""
        with pytest.raises(ValueError, match="window_size must be >= 1"):
            RollingNoiseFloor(window_size=0)

    def test_init_invalid_window_negative(self) -> None:
        """Test that negative window_size raises ValueError."""
        with pytest.raises(ValueError, match="window_size must be >= 1"):
            RollingNoiseFloor(window_size=-5)

    def test_calculate_empty_input(self) -> None:
        """Test calculate with empty input returns empty list."""
        nf = RollingNoiseFloor()
        result = nf.calculate([])
        assert result == []

    def test_calculate_single_value(self) -> None:
        """Test calculate with single value."""
        nf = RollingNoiseFloor(window_size=3)
        result = nf.calculate([-100.0])
        assert len(result) == 1
        # With only one bin, noise floor equals the signal
        assert result[0] == -100.0

    def test_calculate_uniform_values(self) -> None:
        """Test calculate with uniform values (all same)."""
        nf = RollingNoiseFloor(window_size=5)
        values = [-100.0] * 10
        result = nf.calculate(values)

        assert len(result) == 10
        # All noise floor estimates should be -100.0
        for noise in result:
            assert abs(noise - (-100.0)) < 0.01

    def test_calculate_excludes_center_bin(self) -> None:
        """Test that center bin is excluded from noise calculation."""
        nf = RollingNoiseFloor(window_size=3)
        # Window size 3 means 1 bin on each side of center
        # Values: noise at -100, peak at -80, noise at -100
        values = [-100.0, -80.0, -100.0]
        result = nf.calculate(values)

        # For index 1 (the peak): should average bins 0 and 2, excluding bin 1
        # Average of -100 and -100 = -100
        assert abs(result[1] - (-100.0)) < 0.01

    def test_calculate_window_size_3(self) -> None:
        """Test calculate with window size 3."""
        nf = RollingNoiseFloor(window_size=3)
        values = [-100.0, -95.0, -90.0, -95.0, -100.0]
        result = nf.calculate(values)

        assert len(result) == 5
        # Index 0: only bin 1 available (bin -1 doesn't exist)
        assert abs(result[0] - (-95.0)) < 0.01
        # Index 1: average of bins 0 and 2
        assert abs(result[1] - (-95.0)) < 0.01
        # Index 2: average of bins 1 and 3
        assert abs(result[2] - (-95.0)) < 0.01
        # Index 3: average of bins 2 and 4
        assert abs(result[3] - (-95.0)) < 0.01
        # Index 4: only bin 3 available (bin 5 doesn't exist)
        assert abs(result[4] - (-95.0)) < 0.01

    def test_calculate_edge_cases(self) -> None:
        """Test calculate handles edge cases at spectrum boundaries."""
        nf = RollingNoiseFloor(window_size=5)
        values = [-100.0, -100.0, -80.0, -100.0, -100.0]
        result = nf.calculate(values)

        assert len(result) == 5
        # At edges, uses available bins
        # Index 0: bins 1, 2, 3, 4 (no -1, no -2)
        # Index 2 (peak): bins 0, 1, 3, 4 (excluding center bin 2)
        expected_avg = (-100.0 - 100.0 - 100.0 - 100.0) / 4.0
        assert abs(result[2] - expected_avg) < 0.01

    def test_calculate_larger_window(self) -> None:
        """Test calculate with larger window size."""
        nf = RollingNoiseFloor(window_size=10)
        # Create noise floor with a peak in the middle
        values = [-100.0] * 5 + [-70.0] + [-100.0] * 5
        result = nf.calculate(values)

        assert len(result) == 11
        # The peak's noise floor should be calculated from surrounding bins
        # excluding the peak itself, so should be close to -100
        # Window of 10 means 5 bins on each side
        # Index 5 (peak): uses bins 0-4 and 6-10, excluding bin 5
        expected_avg = sum([-100.0] * 10) / 10.0
        assert abs(result[5] - expected_avg) < 0.01

    def test_calculate_realistic_spectrum(self) -> None:
        """Test calculate with realistic spectrum data."""
        nf = RollingNoiseFloor(window_size=20)
        # Simulate noise floor at -100 with a strong signal at -60
        values = (
            [-100.0] * 40
            + [-95.0, -90.0, -80.0, -70.0, -60.0, -70.0, -80.0, -90.0, -95.0]
            + [-100.0] * 40
        )
        result = nf.calculate(values)

        assert len(result) == len(values)
        # Noise floor at peak (index 44) should be close to -100
        # since surrounding bins (excluding the signal) are at -100
        # Window of 20 means 10 bins on each side
        assert result[44] < -90.0  # Should be well below the signal


class TestPeakDetectorInit:
    """Test suite for PeakDetector initialization."""

    def test_init_default_parameters(self) -> None:
        """Test PeakDetector with default parameters."""
        detector = PeakDetector()
        assert detector.threshold_db == 10.0

    def test_init_custom_parameters(self) -> None:
        """Test PeakDetector with custom parameters."""
        detector = PeakDetector(threshold_db=15.0, noise_floor_window=30)
        assert detector.threshold_db == 15.0
        assert detector._noise_floor._window_size == 30

    def test_init_invalid_threshold_zero(self) -> None:
        """Test that threshold_db of 0 raises ValueError."""
        with pytest.raises(ValueError, match="threshold_db must be > 0"):
            PeakDetector(threshold_db=0.0)

    def test_init_invalid_threshold_negative(self) -> None:
        """Test that negative threshold_db raises ValueError."""
        with pytest.raises(ValueError, match="threshold_db must be > 0"):
            PeakDetector(threshold_db=-5.0)

    def test_init_invalid_window_zero(self) -> None:
        """Test that noise_floor_window of 0 raises ValueError."""
        with pytest.raises(ValueError, match="noise_floor_window must be >= 1"):
            PeakDetector(noise_floor_window=0)

    def test_init_invalid_window_negative(self) -> None:
        """Test that negative noise_floor_window raises ValueError."""
        with pytest.raises(ValueError, match="noise_floor_window must be >= 1"):
            PeakDetector(noise_floor_window=-10)


class TestPeakDetectorThresholdProperty:
    """Test suite for PeakDetector threshold_db property."""

    def test_threshold_getter(self) -> None:
        """Test getting threshold_db property."""
        detector = PeakDetector(threshold_db=12.0)
        assert detector.threshold_db == 12.0

    def test_threshold_setter(self) -> None:
        """Test setting threshold_db property."""
        detector = PeakDetector(threshold_db=10.0)
        detector.threshold_db = 20.0
        assert detector.threshold_db == 20.0

    def test_threshold_setter_invalid_zero(self) -> None:
        """Test that setting threshold_db to 0 raises ValueError."""
        detector = PeakDetector()
        with pytest.raises(ValueError, match="threshold_db must be > 0"):
            detector.threshold_db = 0.0

    def test_threshold_setter_invalid_negative(self) -> None:
        """Test that setting threshold_db to negative raises ValueError."""
        detector = PeakDetector()
        with pytest.raises(ValueError, match="threshold_db must be > 0"):
            detector.threshold_db = -5.0


class TestPeakDetectorDetect:
    """Test suite for PeakDetector.detect()."""

    def test_detect_empty_input(self) -> None:
        """Test detect with empty input returns empty list."""
        detector = PeakDetector()
        peaks = detector.detect([], [])
        assert peaks == []

    def test_detect_mismatched_lengths(self) -> None:
        """Test detect raises ValueError for mismatched input lengths."""
        detector = PeakDetector()
        frequencies = [100_000_000, 100_025_000, 100_050_000]
        dbm = [-100.0, -90.0]  # Intentionally wrong length

        with pytest.raises(ValueError, match="must have same length"):
            detector.detect(frequencies, dbm)

    def test_detect_single_bin(self) -> None:
        """Test detect with single bin returns no peaks."""
        detector = PeakDetector()
        frequencies = [100_000_000]
        dbm = [-80.0]

        peaks = detector.detect(frequencies, dbm)
        # With only one bin, can't calculate meaningful noise floor
        assert peaks == []

    def test_detect_no_peaks_all_below_threshold(self) -> None:
        """Test detect when all values are below threshold."""
        detector = PeakDetector(threshold_db=10.0, noise_floor_window=5)
        frequencies = [100_000_000 + i * 25_000 for i in range(10)]
        # Uniform noise floor at -100 dBm
        dbm = [-100.0] * 10

        peaks = detector.detect(frequencies, dbm)
        assert len(peaks) == 0

    def test_detect_single_peak_single_bin(self) -> None:
        """Test detection of single peak in one bin."""
        detector = PeakDetector(threshold_db=10.0, noise_floor_window=5)
        frequencies = [100_000_000 + i * 25_000 for i in range(7)]
        # Noise at -100, peak at -80 (20 dB above noise floor)
        dbm = [-100.0, -100.0, -100.0, -80.0, -100.0, -100.0, -100.0]

        peaks = detector.detect(frequencies, dbm)

        assert len(peaks) == 1
        assert peaks[0].frequency_hz == 100_075_000  # Index 3
        assert abs(peaks[0].rssi_dbm - (-80.0)) < 0.01
        assert peaks[0].noise_floor_dbm < -95.0  # Should be close to -100
        assert peaks[0].snr_db >= 10.0  # Above threshold

    def test_detect_single_peak_multiple_bins(self) -> None:
        """Test detection of peak spanning multiple bins."""
        detector = PeakDetector(threshold_db=10.0, noise_floor_window=7)
        frequencies = [100_000_000 + i * 25_000 for i in range(11)]
        # Noise at -100, wide peak from -85 to -75 and back
        dbm = [-100.0] * 3 + [-85.0, -80.0, -75.0, -80.0, -85.0] + [-100.0] * 3

        peaks = detector.detect(frequencies, dbm)

        # Should detect as single peak at the highest bin
        assert len(peaks) == 1
        assert peaks[0].frequency_hz == 100_125_000  # Index 5 (highest)
        assert abs(peaks[0].rssi_dbm - (-75.0)) < 0.01
        assert peaks[0].snr_db >= 10.0

    def test_detect_multiple_peaks(self) -> None:
        """Test detection of multiple distinct peaks."""
        detector = PeakDetector(threshold_db=10.0, noise_floor_window=5)
        frequencies = [100_000_000 + i * 25_000 for i in range(16)]
        # Three peaks separated by noise floor
        dbm = (
            [-100.0] * 3
            + [-80.0]  # First peak at index 3
            + [-100.0] * 3
            + [-75.0]  # Second peak at index 7
            + [-100.0] * 3
            + [-70.0]  # Third peak at index 11
            + [-100.0] * 4
        )

        peaks = detector.detect(frequencies, dbm)

        assert len(peaks) == 3
        # Verify peaks are sorted by frequency
        assert peaks[0].frequency_hz == 100_075_000  # Index 3
        assert peaks[1].frequency_hz == 100_175_000  # Index 7
        assert peaks[2].frequency_hz == 100_275_000  # Index 11

    def test_detect_peak_grouping(self) -> None:
        """Test that adjacent bins above threshold are grouped into single peak."""
        detector = PeakDetector(threshold_db=10.0, noise_floor_window=7)
        frequencies = [100_000_000 + i * 25_000 for i in range(11)]
        # Three adjacent bins above threshold
        dbm = [-100.0] * 3 + [-85.0, -80.0, -85.0] + [-100.0] * 5

        peaks = detector.detect(frequencies, dbm)

        # Should be grouped into single peak
        assert len(peaks) == 1
        # Peak should be at the highest bin (index 4, -80 dBm)
        assert peaks[0].frequency_hz == 100_100_000
        assert abs(peaks[0].rssi_dbm - (-80.0)) < 0.01

    def test_detect_threshold_adjustment(self) -> None:
        """Test that threshold adjustment affects detection."""
        frequencies = [100_000_000 + i * 25_000 for i in range(7)]
        # Noise at -100, peak at -88 (12 dB above noise)
        dbm = [-100.0, -100.0, -100.0, -88.0, -100.0, -100.0, -100.0]

        # Low threshold: detects peak
        detector_low = PeakDetector(threshold_db=10.0, noise_floor_window=5)
        peaks_low = detector_low.detect(frequencies, dbm)
        assert len(peaks_low) == 1

        # High threshold: no peak detected
        detector_high = PeakDetector(threshold_db=15.0, noise_floor_window=5)
        peaks_high = detector_high.detect(frequencies, dbm)
        assert len(peaks_high) == 0

    def test_detect_peak_at_start_of_spectrum(self) -> None:
        """Test detection of peak at start of spectrum."""
        detector = PeakDetector(threshold_db=10.0, noise_floor_window=5)
        frequencies = [100_000_000 + i * 25_000 for i in range(7)]
        dbm = [-80.0, -85.0, -100.0, -100.0, -100.0, -100.0, -100.0]

        peaks = detector.detect(frequencies, dbm)

        assert len(peaks) == 1
        assert peaks[0].frequency_hz == 100_000_000  # First bin (highest)

    def test_detect_peak_at_end_of_spectrum(self) -> None:
        """Test detection of peak at end of spectrum."""
        detector = PeakDetector(threshold_db=10.0, noise_floor_window=5)
        frequencies = [100_000_000 + i * 25_000 for i in range(7)]
        dbm = [-100.0, -100.0, -100.0, -100.0, -100.0, -85.0, -80.0]

        peaks = detector.detect(frequencies, dbm)

        assert len(peaks) == 1
        assert peaks[0].frequency_hz == 100_150_000  # Last bin (highest)

    def test_detect_snr_calculation(self) -> None:
        """Test that SNR is correctly calculated."""
        detector = PeakDetector(threshold_db=10.0, noise_floor_window=5)
        frequencies = [100_000_000 + i * 25_000 for i in range(7)]
        # Noise at -100, peak at -75 (25 dB SNR expected)
        dbm = [-100.0, -100.0, -100.0, -75.0, -100.0, -100.0, -100.0]

        peaks = detector.detect(frequencies, dbm)

        assert len(peaks) == 1
        # SNR should be approximately 25 dB
        # (actual value depends on how noise floor is calculated)
        assert peaks[0].snr_db > 20.0
        # Verify SNR = rssi - noise_floor
        expected_snr = peaks[0].rssi_dbm - peaks[0].noise_floor_dbm
        assert abs(peaks[0].snr_db - expected_snr) < 0.01

    def test_detect_realistic_fm_broadcast(self) -> None:
        """Test detection on realistic FM broadcast band scenario."""
        detector = PeakDetector(threshold_db=15.0, noise_floor_window=20)

        # Simulate FM broadcast: strong signals at typical FM stations
        # with noise floor at -110 dBm
        frequencies = [88_000_000 + i * 100_000 for i in range(200)]
        dbm = (
            [-110.0] * 40
            + [-95.0, -90.0, -85.0, -80.0, -85.0, -90.0, -95.0]  # Station at 92 MHz
            + [-110.0] * 50
            + [-100.0, -95.0, -90.0, -85.0, -90.0, -95.0, -100.0]  # Station at 97.7 MHz
            + [-110.0] * 96
        )

        peaks = detector.detect(frequencies, dbm)

        # Should detect 2 stations
        assert len(peaks) == 2
        # First station peak at -80 dBm
        assert abs(peaks[0].rssi_dbm - (-80.0)) < 0.01
        # Second station peak at -85 dBm
        assert abs(peaks[1].rssi_dbm - (-85.0)) < 0.01

    def test_detect_weak_signal_near_noise_floor(self) -> None:
        """Test detection of weak signal just above threshold."""
        detector = PeakDetector(threshold_db=5.0, noise_floor_window=5)
        frequencies = [100_000_000 + i * 25_000 for i in range(7)]
        # Noise at -100, weak signal at -94 (6 dB above threshold)
        dbm = [-100.0, -100.0, -100.0, -94.0, -100.0, -100.0, -100.0]

        peaks = detector.detect(frequencies, dbm)

        assert len(peaks) == 1
        assert peaks[0].snr_db > 5.0  # Above threshold

    def test_detect_dynamic_threshold_via_property(self) -> None:
        """Test changing threshold via property affects detection."""
        detector = PeakDetector(threshold_db=10.0, noise_floor_window=5)
        frequencies = [100_000_000 + i * 25_000 for i in range(7)]
        # Noise at -100, peak at -88 (12 dB above noise)
        dbm = [-100.0, -100.0, -100.0, -88.0, -100.0, -100.0, -100.0]

        # Initial threshold: detects peak
        peaks = detector.detect(frequencies, dbm)
        assert len(peaks) == 1

        # Increase threshold: no peak detected
        detector.threshold_db = 15.0
        peaks = detector.detect(frequencies, dbm)
        assert len(peaks) == 0

        # Decrease threshold: detects peak again
        detector.threshold_db = 5.0
        peaks = detector.detect(frequencies, dbm)
        assert len(peaks) == 1
