"""Direct frequency control via BK4819 registers.

This module provides frequency calculation and conversion functions for controlling
the BK4819 radio transceiver chip's frequency synthesizer. The BK4819 uses a
fractional-N PLL with registers 0x38 and 0x39 holding a 32-bit frequency word.

Frequency Conversion:
    The BK4819 PLL operates with a 1.25 Hz frequency step, derived from the formula:
        freq_word = (freq_hz * 8) / 10
        freq_hz = (freq_word * 10) / 8

    This 32-bit word is split across two 16-bit registers:
        - Register 0x38: Low 16 bits
        - Register 0x39: High 16 bits

Band Selection:
    The BK4819 supports 7 frequency bands from 18 MHz to 1300 MHz. Band selection
    may be required for optimal filtering and gain settings, though the chip primarily
    relies on GPIO-controlled LNA switching for VHF/UHF path selection.

Example:
    >>> settings = calculate_frequency_settings(146_520_000)  # 2m calling freq
    >>> settings.freq_hz
    146520000
    >>> hex(settings.freq_low)
    '0x9300'
    >>> hex(settings.freq_high)
    '0x6fc'
    >>> settings.band
    <Band.BAND_137MHZ: 3>
"""

from dataclasses import dataclass
from enum import IntEnum


class Band(IntEnum):
    """BK4819 frequency band identifiers.

    These bands correspond to the frequency ranges supported by the BK4819 chip.
    The enum values may be used for register 0x33 band selection in some firmware
    implementations, though the BK4819 primarily uses GPIO switching for VHF/UHF.

    Band ranges (based on UV-K5 firmware):
        BAND_50MHZ:  18-108 MHz   (VHF low, includes broadcast FM)
        BAND_108MHZ: 108-137 MHz  (Aircraft band)
        BAND_137MHZ: 137-174 MHz  (VHF high, includes 2m ham band)
        BAND_174MHZ: 174-350 MHz  (VHF/UHF transition, includes marine/business)
        BAND_350MHZ: 350-400 MHz  (UHF, includes 70cm ham band lower)
        BAND_400MHZ: 400-470 MHz  (UHF, includes 70cm ham band upper)
        BAND_470MHZ: 470-1300 MHz (UHF high, includes GMRS/LTE/etc)
    """

    BAND_50MHZ = 0x01  # 18-108 MHz
    BAND_108MHZ = 0x02  # 108-137 MHz
    BAND_137MHZ = 0x03  # 137-174 MHz
    BAND_174MHZ = 0x04  # 174-350 MHz
    BAND_350MHZ = 0x05  # 350-400 MHz
    BAND_400MHZ = 0x06  # 400-470 MHz
    BAND_470MHZ = 0x07  # 470-1300 MHz


# Band boundary definitions (in Hz)
# These match the frequencyBandTable from the UV-K5 firmware
_BAND_BOUNDARIES = [
    (18_000_000, 108_000_000, Band.BAND_50MHZ),
    (108_000_000, 137_000_000, Band.BAND_108MHZ),
    (137_000_000, 174_000_000, Band.BAND_137MHZ),
    (174_000_000, 350_000_000, Band.BAND_174MHZ),
    (350_000_000, 400_000_000, Band.BAND_350MHZ),
    (400_000_000, 470_000_000, Band.BAND_400MHZ),
    (470_000_000, 1_300_000_000, Band.BAND_470MHZ),
]

# Frequency limits for BK4819
FREQ_MIN_HZ = 18_000_000  # 18 MHz
FREQ_MAX_HZ = 1_300_000_000  # 1300 MHz


def freq_to_band(freq_hz: int) -> Band:
    """Determine the frequency band for a given frequency.

    Maps a frequency in Hz to the appropriate BK4819 band identifier based on
    the band boundaries defined in the UV-K5 firmware.

    Args:
        freq_hz: Frequency in Hz (18 MHz - 1300 MHz)

    Returns:
        Band enum value corresponding to the frequency

    Raises:
        ValueError: If frequency is outside valid range (18 MHz - 1300 MHz)

    Examples:
        >>> freq_to_band(146_520_000)  # 2m ham band
        <Band.BAND_137MHZ: 3>

        >>> freq_to_band(446_000_000)  # PMR446
        <Band.BAND_400MHZ: 6>

        >>> freq_to_band(100_000_000)  # FM broadcast
        <Band.BAND_50MHZ: 1>

        >>> freq_to_band(10_000_000)  # Too low
        Traceback (most recent call last):
        ...
        ValueError: Frequency must be 18 MHz - 1300 MHz, got 10000000 Hz
    """
    if not FREQ_MIN_HZ <= freq_hz <= FREQ_MAX_HZ:
        raise ValueError(f"Frequency must be {FREQ_MIN_HZ} Hz - {FREQ_MAX_HZ} Hz, got {freq_hz} Hz")

    # Find the band containing this frequency
    for lower, upper, band in _BAND_BOUNDARIES:
        if lower <= freq_hz < upper:
            return band

    # If we're exactly at the upper limit, return the last band
    return Band.BAND_470MHZ


