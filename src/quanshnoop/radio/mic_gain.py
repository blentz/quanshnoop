"""Microphone gain control for BK4819 chip."""

from dataclasses import dataclass

# Mic gain register 0x7D
# Low 5 bits (0-31) control mic gain level
# Base value mask (from QuanshengDock: 0xE940)
MIC_GAIN_BASE = 0xE940
MIC_GAIN_MASK = 0x001F  # Low 5 bits


@dataclass
class MicGainSettings:
    """Microphone gain configuration."""

    level: int  # 0-31
    register_value: int  # Complete register 0x7D value

    @classmethod
    def from_level(cls, level: int) -> "MicGainSettings":
        """Create settings from gain level (0-31)."""
        if not 0 <= level <= 31:
            raise ValueError(f"Mic gain level must be 0-31, got {level}")

        register_value = MIC_GAIN_BASE | (level & MIC_GAIN_MASK)
        return cls(level=level, register_value=register_value)

    @classmethod
    def default(cls) -> "MicGainSettings":
        """Default mic gain (level 16 - middle)."""
        return cls.from_level(16)

    @classmethod
    def minimum(cls) -> "MicGainSettings":
        """Minimum mic gain (level 0)."""
        return cls.from_level(0)

    @classmethod
    def maximum(cls) -> "MicGainSettings":
        """Maximum mic gain (level 31)."""
        return cls.from_level(31)


def level_to_register(level: int) -> int:
    """Convert mic gain level to register 0x7D value."""
    if not 0 <= level <= 31:
        raise ValueError(f"Level must be 0-31, got {level}")
    return MIC_GAIN_BASE | (level & MIC_GAIN_MASK)


def register_to_level(register_value: int) -> int:
    """Extract mic gain level from register 0x7D value."""
    return register_value & MIC_GAIN_MASK
