"""Frequency range scanning for UV-K5 radio."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import IntEnum


class ScanDirection(IntEnum):
    """Scan direction."""

    UP = 1
    DOWN = -1


class ScanState(IntEnum):
    """Scan state."""

    IDLE = 0
    SCANNING = 1
    PAUSED = 2
    STOPPED = 3


@dataclass
class ScanRange:
    """Defines a frequency range to scan."""

    start_hz: int
    end_hz: int
    step_hz: int = 25_000  # 25 kHz default

    def __post_init__(self) -> None:
        if self.start_hz >= self.end_hz:
            raise ValueError("start_hz must be less than end_hz")
        if self.step_hz <= 0:
            raise ValueError("step_hz must be positive")

    @property
    def num_steps(self) -> int:
        """Number of frequency steps in range."""
        return (self.end_hz - self.start_hz) // self.step_hz + 1

    @property
    def frequencies(self) -> list[int]:
        """Generate list of frequencies in range."""
        return [self.start_hz + i * self.step_hz for i in range(self.num_steps)]

    def contains(self, freq_hz: int) -> bool:
        """Check if frequency is within range."""
        return self.start_hz <= freq_hz <= self.end_hz


@dataclass
class ScanConfig:
    """Scanner configuration."""

    ranges: list[ScanRange] = field(default_factory=list)
    direction: ScanDirection = ScanDirection.UP
    dwell_time_ms: int = 100  # Time to listen at each frequency
    signal_threshold_dbm: float = -120.0  # Stop on signals above this
    resume_on_loss: bool = True  # Resume scanning when signal lost

    def add_range(self, start_hz: int, end_hz: int, step_hz: int = 25_000) -> None:
        """Add a frequency range to scan."""
        self.ranges.append(ScanRange(start_hz, end_hz, step_hz))

    @property
    def total_frequencies(self) -> int:
        """Total number of frequencies across all ranges."""
        return sum(r.num_steps for r in self.ranges)


class RangeScanner:
    """Scans frequency ranges looking for signals."""

    def __init__(self, config: ScanConfig):
        self.config = config
        self.state = ScanState.IDLE
        self._current_range_idx = 0
        self._current_step_idx = 0
        self._current_freq_hz: int | None = None

    def start(self) -> None:
        """Start scanning from beginning."""
        if not self.config.ranges:
            raise ValueError("No ranges configured")
        self.state = ScanState.SCANNING
        self._current_range_idx = 0
        self._current_step_idx = 0
        self._update_current_freq()

    def stop(self) -> None:
        """Stop scanning."""
        self.state = ScanState.STOPPED

    def pause(self) -> None:
        """Pause scanning at current frequency."""
        if self.state == ScanState.SCANNING:
            self.state = ScanState.PAUSED

    def resume(self) -> None:
        """Resume scanning from current position."""
        if self.state == ScanState.PAUSED:
            self.state = ScanState.SCANNING

    @property
    def current_frequency(self) -> int | None:
        """Current scan frequency in Hz."""
        return self._current_freq_hz

    def _update_current_freq(self) -> None:
        """Update current frequency from indices."""
        if self._current_range_idx < len(self.config.ranges):
            range_ = self.config.ranges[self._current_range_idx]
            freqs = range_.frequencies
            if self._current_step_idx < len(freqs):
                self._current_freq_hz = freqs[self._current_step_idx]
                return
        self._current_freq_hz = None

    def step(self) -> int | None:
        """
        Advance to next frequency.

        Returns:
            Next frequency in Hz, or None if scan complete
        """
        if self.state != ScanState.SCANNING:
            return None

        # Advance step
        if self.config.direction == ScanDirection.UP:
            self._current_step_idx += 1
        else:
            self._current_step_idx -= 1

        # Check range bounds
        current_range = self.config.ranges[self._current_range_idx]
        if self._current_step_idx >= current_range.num_steps or self._current_step_idx < 0:
            # Move to next range
            self._current_range_idx += 1
            if self._current_range_idx >= len(self.config.ranges):
                # Wrap around
                self._current_range_idx = 0

            # Reset step index
            if self.config.direction == ScanDirection.UP:
                self._current_step_idx = 0
            else:
                self._current_step_idx = self.config.ranges[self._current_range_idx].num_steps - 1

        self._update_current_freq()
        return self._current_freq_hz

    def iterate(self) -> Iterator[int]:
        """Iterate through all frequencies once."""
        self.start()
        seen = set()
        while self.state == ScanState.SCANNING:
            freq = self.current_frequency
            if freq is None or freq in seen:
                break
            seen.add(freq)
            yield freq
            self.step()
