"""Bandwidth control via BK4819 register 0x43."""

from enum import IntEnum


class Bandwidth(IntEnum):
    """
    BK4819 bandwidth settings (register 0x43).

    Values from QuanshengDock XBANDWIDTH enum.
    """

    WIDE = 18856  # Wide bandwidth (~25 kHz)
    NARROW = 18440  # Narrow bandwidth (~12.5 kHz)
    THIN = 13912  # Thin bandwidth (~6.25 kHz)
    ULTRA_WIDE = 32620  # Ultra wide
    ULTRA_LOW = 88  # Ultra low (very narrow)


def get_bandwidth_register_value(bw: Bandwidth) -> int:
    """Get register 0x43 value for bandwidth."""
    return int(bw)


def bandwidth_to_khz(bw: Bandwidth) -> float:
    """Approximate bandwidth in kHz."""
    approx = {
        Bandwidth.WIDE: 25.0,
        Bandwidth.NARROW: 12.5,
        Bandwidth.THIN: 6.25,
        Bandwidth.ULTRA_WIDE: 50.0,
        Bandwidth.ULTRA_LOW: 2.5,
    }
    return approx.get(bw, 25.0)
