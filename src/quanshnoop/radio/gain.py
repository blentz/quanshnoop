"""RF gain and AGC control for BK4819 chip.

This module provides manual gain control for the BK4819 radio transceiver,
implementing the AM fix gain table from QuanshengDock. The gain table contains
43 discrete gain levels from -93dB to 0dB.

Register 0x13 (AGC_3) packs four gain stages into a single 16-bit value:
    Bits 8-9:  LNA_SHORT (0-3) - LNA short circuit attenuation
    Bits 4-7:  LNA (0-7)       - LNA gain control
    Bits 2-3:  MIXER (0-3)     - Mixer gain control
    Bits 0-1:  PGA (0-7)       - PGA (programmable gain amplifier)

The gain table is extracted from QuanshengDock's FixAM.cs:
https://github.com/nicsure/QuanshengDock/blob/master/QuanshengDock/ExtendedVFO/FixAM.cs

Note:
    Index 0 is the firmware default setting (-7dB).
    Index 1 is minimum gain (-93dB).
    Index 42 is maximum gain (0dB).
"""

from dataclasses import dataclass
from enum import IntEnum
from typing import NamedTuple


class GainEntry(NamedTuple):
    """Single entry in the AGC gain table."""

    reg13: int  # Register 0x13 value
    gain_db: int  # Total gain in dB


# AGC gain table from QuanshengDock FixAM.cs
# 43 levels indexed 0-42 with corresponding register 0x13 value and gain in dB.
#
# Format: GainEntry(reg13_value, gain_db)
#
# The comments show the bit field breakdown:
#   .. LNA_SHORT LNA MIXER PGA .. component gains .. total
#
AGC_GAIN_TABLE: tuple[GainEntry, ...] = (
    GainEntry(0x03BE, -7),  # 0:  3 5 3 6 →  0dB  -4dB  0dB  -3dB = -7dB (default)
    GainEntry(0x0000, -93),  # 1:  0 0 0 0 → -28dB -24dB -8dB -33dB = -93dB
    GainEntry(0x0008, -91),  # 2:  0 0 1 0 → -28dB -24dB -6dB -33dB = -91dB
    GainEntry(0x0010, -88),  # 3:  0 0 2 0 → -28dB -24dB -3dB -33dB = -88dB
    GainEntry(0x0001, -87),  # 4:  0 0 0 1 → -28dB -24dB -8dB -27dB = -87dB
    GainEntry(0x0009, -85),  # 5:  0 0 1 1 → -28dB -24dB -6dB -27dB = -85dB
    GainEntry(0x0011, -82),  # 6:  0 0 2 1 → -28dB -24dB -3dB -27dB = -82dB
    GainEntry(0x0002, -81),  # 7:  0 0 0 2 → -28dB -24dB -8dB -21dB = -81dB
    GainEntry(0x000A, -79),  # 8:  0 0 1 2 → -28dB -24dB -6dB -21dB = -79dB
    GainEntry(0x0012, -76),  # 9:  0 0 2 2 → -28dB -24dB -3dB -21dB = -76dB
    GainEntry(0x0003, -75),  # 10: 0 0 0 3 → -28dB -24dB -8dB -15dB = -75dB
    GainEntry(0x000B, -73),  # 11: 0 0 1 3 → -28dB -24dB -6dB -15dB = -73dB
    GainEntry(0x0013, -70),  # 12: 0 0 2 3 → -28dB -24dB -3dB -15dB = -70dB
    GainEntry(0x0004, -69),  # 13: 0 0 0 4 → -28dB -24dB -8dB  -9dB = -69dB
    GainEntry(0x000C, -67),  # 14: 0 0 1 4 → -28dB -24dB -6dB  -9dB = -67dB
    GainEntry(0x000D, -64),  # 15: 0 0 1 5 → -28dB -24dB -6dB  -6dB = -64dB
    GainEntry(0x001C, -61),  # 16: 0 0 3 4 → -28dB -24dB  0dB  -9dB = -61dB
    GainEntry(0x001D, -58),  # 17: 0 0 3 5 → -28dB -24dB  0dB  -6dB = -58dB
    GainEntry(0x001E, -55),  # 18: 0 0 3 6 → -28dB -24dB  0dB  -3dB = -55dB
    GainEntry(0x001F, -52),  # 19: 0 0 3 7 → -28dB -24dB  0dB   0dB = -52dB
    GainEntry(0x003E, -50),  # 20: 0 1 3 6 → -28dB -19dB  0dB  -3dB = -50dB
    GainEntry(0x003F, -47),  # 21: 0 1 3 7 → -28dB -19dB  0dB   0dB = -47dB
    GainEntry(0x005E, -45),  # 22: 0 2 3 6 → -28dB -14dB  0dB  -3dB = -45dB
    GainEntry(0x005F, -42),  # 23: 0 2 3 7 → -28dB -14dB  0dB   0dB = -42dB
    GainEntry(0x007E, -40),  # 24: 0 3 3 6 → -28dB  -9dB  0dB  -3dB = -40dB
    GainEntry(0x007F, -37),  # 25: 0 3 3 7 → -28dB  -9dB  0dB   0dB = -37dB
    GainEntry(0x009F, -34),  # 26: 0 4 3 7 → -28dB  -6dB  0dB   0dB = -34dB
    GainEntry(0x00BF, -32),  # 27: 0 5 3 7 → -28dB  -4dB  0dB   0dB = -32dB
    GainEntry(0x00DF, -30),  # 28: 0 6 3 7 → -28dB  -2dB  0dB   0dB = -30dB
    GainEntry(0x00FF, -28),  # 29: 0 7 3 7 → -28dB   0dB  0dB   0dB = -28dB
    GainEntry(0x01DF, -26),  # 30: 1 6 3 7 → -24dB  -2dB  0dB   0dB = -26dB
    GainEntry(0x01FF, -24),  # 31: 1 7 3 7 → -24dB   0dB  0dB   0dB = -24dB
    GainEntry(0x02BF, -23),  # 32: 2 5 3 7 → -19dB  -4dB  0dB   0dB = -23dB
    GainEntry(0x02DF, -21),  # 33: 2 6 3 7 → -19dB  -2dB  0dB   0dB = -21dB
    GainEntry(0x02FF, -19),  # 34: 2 7 3 7 → -19dB   0dB  0dB   0dB = -19dB
    GainEntry(0x035E, -17),  # 35: 3 2 3 6 →   0dB -14dB  0dB  -3dB = -17dB
    GainEntry(0x035F, -14),  # 36: 3 2 3 7 →   0dB -14dB  0dB   0dB = -14dB
    GainEntry(0x037E, -12),  # 37: 3 3 3 6 →   0dB  -9dB  0dB  -3dB = -12dB
    GainEntry(0x037F, -9),  # 38: 3 3 3 7 →   0dB  -9dB  0dB   0dB =  -9dB
    GainEntry(0x038F, -6),  # 39: 3 4 1 7 →   0dB  -6dB -6dB   0dB =  -6dB (Note: C# has 0x038F)
    GainEntry(0x03BF, -4),  # 40: 3 5 3 7 →   0dB  -4dB  0dB   0dB =  -4dB
    GainEntry(0x03DF, -2),  # 41: 3 6 3 7 →   0dB  -2dB  0dB   0dB =  -2dB
    GainEntry(0x03FF, 0),  # 42: 3 7 3 7 →   0dB   0dB  0dB   0dB =   0dB
)

