"""RF gain and AGC control for BK4819 chip.

NOTE: The AGC gain table is NOT implemented. The GainSettings.manual() method
uses a linear approximation that does NOT match the actual hardware behavior.
Real implementation requires extracting the 43-level gain table from QuanshengDock's
FixAM.cs source code.
"""

from dataclasses import dataclass
from enum import IntEnum

# AGC gain table (from QuanshengDock FixAM.cs)
# 43 levels from -93dB to 0dB
# Format: (reg10, reg11, reg12, reg13) values for each gain level
#
# WARNING: This table is NOT IMPLEMENTED. The actual register values must be
# extracted from QuanshengDock FixAM.cs. The current implementation uses
# a linear approximation that does NOT match the hardware.
#
# To implement properly:
# 1. Extract all 43 gain level register values from QuanshengDock FixAM.cs
# 2. Populate this table with the correct (reg10, reg11, reg12, reg13) tuples
# 3. Update GainSettings.manual() to use this table instead of linear approximation
AGC_GAIN_TABLE: list[tuple[int, int, int, int]] = [
    # NOT IMPLEMENTED - placeholder only
    # Each entry should contain 4 register values for BK4819 registers 0x10-0x13
]


class AGCMode(IntEnum):
    """AGC operating modes."""

    AUTO = 0  # Automatic gain control
    MANUAL = 1  # Manual gain setting
    FIXED = 2  # Fixed gain for AM fix


@dataclass
class GainSettings:
    """RF gain configuration."""

    mode: AGCMode
    level: int  # 0-42 for manual/fixed modes
    reg10: int = 0
    reg11: int = 0
    reg12: int = 0
    reg13: int = 0

    @classmethod
    def auto(cls) -> "GainSettings":
        """Create auto AGC settings."""
        return cls(mode=AGCMode.AUTO, level=0)

    @classmethod
    def manual(cls, level: int) -> "GainSettings":
        """
        Create manual gain settings.

        WARNING: This uses a LINEAR APPROXIMATION that does NOT match the
        actual hardware AGC behavior. The real implementation requires the
        43-level gain table from QuanshengDock FixAM.cs.

        Args:
            level: Gain level 0-42 (0 = minimum gain -93dB, 42 = maximum 0dB)

        Returns:
            GainSettings with approximate register values

        Raises:
            ValueError: If level is not 0-42
        """
        if not 0 <= level <= 42:
            raise ValueError(f"Gain level must be 0-42, got {level}")

        # WARNING: This is a simplified linear mapping that does NOT match
        # the actual hardware behavior. Real implementation needs the
        # AGC_GAIN_TABLE populated with values from QuanshengDock FixAM.cs.
        reg_value = int(level * 0xFFFF / 42)

        return cls(
            mode=AGCMode.MANUAL,
            level=level,
            reg10=reg_value,
            reg11=reg_value,
            reg12=reg_value,
            reg13=reg_value,
        )

    @property
    def gain_db(self) -> float:
        """Approximate gain in dB."""
        # Linear mapping: level 0 = -93dB, level 42 = 0dB
        return -93.0 + (self.level * 93.0 / 42.0)


def level_to_gain_db(level: int) -> float:
    """Convert gain level (0-42) to approximate dB."""
    if not 0 <= level <= 42:
        raise ValueError(f"Level must be 0-42, got {level}")
    return -93.0 + (level * 93.0 / 42.0)


def gain_db_to_level(db: float) -> int:
    """Convert dB to closest gain level (0-42)."""
    if db < -93.0:
        return 0
    if db > 0.0:
        return 42
    level = int((db + 93.0) * 42.0 / 93.0)
    return max(0, min(42, level))
