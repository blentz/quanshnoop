"""Tests for TX power control."""

import pytest

from quanshnoop.radio.power import TXPowerSettings


class TestTXPowerSettingsFromPercent:
    """Test TXPowerSettings.from_percent method."""

    def test_from_percent_0(self) -> None:
        """Test creating settings from 0%."""
        settings = TXPowerSettings.from_percent(0)
        assert settings.level_percent == 0
        assert settings.register_value == 0x0000

    def test_from_percent_100(self) -> None:
        """Test creating settings from 100%."""
        settings = TXPowerSettings.from_percent(100)
        assert settings.level_percent == 100
        assert settings.register_value == 0xFFFF

    def test_from_percent_50(self) -> None:
        """Test creating settings from 50%."""
        settings = TXPowerSettings.from_percent(50)
        assert settings.level_percent == 50
        # 50% should be approximately half of 0xFFFF
        expected = int(50 * 0xFFFF / 100)
        assert settings.register_value == expected
        # Verify it's close to 0x7FFF (32767)
        assert abs(settings.register_value - 0x7FFF) <= 1

    def test_from_percent_25(self) -> None:
        """Test creating settings from 25%."""
        settings = TXPowerSettings.from_percent(25)
        assert settings.level_percent == 25
        expected = int(25 * 0xFFFF / 100)
        assert settings.register_value == expected

    def test_from_percent_75(self) -> None:
        """Test creating settings from 75%."""
        settings = TXPowerSettings.from_percent(75)
        assert settings.level_percent == 75
        expected = int(75 * 0xFFFF / 100)
        assert settings.register_value == expected

    def test_from_percent_1(self) -> None:
        """Test creating settings from 1%."""
        settings = TXPowerSettings.from_percent(1)
        assert settings.level_percent == 1
        assert settings.register_value > 0
        assert settings.register_value <= 0xFFFF

    def test_from_percent_99(self) -> None:
        """Test creating settings from 99%."""
        settings = TXPowerSettings.from_percent(99)
        assert settings.level_percent == 99
        assert settings.register_value < 0xFFFF
        assert settings.register_value > 0

    def test_from_percent_bounds_checking(self) -> None:
        """Test that from_percent validates bounds."""
        # Valid range: 0-100
        for percent in [0, 1, 50, 99, 100]:
            settings = TXPowerSettings.from_percent(percent)
            assert 0 <= settings.register_value <= 0xFFFF

    def test_from_percent_negative_raises(self) -> None:
        """Test that negative percent raises ValueError."""
        with pytest.raises(ValueError, match="Percent must be 0-100"):
            TXPowerSettings.from_percent(-1)

        with pytest.raises(ValueError, match="Percent must be 0-100"):
            TXPowerSettings.from_percent(-100)

    def test_from_percent_over_100_raises(self) -> None:
        """Test that percent > 100 raises ValueError."""
        with pytest.raises(ValueError, match="Percent must be 0-100"):
            TXPowerSettings.from_percent(101)

        with pytest.raises(ValueError, match="Percent must be 0-100"):
            TXPowerSettings.from_percent(200)

    def test_from_percent_linear_mapping(self) -> None:
        """Test that percent mapping is linear."""
        # Test several points to verify linearity
        settings_0 = TXPowerSettings.from_percent(0)
        settings_25 = TXPowerSettings.from_percent(25)
        settings_50 = TXPowerSettings.from_percent(50)
        settings_75 = TXPowerSettings.from_percent(75)
        settings_100 = TXPowerSettings.from_percent(100)

        # Check linear progression
        assert settings_0.register_value == 0
        assert settings_100.register_value == 0xFFFF

        # 50% should be approximately halfway
        assert abs(settings_50.register_value - 0xFFFF / 2) <= 1

        # Differences should be approximately equal
        diff_0_25 = settings_25.register_value - settings_0.register_value
        diff_25_50 = settings_50.register_value - settings_25.register_value
        diff_50_75 = settings_75.register_value - settings_50.register_value
        diff_75_100 = settings_100.register_value - settings_75.register_value

        # Allow for rounding errors (±1)
        assert abs(diff_0_25 - diff_25_50) <= 1
        assert abs(diff_25_50 - diff_50_75) <= 1
        assert abs(diff_50_75 - diff_75_100) <= 1

    def test_from_percent_register_value_is_int(self) -> None:
        """Test that register values are integers."""
        for percent in range(0, 101, 10):
            settings = TXPowerSettings.from_percent(percent)
            assert isinstance(settings.register_value, int)