def freq_to_register_value(freq_hz: int) -> int:
    """Convert frequency in Hz to BK4819 PLL register value.

    The BK4819 uses a fractional-N PLL with a frequency step of 1.25 Hz. The
    32-bit frequency word is calculated using the formula:

        freq_word = (freq_hz * 8) / 10

    This formula derives from the PLL's reference frequency and divider ratios.
    The frequency step of 1.25 Hz provides fine granularity for precise tuning.

    Args:
        freq_hz: Frequency in Hz

    Returns:
        32-bit frequency word for BK4819 registers 0x38/0x39

    Examples:
        >>> freq_to_register_value(146_520_000)  # 2m calling frequency
        117216000

        >>> hex(freq_to_register_value(146_520_000))
        '0x6fc9300'

        >>> freq_to_register_value(100_000_000)  # 100 MHz
        80000000

        >>> hex(freq_to_register_value(100_000_000))
        '0x4c4b400'
    """
    return (freq_hz * 8) // 10


def register_value_to_freq(reg_value: int) -> int:
    """Convert BK4819 register value back to frequency in Hz.

    This is the inverse of freq_to_register_value(), converting the 32-bit
    PLL frequency word back to Hz using:

        freq_hz = (freq_word * 10) / 8

    Args:
        reg_value: 32-bit frequency word from registers 0x38/0x39

    Returns:
        Frequency in Hz

    Examples:
        >>> register_value_to_freq(117216000)  # 146.52 MHz word
        146520000

        >>> register_value_to_freq(80000000)  # 100 MHz word
        100000000

        >>> # Round-trip conversion
        >>> freq = 146_520_000
        >>> register_value_to_freq(freq_to_register_value(freq)) == freq
        True
    """
    return (reg_value * 10) // 8


@dataclass
class FrequencySettings:
    """Complete frequency configuration for BK4819 registers.

    This dataclass encapsulates all register values needed to configure the
    BK4819 frequency synthesizer. It includes the original frequency, the
    split register values, and the band identifier.

    Attributes:
        freq_hz: Original frequency in Hz
        freq_low: Low 16 bits for register 0x38
        freq_high: High 16 bits for register 0x39
        band: Band identifier for register 0x33 (if used)

    Examples:
        >>> settings = FrequencySettings(
        ...     freq_hz=146_520_000,
        ...     freq_low=0x9300,
        ...     freq_high=0x06FC,
        ...     band=Band.BAND_137MHZ
        ... )
        >>> settings.freq_hz
        146520000
        >>> hex(settings.freq_low)
        '0x9300'
        >>> hex(settings.freq_high)
        '0x6fc'
    """

    freq_hz: int
    freq_low: int  # Register 0x38 value (low 16 bits)
    freq_high: int  # Register 0x39 value (high 16 bits)
    band: Band  # Band identifier (for register 0x33)

    @property
    def freq_word(self) -> int:
        """Reconstruct the 32-bit frequency word from low/high components.

        Returns:
            32-bit frequency word

        Examples:
            >>> settings = FrequencySettings(
            ...     freq_hz=146_520_000,
            ...     freq_low=0x9300,
            ...     freq_high=0x06FC,
            ...     band=Band.BAND_137MHZ
            ... )
            >>> hex(settings.freq_word)
            '0x6fc9300'
        """
        return (self.freq_high << 16) | self.freq_low


def calculate_frequency_settings(freq_hz: int) -> FrequencySettings:
    """Calculate all BK4819 register values for a given frequency.

    This is the primary function for converting a frequency into register
    configuration values. It performs frequency validation, calculates the
    PLL frequency word, splits it into register components, and determines
    the appropriate band.

    Args:
        freq_hz: Desired frequency in Hz (18 MHz - 1300 MHz)

    Returns:
        FrequencySettings with all register values populated

    Raises:
        ValueError: If frequency is outside valid range (18 MHz - 1300 MHz)

    Examples:
        >>> # 2-meter calling frequency
        >>> settings = calculate_frequency_settings(146_520_000)
        >>> settings.freq_hz
        146520000
        >>> hex(settings.freq_low)
        '0x9300'
        >>> hex(settings.freq_high)
        '0x6fc'
        >>> settings.band
        <Band.BAND_137MHZ: 3>

        >>> # FM broadcast band
        >>> settings = calculate_frequency_settings(100_000_000)
        >>> settings.band
        <Band.BAND_50MHZ: 1>

        >>> # UHF 70cm ham band
        >>> settings = calculate_frequency_settings(446_000_000)
        >>> settings.band
        <Band.BAND_400MHZ: 6>

        >>> # Out of range
        >>> calculate_frequency_settings(1_500_000_000)
        Traceback (most recent call last):
        ...
        ValueError: Frequency must be 18 MHz - 1300 MHz, got 1500000000 Hz
    """
    if not FREQ_MIN_HZ <= freq_hz <= FREQ_MAX_HZ:
        raise ValueError(f"Frequency must be {FREQ_MIN_HZ} Hz - {FREQ_MAX_HZ} Hz, got {freq_hz} Hz")

    # Calculate 32-bit PLL frequency word
    freq_word = freq_to_register_value(freq_hz)

    # Split into 16-bit register values
    freq_low = freq_word & 0xFFFF
    freq_high = (freq_word >> 16) & 0xFFFF

    # Determine band
    band = freq_to_band(freq_hz)

    return FrequencySettings(
        freq_hz=freq_hz,
        freq_low=freq_low,
        freq_high=freq_high,
        band=band,
    )
