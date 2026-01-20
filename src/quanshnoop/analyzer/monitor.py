"""
Automatic signal monitoring and detection.

This module implements automatic signal monitoring that detects signals above
a threshold and automatically tunes the radio to monitor them. The monitor
uses a state machine to transition between scanning and monitoring states.

The monitor mode workflow:
1. SCANNING: Continuously scan the spectrum for signals above threshold
2. Signal detected N times -> Tune to strongest signal frequency
3. MONITORING: Monitor the tuned frequency
4. Signal lost or timeout -> Return to SCANNING

Example:
    >>> from quanshnoop.analyzer.monitor import MonitorMode, MonitorConfig
    >>> config = MonitorConfig(threshold_dbm=-100.0)
    >>> monitor = MonitorMode(config)
    >>> monitor.start()
    >>> # Feed spectrum data to monitor
    >>> state, freq = monitor.analyze_spectrum([146_000_000], [-95.0])
    >>> state.value
    'scanning'
"""

from dataclasses import dataclass, field
from enum import Enum
import time


class MonitorState(Enum):
    """Monitor mode operational states."""

    SCANNING = "scanning"
    MONITORING = "monitoring"
    IDLE = "idle"


@dataclass
class MonitorConfig:
    """
    Configuration for monitor mode.

    Attributes:
        threshold_dbm: Signal threshold in dBm to trigger monitoring
        rx_timeout_seconds: Resume scan if signal lost for this long
        total_timeout_seconds: Maximum time to monitor one frequency
        blacklist_hz: Set of frequencies to skip during monitoring
        min_signal_count: Number of consecutive detections before tuning
        frequency_tolerance_hz: Tolerance for frequency drift when checking
            if a signal is still present (default: 50000 = 50 kHz)

    Example:
        >>> config = MonitorConfig(threshold_dbm=-95.0, rx_timeout_seconds=5.0)
        >>> config.threshold_dbm
        -95.0
        >>> config.rx_timeout_seconds
        5.0
    """

    threshold_dbm: float = -100.0  # Signal threshold to trigger monitoring
    rx_timeout_seconds: float = 10.0  # Resume scan if signal lost for this long
    total_timeout_seconds: float = 120.0  # Max time on one frequency
    blacklist_hz: set[int] = field(default_factory=set)  # Frequencies to skip
    min_signal_count: int = 3  # Require signal above threshold N times before tuning
    frequency_tolerance_hz: int = 50_000  # Tolerance for frequency drift (50 kHz default)