class TestTXPowerSettingsPresets:
    """Test TXPowerSettings preset methods."""

    def test_low_preset(self) -> None:
        """Test low power preset."""
        settings = TXPowerSettings.low()
        assert settings.level_percent == 25
        expected = int(25 * 0xFFFF / 100)
        assert settings.register_value == expected

    def test_medium_preset(self) -> None:
        """Test medium power preset."""
        settings = TXPowerSettings.medium()
        assert settings.level_percent == 50
        expected = int(50 * 0xFFFF / 100)
        assert settings.register_value == expected

    def test_high_preset(self) -> None:
        """Test high power preset."""
        settings = TXPowerSettings.high()
        assert settings.level_percent == 100
        assert settings.register_value == 0xFFFF

    def test_preset_ordering(self) -> None:
        """Test that presets are ordered correctly."""
        low = TXPowerSettings.low()
        medium = TXPowerSettings.medium()
        high = TXPowerSettings.high()

        assert low.register_value < medium.register_value
        assert medium.register_value < high.register_value
        assert low.level_percent < medium.level_percent
        assert medium.level_percent < high.level_percent

    def test_presets_are_valid(self) -> None:
        """Test that all presets produce valid settings."""
        for preset_method in [
            TXPowerSettings.low,
            TXPowerSettings.medium,
            TXPowerSettings.high,
        ]:
            settings = preset_method()
            assert 0 <= settings.level_percent <= 100
            assert 0 <= settings.register_value <= 0xFFFF


class TestTXPowerSettingsDataclass:
    """Test TXPowerSettings dataclass functionality."""

    def test_manual_construction(self) -> None:
        """Test manually constructing TXPowerSettings."""
        settings = TXPowerSettings(level_percent=42, register_value=0x1234)
        assert settings.level_percent == 42
        assert settings.register_value == 0x1234

    def test_fields_are_accessible(self) -> None:
        """Test that TXPowerSettings fields are accessible."""
        settings = TXPowerSettings.from_percent(60)
        # Should be able to read fields
        assert isinstance(settings.level_percent, int)
        assert isinstance(settings.register_value, int)

    def test_equality(self) -> None:
        """Test TXPowerSettings equality."""
        settings1 = TXPowerSettings(level_percent=50, register_value=0x7FFF)
        settings2 = TXPowerSettings(level_percent=50, register_value=0x7FFF)
        settings3 = TXPowerSettings(level_percent=50, register_value=0x8000)

        assert settings1 == settings2
        assert settings1 != settings3

    def test_repr(self) -> None:
        """Test TXPowerSettings string representation."""
        settings = TXPowerSettings(level_percent=50, register_value=0x7FFF)
        repr_str = repr(settings)
        assert "TXPowerSettings" in repr_str
        assert "level_percent" in repr_str
        assert "register_value" in repr_str


class TestTXPowerSettingsEdgeCases:
    """Test edge cases and corner conditions."""

    def test_register_value_never_exceeds_16bit(self) -> None:
        """Test that register values never exceed 16-bit range."""
        for percent in range(0, 101):
            settings = TXPowerSettings.from_percent(percent)
            assert 0 <= settings.register_value <= 0xFFFF

    def test_zero_power(self) -> None:
        """Test zero power setting."""
        settings = TXPowerSettings.from_percent(0)
        assert settings.register_value == 0
        # Verify it's truly zero, not just small
        assert settings.register_value == 0x0000

    def test_maximum_power(self) -> None:
        """Test maximum power setting."""
        settings = TXPowerSettings.from_percent(100)
        assert settings.register_value == 0xFFFF
        # Verify it's truly max, not just close
        assert settings.register_value == 65535

    def test_consistency_with_preset_values(self) -> None:
        """Test that from_percent matches preset values."""
        assert TXPowerSettings.from_percent(25) == TXPowerSettings.low()
        assert TXPowerSettings.from_percent(50) == TXPowerSettings.medium()
        assert TXPowerSettings.from_percent(100) == TXPowerSettings.high()
