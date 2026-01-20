"""Audio compander control for BK4819 chip."""

from dataclasses import dataclass
from enum import IntEnum


class CompanderMode(IntEnum):
    """Compander operating modes."""

    OFF = 0  # No compression/expansion
    RX_ONLY = 1  # Expand on receive only
    TX_ONLY = 2  # Compress on transmit only
    BOTH = 3  # Compress TX, expand RX


# Registers involved (from QuanshengDock)
# 0x28 - Compander control 1
# 0x29 - Compander control 2
# 0x31 - DSP control (includes compander enable)


@dataclass
class CompanderSettings:
    """Compander configuration."""

    mode: CompanderMode
    reg28_value: int = 0
    reg29_value: int = 0
    reg31_value: int = 0

    @classmethod
    def off(cls) -> "CompanderSettings":
        """Create settings with compander disabled."""
        return cls(mode=CompanderMode.OFF)

    @classmethod
    def rx_only(cls) -> "CompanderSettings":
        """Create settings for RX expansion only."""
        return cls(
            mode=CompanderMode.RX_ONLY,
            reg31_value=0x0001,  # Placeholder - need actual values
        )

    @classmethod
    def tx_only(cls) -> "CompanderSettings":
        """Create settings for TX compression only."""
        return cls(
            mode=CompanderMode.TX_ONLY,
            reg31_value=0x0002,  # Placeholder
        )

    @classmethod
    def both(cls) -> "CompanderSettings":
        """Create settings for both TX and RX."""
        return cls(
            mode=CompanderMode.BOTH,
            reg31_value=0x0003,  # Placeholder
        )

    @classmethod
    def from_mode(cls, mode: CompanderMode) -> "CompanderSettings":
        """Create settings from mode enum."""
        factory = {
            CompanderMode.OFF: cls.off,
            CompanderMode.RX_ONLY: cls.rx_only,
            CompanderMode.TX_ONLY: cls.tx_only,
            CompanderMode.BOTH: cls.both,
        }
        return factory[mode]()
