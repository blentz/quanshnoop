"""
Signal detection in spectrum data.

This module implements signal detection algorithms for identifying active
transmissions in spectrum scan data. The detector uses threshold-based
detection with hysteresis to identify signals above the noise floor.

The detection algorithm:
1. Converts RSSI values to dBm
2. Identifies peaks above threshold
3. Estimates bandwidth by counting consecutive bins above threshold
4. Applies hysteresis to prevent rapid on/off transitions

Example:
    >>> from quanshnoop.radio.commands import SpectrumData
    >>> from datetime import datetime
    >>> detector = SignalDetector(threshold_dbm=-100.0)
    >>> spectrum = SpectrumData(
    ...     start_hz=144_000_000,
    ...     end_hz=148_000_000,
    ...     step_hz=25_000,
    ...     rssi_values=[10, 15, 100, 120, 100, 15, 10],
    ...     timestamp=datetime.now()
    ... )
    >>> signals = detector.detect(spectrum)
    >>> len(signals)
    1
"""

from dataclasses import dataclass

from quanshnoop.radio.commands import SpectrumData


@dataclass
class DetectedSignal:
    """
    Detected signal in spectrum data.

    Represents a single signal detected during spectrum analysis, including
    its frequency characteristics and signal strength.

    Attributes:
        frequency_hz: Center frequency of the signal in Hz
        peak_rssi: Raw RSSI value at peak (0-255)
        peak_dbm: Signal strength at peak in dBm
        bandwidth_hz: Estimated signal bandwidth in Hz
        start_freq_hz: Starting frequency of the signal
        end_freq_hz: Ending frequency of the signal

    Example:
        >>> signal = DetectedSignal(
        ...     frequency_hz=146_520_000,
        ...     peak_rssi=120,
        ...     peak_dbm=-100.0,
        ...     bandwidth_hz=25_000,
        ...     start_freq_hz=146_507_500,
        ...     end_freq_hz=146_532_500
        ... )
        >>> signal.frequency_hz
        146520000
    """

    frequency_hz: int
    peak_rssi: int
    peak_dbm: float
    bandwidth_hz: int
    start_freq_hz: int
    end_freq_hz: int


