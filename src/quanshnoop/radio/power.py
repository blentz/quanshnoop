"""TX power control via BK4819 register 0x36."""

from dataclasses import dataclass

# TX power register 0x36
# Value range: 0x0000 to 0xFFFF
# Higher values = more power


@dataclass
class TXPowerSettings:
    """TX power configuration."""

    level_percent: int  # 0-100
    register_value: int  # 0x36 register value

    @classmethod
    def from_percent(cls, percent: int) -> "TXPowerSettings":
        """Create settings from percentage (0-100)."""
        if not 0 <= percent <= 100:
            raise ValueError(f"Percent must be 0-100, got {percent}")

        # Linear mapping: 0% = 0x0000, 100% = 0xFFFF
        # Note: Actual power curve may not be linear
        register_value = int(percent * 0xFFFF / 100)

        return cls(
            level_percent=percent,
            register_value=register_value,
        )

    @classmethod
    def low(cls) -> "TXPowerSettings":
        """Low power preset (~1W)."""
        return cls.from_percent(25)

    @classmethod
    def medium(cls) -> "TXPowerSettings":
        """Medium power preset (~3W)."""
        return cls.from_percent(50)

    @classmethod
    def high(cls) -> "TXPowerSettings":
        """High power preset (~5W)."""
        return cls.from_percent(100)
