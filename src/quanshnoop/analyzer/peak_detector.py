"""Peak detection for spectrum survey mode."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DetectedPeak:
    """A detected signal peak."""

    frequency_hz: int
    rssi_dbm: float
    noise_floor_dbm: float
    snr_db: float  # Signal-to-noise ratio (rssi - noise_floor)


class RollingNoiseFloor:
    """Calculate rolling noise floor across frequency spectrum."""

    def __init__(self, window_size: int = 20) -> None:
        """
        Initialize rolling noise floor calculator.

        Args:
            window_size: Number of frequency bins for rolling average

        Raises:
            ValueError: If window_size < 1
        """
        if window_size < 1:
            raise ValueError(f"window_size must be >= 1, got {window_size}")
        self._window_size = window_size

    def calculate(self, dbm_values: Sequence[float]) -> list[float]:
        """
        Calculate noise floor for each frequency bin.

        Uses a rolling average of surrounding bins, excluding the center
        to avoid including the signal itself in the noise calculation.

        For each bin, calculates the average of bins within the window,
        excluding the center bin. At spectrum edges, uses all available bins.

        Args:
            dbm_values: RSSI values in dBm for each frequency bin

        Returns:
            Noise floor estimate for each bin

        Examples:
            >>> nf = RollingNoiseFloor(window_size=3)
            >>> # With window_size=3, uses 1 bin on each side
            >>> values = [-100.0, -95.0, -100.0, -90.0, -100.0]
            >>> noise = nf.calculate(values)
            >>> # For index 1: average of bins 0 and 2, excluding center bin 1
            >>> abs(noise[1] - (-100.0)) < 0.01  # Should be -100.0
            True
        """
        if not dbm_values:
            return []

        n = len(dbm_values)
        noise_floor = []

        # Half window size (bins on each side of center)
        half_window = self._window_size // 2

        for i in range(n):
            # Determine window bounds
            start = max(0, i - half_window)
            end = min(n, i + half_window + 1)

            # Collect values in window, excluding center bin
            window_values = []
            for j in range(start, end):
                if j != i:  # Exclude center bin
                    window_values.append(dbm_values[j])

            # Calculate average (noise floor estimate)
            if window_values:
                avg = sum(window_values) / len(window_values)
            else:
                # Edge case: only one bin in spectrum
                avg = dbm_values[i]

            noise_floor.append(avg)

        return noise_floor


class PeakDetector:
    """Detect signal peaks above noise floor."""

    DEFAULT_THRESHOLD_DB = 10.0

    def __init__(
        self,
        threshold_db: float = DEFAULT_THRESHOLD_DB,
        noise_floor_window: int = 20,
    ) -> None:
        """
        Initialize peak detector.

        Args:
            threshold_db: Minimum dB above noise floor to detect as peak
            noise_floor_window: Window size for noise floor calculation

        Raises:
            ValueError: If threshold_db <= 0
            ValueError: If noise_floor_window < 1

        Examples:
            >>> detector = PeakDetector(threshold_db=15.0, noise_floor_window=10)
            >>> detector.threshold_db
            15.0
        """
        if threshold_db <= 0:
            raise ValueError(f"threshold_db must be > 0, got {threshold_db}")
        if noise_floor_window < 1:
            raise ValueError(f"noise_floor_window must be >= 1, got {noise_floor_window}")

        self._threshold_db = threshold_db
        self._noise_floor = RollingNoiseFloor(noise_floor_window)

    @property
    def threshold_db(self) -> float:
        """Current detection threshold in dB."""
        return self._threshold_db

    @threshold_db.setter
    def threshold_db(self, value: float) -> None:
        """
        Set detection threshold.

        Args:
            value: New threshold in dB

        Raises:
            ValueError: If value <= 0
        """
        if value <= 0:
            raise ValueError(f"threshold_db must be > 0, got {value}")
        self._threshold_db = value

    def detect(
        self,
        frequencies_hz: Sequence[int],
        dbm_values: Sequence[float],
    ) -> list[DetectedPeak]:
        """
        Detect peaks in spectrum data.

        Algorithm:
        1. Calculate noise floor for each bin using rolling average
        2. Find bins where rssi > noise_floor + threshold
        3. Group adjacent bins into single peaks (take highest RSSI)
        4. Return DetectedPeak objects with frequency, RSSI, noise floor, and SNR

        Args:
            frequencies_hz: Frequency for each bin in Hz
            dbm_values: RSSI value for each bin in dBm

        Returns:
            List of detected peaks sorted by frequency

        Raises:
            ValueError: If frequencies_hz and dbm_values have different lengths

        Examples:
            >>> detector = PeakDetector(threshold_db=10.0, noise_floor_window=5)
            >>> frequencies = [100_000_000, 100_025_000, 100_050_000, 100_075_000, 100_100_000]
            >>> # Noise floor at -100 dBm, peak at -80 dBm (20 dB SNR)
            >>> dbm = [-100.0, -100.0, -80.0, -100.0, -100.0]
            >>> peaks = detector.detect(frequencies, dbm)
            >>> len(peaks)
            1
            >>> peaks[0].frequency_hz
            100050000
            >>> peaks[0].snr_db > 10.0  # Above threshold
            True
        """
        # Validate inputs
        if len(frequencies_hz) != len(dbm_values):
            raise ValueError(
                f"frequencies_hz and dbm_values must have same length, "
                f"got {len(frequencies_hz)} and {len(dbm_values)}"
            )

        # Handle empty input
        if not frequencies_hz:
            return []

        # Handle single bin
        if len(frequencies_hz) == 1:
            # With only one bin, noise floor equals the signal
            # SNR would be 0, so no peak detected
            return []

        # 1. Calculate noise floor for each bin
        noise_floor = self._noise_floor.calculate(dbm_values)

        # 2. Find bins where signal exceeds noise floor + threshold
        above_threshold = [
            (dbm_values[i] - noise_floor[i]) >= self._threshold_db for i in range(len(dbm_values))
        ]

        # 3. Group adjacent bins into single peaks
        peaks: list[DetectedPeak] = []
        in_peak = False
        peak_start_idx = 0

        for i in range(len(above_threshold)):
            if above_threshold[i] and not in_peak:
                # Start of new peak region
                in_peak = True
                peak_start_idx = i
            elif not above_threshold[i] and in_peak:
                # End of peak region
                in_peak = False
                self._process_peak_region(
                    peaks, frequencies_hz, dbm_values, noise_floor, peak_start_idx, i - 1
                )

        # Handle peak that extends to end of spectrum
        if in_peak:
            self._process_peak_region(
                peaks,
                frequencies_hz,
                dbm_values,
                noise_floor,
                peak_start_idx,
                len(above_threshold) - 1,
            )

        return peaks

    def _process_peak_region(
        self,
        peaks: list[DetectedPeak],
        frequencies_hz: Sequence[int],
        dbm_values: Sequence[float],
        noise_floor: list[float],
        start_idx: int,
        end_idx: int,
    ) -> None:
        """
        Process a detected peak region and add to peaks list.

        Finds the bin with highest RSSI in the region and creates a DetectedPeak.

        Args:
            peaks: List to append detected peak to
            frequencies_hz: Frequency values for entire spectrum
            dbm_values: RSSI values for entire spectrum
            noise_floor: Noise floor values for entire spectrum
            start_idx: Start index of peak region (inclusive)
            end_idx: End index of peak region (inclusive)
        """
        # Find the bin with highest RSSI in this region
        region_dbm = dbm_values[start_idx : end_idx + 1]
        peak_dbm = max(region_dbm)
        peak_idx_in_region = region_dbm.index(peak_dbm)
        peak_idx = start_idx + peak_idx_in_region

        # Get values at peak
        frequency_hz = frequencies_hz[peak_idx]
        rssi_dbm = dbm_values[peak_idx]
        noise_dbm = noise_floor[peak_idx]
        snr_db = rssi_dbm - noise_dbm

        # Create and append peak
        peak = DetectedPeak(
            frequency_hz=frequency_hz,
            rssi_dbm=rssi_dbm,
            noise_floor_dbm=noise_dbm,
            snr_db=snr_db,
        )
        peaks.append(peak)
