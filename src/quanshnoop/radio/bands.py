"""Radio band definitions and detection utilities."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class BandDefinition:
    """Definition of a radio frequency band."""

    name: str
    start_hz: int
    end_hz: int
    default_span_hz: int  # Total span (center ± half of this)

    def contains(self, freq_hz: int) -> bool:
        """Check if frequency is within this band."""
        return self.start_hz <= freq_hz < self.end_hz

    @property
    def center_hz(self) -> int:
        """Center frequency of the band."""
        return (self.start_hz + self.end_hz) // 2


# Band definitions with default spans per requirements:
# - VHF Low (30-88 MHz): ±1 MHz span
# - FM Broadcast (88-108 MHz): ±2 MHz span
# - Airband (108-137 MHz): ±1 MHz span
# - VHF High (137-174 MHz): ±500 kHz span
# - UHF (400-520 MHz): ±500 kHz span

BANDS: Sequence[BandDefinition] = (
    BandDefinition("VHF Low", 30_000_000, 88_000_000, 2_000_000),
    BandDefinition("FM Broadcast", 88_000_000, 108_000_000, 4_000_000),
    BandDefinition("Airband", 108_000_000, 137_000_000, 2_000_000),
    BandDefinition("VHF High", 137_000_000, 174_000_000, 1_000_000),
    BandDefinition("UHF", 400_000_000, 520_000_000, 1_000_000),
)

# Default for frequencies outside defined bands
DEFAULT_SPAN_HZ = 1_000_000  # ±500 kHz


def detect_band(freq_hz: int) -> BandDefinition | None:
    """
    Detect which band a frequency belongs to.

    Args:
        freq_hz: Frequency in Hz

    Returns:
        BandDefinition if frequency is in a known band, None otherwise
    """
    for band in BANDS:
        if band.contains(freq_hz):
            return band
    return None


def get_span_for_frequency(freq_hz: int) -> int:
    """
    Get the appropriate span for a frequency based on its band.

    Args:
        freq_hz: Center frequency in Hz

    Returns:
        Total span in Hz (center ± half of this value)
    """
    band = detect_band(freq_hz)
    if band:
        return band.default_span_hz
    return DEFAULT_SPAN_HZ


def get_scan_range(center_hz: int) -> tuple[int, int]:
    """
    Get start and end frequencies for scanning around a center frequency.

    Args:
        center_hz: Center frequency in Hz

    Returns:
        Tuple of (start_hz, end_hz) for the scan range
    """
    span = get_span_for_frequency(center_hz)
    half_span = span // 2
    return (center_hz - half_span, center_hz + half_span)