# Minimum and maximum gain levels
MIN_GAIN_LEVEL = 1  # Index 1 = -93dB (index 0 is firmware default)
MAX_GAIN_LEVEL = 42  # Index 42 = 0dB
DEFAULT_GAIN_LEVEL = 0  # Firmware default (-7dB)


class AGCMode(IntEnum):
    """AGC operating modes."""

    AUTO = 0  # Automatic gain control (firmware managed)
    MANUAL = 1  # Manual gain setting via gain table
    FIXED = 2  # Fixed gain for AM fix


class GainStages(NamedTuple):
    """Decoded gain stage values from register 0x13.

    The register 0x13 bit layout is:
        Bits 8-9:  LNA_SHORT (2 bits, 0-3)
        Bits 5-7:  LNA (3 bits, 0-7)
        Bits 3-4:  MIXER (2 bits, 0-3)
        Bits 0-2:  PGA (3 bits, 0-7)
    """

    lna_short: int  # Bits 8-9: LNA short circuit (0-3)
    lna: int  # Bits 5-7: LNA gain (0-7)
    mixer: int  # Bits 3-4: Mixer gain (0-3)
    pga: int  # Bits 0-2: PGA gain (0-7)


def decode_reg13(value: int) -> GainStages:
    """Decode register 0x13 into individual gain stages.

    Bit layout:
        Bits 8-9:  LNA_SHORT (2 bits, 0-3)
        Bits 5-7:  LNA (3 bits, 0-7)
        Bits 3-4:  MIXER (2 bits, 0-3)
        Bits 0-2:  PGA (3 bits, 0-7)

    Args:
        value: 16-bit register 0x13 value

    Returns:
        GainStages tuple with individual stage values
    """
    return GainStages(
        lna_short=(value >> 8) & 0x03,
        lna=(value >> 5) & 0x07,
        mixer=(value >> 3) & 0x03,
        pga=value & 0x07,
    )