class MonitorMode:
    """
    Automatic signal detection and monitoring.

    Implements a state machine that automatically detects signals in the
    spectrum and tunes the radio to monitor them. The monitor uses configurable
    thresholds and timeouts to control behavior.

    State Transitions:
        IDLE -> SCANNING: Call start()
        SCANNING -> MONITORING: Signal detected min_signal_count times
        MONITORING -> SCANNING: Signal lost or timeout
        MONITORING -> IDLE: Call stop()
        SCANNING -> IDLE: Call stop()

    Attributes:
        config: Monitor configuration
        state: Current operational state

    Example:
        >>> monitor = MonitorMode()
        >>> monitor.start()
        >>> monitor.state
        <MonitorState.SCANNING: 'scanning'>
        >>> state, freq = monitor.analyze_spectrum([146_000_000], [-95.0])
    """

    def __init__(self, config: MonitorConfig | None = None):
        """
        Initialize monitor mode.

        Args:
            config: Monitor configuration (uses defaults if None)

        Example:
            >>> config = MonitorConfig(threshold_dbm=-90.0)
            >>> monitor = MonitorMode(config)
            >>> monitor.config.threshold_dbm
            -90.0
        """
        self.config = config if config is not None else MonitorConfig()
        self.state = MonitorState.IDLE
        self._monitoring_freq_hz: int | None = None
        self._signal_start_time: float | None = None
        self._last_signal_time: float | None = None
        self._signal_count = 0

    def analyze_spectrum(
        self, frequencies_hz: list[int], dbm_values: list[float]
    ) -> tuple[MonitorState, int | None]:
        """
        Analyze spectrum data and determine if we should tune to a signal.

        Processes spectrum data based on the current state. In SCANNING mode,
        looks for signals above threshold. In MONITORING mode, checks if the
        monitored signal is still present and handles timeouts.

        Args:
            frequencies_hz: List of frequencies in Hz
            dbm_values: List of signal strengths in dBm

        Returns:
            Tuple of (new_state, frequency_to_tune_hz). The frequency is None
            if no action is needed, or an integer frequency if the radio should
            be tuned to that frequency.

        Example:
            >>> monitor = MonitorMode(MonitorConfig(min_signal_count=1))
            >>> monitor.start()
            >>> # Weak signal - no action
            >>> state, freq = monitor.analyze_spectrum([146_000_000], [-120.0])
            >>> freq is None
            True
            >>> # Strong signal - should tune
            >>> state, freq = monitor.analyze_spectrum([146_000_000], [-95.0])
            >>> freq
            146000000
        """
        # Find peaks above threshold
        peaks = []
        for freq_hz, dbm in zip(frequencies_hz, dbm_values):
            if dbm > self.config.threshold_dbm:
                if freq_hz not in self.config.blacklist_hz:
                    peaks.append((freq_hz, dbm))

        if self.state == MonitorState.SCANNING:
            if peaks:
                # Find strongest peak
                strongest = max(peaks, key=lambda x: x[1])
                self._signal_count += 1

                if self._signal_count >= self.config.min_signal_count:
                    # Tune to this frequency
                    self._monitoring_freq_hz = strongest[0]
                    self._signal_start_time = time.monotonic()
                    self._last_signal_time = time.monotonic()
                    self._signal_count = 0
                    self.state = MonitorState.MONITORING
                    return (self.state, strongest[0])
            else:
                self._signal_count = 0
            return (self.state, None)

        elif self.state == MonitorState.MONITORING:
            now = time.monotonic()

            # Check if signal still present (look for our frequency in peaks)
            # Use configurable tolerance for frequency drift
            monitoring_freq = self._monitoring_freq_hz
            tolerance = self.config.frequency_tolerance_hz
            signal_present = monitoring_freq is not None and any(
                abs(freq - monitoring_freq) < tolerance for freq, _ in peaks
            )

            if signal_present:
                self._last_signal_time = now

            # Check timeouts (with None guards for type safety)
            if (
                self._signal_start_time is not None
                and now - self._signal_start_time > self.config.total_timeout_seconds
            ):
                return self._resume_scanning()

            if (
                self._last_signal_time is not None
                and now - self._last_signal_time > self.config.rx_timeout_seconds
            ):
                return self._resume_scanning()

            return (self.state, None)

        return (self.state, None)

    def _resume_scanning(self) -> tuple[MonitorState, None]:
        """
        Return to scanning state.

        Resets all monitoring state and transitions back to SCANNING mode.

        Returns:
            Tuple of (SCANNING state, None)

        Example:
            >>> monitor = MonitorMode()
            >>> monitor.state = MonitorState.MONITORING
            >>> state, freq = monitor._resume_scanning()
            >>> state
            <MonitorState.SCANNING: 'scanning'>
            >>> freq is None
            True
        """
        self.state = MonitorState.SCANNING
        self._monitoring_freq_hz = None
        self._signal_start_time = None
        self._last_signal_time = None
        return (self.state, None)

    def start(self) -> None:
        """
        Start monitoring.

        Transitions from IDLE to SCANNING state and resets signal counters.

        Example:
            >>> monitor = MonitorMode()
            >>> monitor.state
            <MonitorState.IDLE: 'idle'>
            >>> monitor.start()
            >>> monitor.state
            <MonitorState.SCANNING: 'scanning'>
        """
        self.state = MonitorState.SCANNING
        self._signal_count = 0

    def stop(self) -> None:
        """
        Stop monitoring.

        Transitions to IDLE state and resets all internal state.

        Example:
            >>> monitor = MonitorMode()
            >>> monitor.start()
            >>> monitor.stop()
            >>> monitor.state
            <MonitorState.IDLE: 'idle'>
        """
        self.state = MonitorState.IDLE
        self._monitoring_freq_hz = None
        self._signal_start_time = None
        self._last_signal_time = None
        self._signal_count = 0

    def add_to_blacklist(self, freq_hz: int) -> None:
        """
        Add frequency to blacklist.

        Blacklisted frequencies will be ignored during signal detection.

        Args:
            freq_hz: Frequency to blacklist in Hz

        Example:
            >>> monitor = MonitorMode()
            >>> monitor.add_to_blacklist(146_520_000)
            >>> 146_520_000 in monitor.config.blacklist_hz
            True
        """
        self.config.blacklist_hz.add(freq_hz)

    def remove_from_blacklist(self, freq_hz: int) -> None:
        """
        Remove frequency from blacklist.

        Args:
            freq_hz: Frequency to remove from blacklist in Hz

        Example:
            >>> monitor = MonitorMode()
            >>> monitor.add_to_blacklist(146_520_000)
            >>> monitor.remove_from_blacklist(146_520_000)
            >>> 146_520_000 in monitor.config.blacklist_hz
            False
        """
        self.config.blacklist_hz.discard(freq_hz)

    @property
    def monitoring_frequency_hz(self) -> int | None:
        """
        Get the currently monitored frequency.

        Returns:
            The frequency being monitored in Hz, or None if not monitoring

        Example:
            >>> monitor = MonitorMode()
            >>> monitor.monitoring_frequency_hz is None
            True
        """
        return self._monitoring_freq_hz
