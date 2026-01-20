"""Squelch control for UV-K5 radio."""

from dataclasses import dataclass
from enum import IntEnum

from quanshnoop.radio.constants import (
    RSSI_DBM_OFFSET,
    RSSI_MAX,
    RSSI_MIN,
    RSSI_SCALE_FACTOR,
)


class SquelchLevel(IntEnum):
    """Squelch levels (0-9)."""

    LEVEL_0 = 0  # Open (no squelch)
    LEVEL_1 = 1
    LEVEL_2 = 2
    LEVEL_3 = 3
    LEVEL_4 = 4
    LEVEL_5 = 5  # Default
    LEVEL_6 = 6
    LEVEL_7 = 7
    LEVEL_8 = 8
    LEVEL_9 = 9  # Highest (most sensitive to noise)


# Squelch threshold table (approximate RSSI values)
# These are the RSSI thresholds at which squelch opens for each level
# Lower values = more sensitive = opens at weaker signals
SQUELCH_THRESHOLDS = {
    SquelchLevel.LEVEL_0: 0,  # Always open
    SquelchLevel.LEVEL_1: 20,
    SquelchLevel.LEVEL_2: 40,
    SquelchLevel.LEVEL_3: 60,
    SquelchLevel.LEVEL_4: 80,
    SquelchLevel.LEVEL_5: 100,
    SquelchLevel.LEVEL_6: 120,
    SquelchLevel.LEVEL_7: 140,
    SquelchLevel.LEVEL_8: 160,
    SquelchLevel.LEVEL_9: 180,
}


@dataclass
class SquelchSettings:
    """Squelch configuration."""

    level: SquelchLevel
    threshold_rssi: int

    @classmethod
    def from_level(cls, level: int) -> "SquelchSettings":
        if not 0 <= level <= 9:
            raise ValueError(f"Squelch level must be 0-9, got {level}")
        sq_level = SquelchLevel(level)
        return cls(
            level=sq_level,
            threshold_rssi=SQUELCH_THRESHOLDS[sq_level],
        )

    def is_open(self, rssi: int) -> bool:
        """Check if squelch would be open for given RSSI."""
        return rssi >= self.threshold_rssi


def rssi_to_dbm(rssi: int) -> float:
    """Convert RSSI value (0-255) to approximate dBm."""
    return (rssi / RSSI_SCALE_FACTOR) - RSSI_DBM_OFFSET


def dbm_to_rssi(dbm: float) -> int:
    """Convert dBm to RSSI value (0-255)."""
    rssi = int((dbm + RSSI_DBM_OFFSET) * RSSI_SCALE_FACTOR)
    return max(RSSI_MIN, min(RSSI_MAX, rssi))