def encode_reg13(stages: GainStages) -> int:
    """Encode gain stages into register 0x13 value.

    Bit layout:
        Bits 8-9:  LNA_SHORT (2 bits, 0-3)
        Bits 5-7:  LNA (3 bits, 0-7)
        Bits 3-4:  MIXER (2 bits, 0-3)
        Bits 0-2:  PGA (3 bits, 0-7)

    Args:
        stages: GainStages tuple with individual stage values

    Returns:
        16-bit register 0x13 value
    """
    return (
        ((stages.lna_short & 0x03) << 8)
        | ((stages.lna & 0x07) << 5)
        | ((stages.mixer & 0x03) << 3)
        | (stages.pga & 0x07)
    )


@dataclass
class GainSettings:
    """RF gain configuration.

    This class represents gain settings for the BK4819 radio transceiver.
    In MANUAL mode, the reg13 field contains the value to write to
    register 0x13 (AGC_3) to set the desired gain level.

    Attributes:
        mode: AGC operating mode (AUTO, MANUAL, or FIXED)
        level: Gain table index (0-42)
        reg13: Register 0x13 value for the gain level
    """

    mode: AGCMode
    level: int  # 0-42
    reg13: int = 0

    @classmethod
    def auto(cls) -> "GainSettings":
        """Create auto AGC settings (firmware-managed gain control)."""
        return cls(mode=AGCMode.AUTO, level=DEFAULT_GAIN_LEVEL)

    @classmethod
    def default(cls) -> "GainSettings":
        """Create settings with firmware default gain level (-7dB)."""
        entry = AGC_GAIN_TABLE[DEFAULT_GAIN_LEVEL]
        return cls(mode=AGCMode.MANUAL, level=DEFAULT_GAIN_LEVEL, reg13=entry.reg13)

    @classmethod
    def manual(cls, level: int) -> "GainSettings":
        """Create manual gain settings from the gain table.

        Args:
            level: Gain table index 0-42
                   0 = firmware default (-7dB)
                   1 = minimum gain (-93dB)
                   42 = maximum gain (0dB)

        Returns:
            GainSettings with the register value from the gain table

        Raises:
            ValueError: If level is not 0-42
        """
        if not 0 <= level <= 42:
            raise ValueError(f"Gain level must be 0-42, got {level}")

        entry = AGC_GAIN_TABLE[level]
        return cls(mode=AGCMode.MANUAL, level=level, reg13=entry.reg13)

    @classmethod
    def from_db(cls, target_db: float) -> "GainSettings":
        """Create settings for the closest gain level to target dB.

        Args:
            target_db: Target gain in dB (-93 to 0)

        Returns:
            GainSettings for the closest available gain level
        """
        level = gain_db_to_level(target_db)
        return cls.manual(level)

    @property
    def gain_db(self) -> int:
        """Get the gain in dB for the current level."""
        return AGC_GAIN_TABLE[self.level].gain_db

    @property
    def stages(self) -> GainStages:
        """Decode register value into individual gain stages."""
        return decode_reg13(self.reg13)


def level_to_gain_db(level: int) -> int:
    """Convert gain level (0-42) to gain in dB.

    Args:
        level: Gain table index 0-42

    Returns:
        Gain in dB (integer)

    Raises:
        ValueError: If level is not 0-42
    """
    if not 0 <= level <= 42:
        raise ValueError(f"Level must be 0-42, got {level}")
    return AGC_GAIN_TABLE[level].gain_db


def gain_db_to_level(target_db: float) -> int:
    """Find the gain level closest to the target dB.

    Args:
        target_db: Target gain in dB

    Returns:
        Closest gain level (0-42)
    """
    # Search for closest match (skip index 0 which is firmware default)
    best_level = 1
    best_diff = abs(AGC_GAIN_TABLE[1].gain_db - target_db)

    for level in range(2, len(AGC_GAIN_TABLE)):
        diff = abs(AGC_GAIN_TABLE[level].gain_db - target_db)
        if diff < best_diff:
            best_diff = diff
            best_level = level

    return best_level