class SignalDetector:
    """
    Detects active signals in spectrum data.

    Uses threshold-based detection with hysteresis to identify signals above
    the noise floor. The detector finds peaks in the spectrum, estimates their
    bandwidth, and returns a list of detected signals.

    The hysteresis mechanism prevents rapid on/off transitions by using
    different thresholds for signal detection (higher) and signal end (lower).
    This is particularly useful for signals near the threshold or with fading.

    Attributes:
        threshold_dbm: Minimum signal strength in dBm to consider a signal
        min_signal_width: Minimum number of consecutive bins for valid signal
        hysteresis_dbm: Hysteresis amount in dB (threshold for signal end)

    Example:
        >>> detector = SignalDetector(threshold_dbm=-100.0, min_signal_width=1)
        >>> # detector.detect(spectrum_data) -> list[DetectedSignal]
    """

    def __init__(
        self,
        threshold_dbm: float = -100.0,
        min_signal_width: int = 1,
        hysteresis_dbm: float = 3.0,
    ):
        """
        Initialize signal detector.

        Args:
            threshold_dbm: Minimum signal strength in dBm (default: -100.0)
            min_signal_width: Minimum bins for valid signal (default: 1)
            hysteresis_dbm: Hysteresis amount in dB (default: 3.0)

        Raises:
            ValueError: If min_signal_width < 1
            ValueError: If hysteresis_dbm < 0

        Example:
            >>> detector = SignalDetector(threshold_dbm=-90.0, min_signal_width=2)
            >>> detector.threshold_dbm
            -90.0
            >>> detector.min_signal_width
            2
        """
        if min_signal_width < 1:
            raise ValueError(f"min_signal_width must be >= 1, got {min_signal_width}")
        if hysteresis_dbm < 0:
            raise ValueError(f"hysteresis_dbm must be >= 0, got {hysteresis_dbm}")

        self.threshold_dbm = threshold_dbm
        self.min_signal_width = min_signal_width
        self.hysteresis_dbm = hysteresis_dbm

    def configure(
        self,
        threshold_dbm: float | None = None,
        min_signal_width: int | None = None,
        hysteresis_dbm: float | None = None,
    ) -> None:
        """
        Update detector configuration.

        Allows runtime reconfiguration of detector parameters without creating
        a new instance. Only provided parameters are updated.

        Args:
            threshold_dbm: New threshold in dBm (optional)
            min_signal_width: New minimum signal width (optional)
            hysteresis_dbm: New hysteresis amount (optional)

        Raises:
            ValueError: If min_signal_width < 1
            ValueError: If hysteresis_dbm < 0

        Example:
            >>> detector = SignalDetector()
            >>> detector.configure(threshold_dbm=-95.0)
            >>> detector.threshold_dbm
            -95.0
            >>> detector.configure(min_signal_width=3, hysteresis_dbm=5.0)
            >>> detector.min_signal_width
            3
        """
        if threshold_dbm is not None:
            self.threshold_dbm = threshold_dbm

        if min_signal_width is not None:
            if min_signal_width < 1:
                raise ValueError(f"min_signal_width must be >= 1, got {min_signal_width}")
            self.min_signal_width = min_signal_width

        if hysteresis_dbm is not None:
            if hysteresis_dbm < 0:
                raise ValueError(f"hysteresis_dbm must be >= 0, got {hysteresis_dbm}")
            self.hysteresis_dbm = hysteresis_dbm

    def detect(self, spectrum: SpectrumData) -> list[DetectedSignal]:
        """
        Find signals above threshold in spectrum data.

        Analyzes spectrum data to identify signals using threshold-based
        detection with hysteresis. The algorithm:

        1. Convert RSSI to dBm
        2. Find regions above threshold
        3. Apply hysteresis to extend regions below threshold
        4. Filter by minimum signal width
        5. Find peak within each region
        6. Create DetectedSignal for each valid signal

        Args:
            spectrum: Spectrum scan data to analyze

        Returns:
            List of detected signals, sorted by frequency

        Example:
            >>> from datetime import datetime
            >>> detector = SignalDetector(threshold_dbm=-100.0)
            >>> spectrum = SpectrumData(
            ...     start_hz=144_000_000,
            ...     end_hz=144_100_000,
            ...     step_hz=25_000,
            ...     rssi_values=[10, 100, 120, 100, 10],
            ...     timestamp=datetime.now()
            ... )
            >>> signals = detector.detect(spectrum)
            >>> len(signals)
            1
            >>> signals[0].frequency_hz
            144050000
        """
        # Handle empty spectrum
        if not spectrum.rssi_values:
            return []

        # Convert to dBm and get frequencies
        dbm_values = spectrum.to_dbm()
        frequencies = spectrum.frequencies

        # Find signal regions using threshold with hysteresis
        signals: list[DetectedSignal] = []
        in_signal = False
        signal_start_idx = 0

        # Hysteresis threshold is lower than detection threshold
        hysteresis_threshold = self.threshold_dbm - self.hysteresis_dbm

        for i, dbm in enumerate(dbm_values):
            if not in_signal:
                # Look for signal start (above main threshold)
                if dbm >= self.threshold_dbm:
                    in_signal = True
                    signal_start_idx = i
            elif dbm < hysteresis_threshold:
                # Look for signal end (below hysteresis threshold)
                # Signal ended, process the region
                signal_end_idx = i - 1
                self._process_signal_region(
                    signals,
                    spectrum,
                    dbm_values,
                    frequencies,
                    signal_start_idx,
                    signal_end_idx,
                )
                in_signal = False

        # Handle signal that extends to end of spectrum
        if in_signal:
            signal_end_idx = len(dbm_values) - 1
            self._process_signal_region(
                signals,
                spectrum,
                dbm_values,
                frequencies,
                signal_start_idx,
                signal_end_idx,
            )

        return signals

    def _process_signal_region(
        self,
        signals: list[DetectedSignal],
        spectrum: SpectrumData,
        dbm_values: list[float],
        frequencies: list[int],
        start_idx: int,
        end_idx: int,
    ) -> None:
        """
        Process a detected signal region.

        Validates signal width, finds peak, and creates DetectedSignal.

        Args:
            signals: List to append detected signal to
            spectrum: Original spectrum data
            dbm_values: dBm values for entire spectrum
            frequencies: Frequency values for entire spectrum
            start_idx: Start index of signal region
            end_idx: End index of signal region (inclusive)
        """
        # Check minimum width
        signal_width = end_idx - start_idx + 1
        if signal_width < self.min_signal_width:
            return

        # Find peak within region
        region_dbm = dbm_values[start_idx : end_idx + 1]
        region_rssi = spectrum.rssi_values[start_idx : end_idx + 1]
        peak_dbm = max(region_dbm)
        peak_idx_in_region = region_dbm.index(peak_dbm)
        peak_idx = start_idx + peak_idx_in_region
        peak_rssi = region_rssi[peak_idx_in_region]

        # Calculate bandwidth and frequency range
        bandwidth_hz = signal_width * spectrum.step_hz
        start_freq_hz = frequencies[start_idx]
        end_freq_hz = frequencies[end_idx]
        center_freq_hz = frequencies[peak_idx]

        # Create detected signal
        signal = DetectedSignal(
            frequency_hz=center_freq_hz,
            peak_rssi=peak_rssi,
            peak_dbm=peak_dbm,
            bandwidth_hz=bandwidth_hz,
            start_freq_hz=start_freq_hz,
            end_freq_hz=end_freq_hz,
        )
        signals.append(signal)
