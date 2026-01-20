"""CTCSS/DCS tone control for UV-K5 radio."""

from dataclasses import dataclass
from enum import IntEnum

# Standard CTCSS frequencies (in 0.1 Hz units for precision)
CTCSS_TONES = [
    670,
    693,
    719,
    744,
    770,
    797,
    825,
    854,
    885,
    915,  # 67.0 - 91.5 Hz
    948,
    974,
    1000,
    1035,
    1072,
    1109,
    1148,
    1188,
    1230,
    1273,  # 94.8 - 127.3 Hz
    1318,
    1365,
    1413,
    1462,
    1514,
    1567,
    1598,
    1622,
    1655,
    1679,  # 131.8 - 167.9 Hz
    1713,
    1738,
    1773,
    1799,
    1835,
    1862,
    1899,
    1928,
    1966,
    1995,  # 171.3 - 199.5 Hz
    2035,
    2065,
    2107,
    2181,
    2257,
    2291,
    2336,
    2418,
    2503,
    2541,  # 203.5 - 254.1 Hz
]

# Standard DCS codes (octal format)
DCS_CODES = [
    23,
    25,
    26,
    31,
    32,
    36,
    43,
    47,
    51,
    53,
    54,
    65,
    71,
    72,
    73,
    74,
    114,
    115,
    116,
    122,
    125,
    131,
    132,
    134,
    143,
    145,
    152,
    155,
    156,
    162,
    165,
    172,
    174,
    205,
    212,
    223,
    225,
    226,
    243,
    244,
    245,
    246,
    251,
    252,
    255,
    261,
    263,
    265,
    266,
    271,
    274,
    306,
    311,
    315,
    325,
    331,
    332,
    343,
    346,
    351,
    356,
    364,
    365,
    371,
    411,
    412,
    413,
    423,
    431,
    432,
    445,
    446,
    452,
    454,
    455,
    462,
    464,
    465,
    466,
    503,
    506,
    516,
    523,
    526,
    532,
    546,
    565,
    606,
    612,
    624,
    627,
    631,
    632,
    654,
    662,
    664,
    703,
    712,
    723,
    731,
    732,
    734,
    743,
    754,
]


class ToneType(IntEnum):
    """Tone type for RX/TX."""

    NONE = 0
    CTCSS = 1
    DCS_NORMAL = 2
    DCS_INVERTED = 3


@dataclass
class ToneConfig:
    """Complete tone configuration for a channel."""

    rx_type: ToneType = ToneType.NONE
    rx_code: int = 0  # Index into CTCSS_TONES or DCS_CODES
    tx_type: ToneType = ToneType.NONE
    tx_code: int = 0

    @property
    def rx_ctcss_hz(self) -> float | None:
        """Get RX CTCSS frequency in Hz, or None if not CTCSS."""
        if self.rx_type == ToneType.CTCSS and 0 <= self.rx_code < len(CTCSS_TONES):
            return CTCSS_TONES[self.rx_code] / 10.0
        return None

    @property
    def tx_ctcss_hz(self) -> float | None:
        """Get TX CTCSS frequency in Hz, or None if not CTCSS."""
        if self.tx_type == ToneType.CTCSS and 0 <= self.tx_code < len(CTCSS_TONES):
            return CTCSS_TONES[self.tx_code] / 10.0
        return None


def ctcss_index_to_hz(index: int) -> float:
    """
    Convert CTCSS index to frequency in Hz.

    Args:
        index: Index into CTCSS_TONES array (0-49)

    Returns:
        Frequency in Hz

    Raises:
        ValueError: If index is out of range
    """
    if not 0 <= index < len(CTCSS_TONES):
        raise ValueError(f"CTCSS index must be 0-{len(CTCSS_TONES) - 1}")
    return CTCSS_TONES[index] / 10.0


def ctcss_hz_to_index(freq_hz: float) -> int:
    """
    Find closest CTCSS index for frequency.

    Args:
        freq_hz: Frequency in Hz

    Returns:
        Index of closest standard CTCSS tone
    """
    target = int(freq_hz * 10)
    closest = min(range(len(CTCSS_TONES)), key=lambda i: abs(CTCSS_TONES[i] - target))
    return closest


def dcs_code_to_index(code: int) -> int:
    """
    Find DCS index for octal code.

    Args:
        code: DCS code (octal format, e.g., 23, 125, 754)

    Returns:
        Index into DCS_CODES array

    Raises:
        ValueError: If code is not a valid DCS code
    """
    if code in DCS_CODES:
        return DCS_CODES.index(code)
    raise ValueError(f"Invalid DCS code: {code}")
