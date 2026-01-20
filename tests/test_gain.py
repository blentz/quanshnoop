"""Tests for RF gain and AGC control."""

import pytest

from quanshnoop.radio.gain import (
    AGCMode,
    GainSettings,
    gain_db_to_level,
    level_to_gain_db,
)


class TestAGCMode:
    """Test AGCMode enum."""

    def test_agc_mode_values(self) -> None:
        """Test that AGC modes have correct integer values."""
        assert AGCMode.AUTO == 0
        assert AGCMode.MANUAL == 1
        assert AGCMode.FIXED == 2

    def test_agc_mode_members(self) -> None:
        """Test that all expected AGC modes exist."""
        modes = list(AGCMode)
        assert len(modes) == 3
        assert AGCMode.AUTO in modes
        assert AGCMode.MANUAL in modes
        assert AGCMode.FIXED in modes

    def test_agc_mode_is_int_enum(self) -> None:
        """Test that AGCMode values are integers."""
        for mode in AGCMode:
            assert isinstance(int(mode), int)


class TestGainSettingsAuto:
    """Test GainSettings.auto() method."""

    def test_auto_creates_auto_mode(self) -> None:
        """Test that auto() creates AUTO mode settings."""
        settings = GainSettings.auto()
        assert settings.mode == AGCMode.AUTO

    def test_auto_level_is_zero(self) -> None:
        """Test that auto() sets level to 0."""
        settings = GainSettings.auto()
        assert settings.level == 0

    def test_auto_register_defaults(self) -> None:
        """Test that auto() uses default register values."""
        settings = GainSettings.auto()
        assert settings.reg10 == 0
        assert settings.reg11 == 0
        assert settings.reg12 == 0
        assert settings.reg13 == 0


class TestGainSettingsManual:
    """Test GainSettings.manual() method."""

    def test_manual_creates_manual_mode(self) -> None:
        """Test that manual() creates MANUAL mode settings."""
        settings = GainSettings.manual(21)
        assert settings.mode == AGCMode.MANUAL

    def test_manual_level_minimum(self) -> None:
        """Test manual() with minimum level (0)."""
        settings = GainSettings.manual(0)
        assert settings.level == 0
        assert settings.reg10 == 0x0000
        assert settings.reg11 == 0x0000
        assert settings.reg12 == 0x0000
        assert settings.reg13 == 0x0000

    def test_manual_level_maximum(self) -> None:
        """Test manual() with maximum level (42)."""
        settings = GainSettings.manual(42)
        assert settings.level == 42
        assert settings.reg10 == 0xFFFF
        assert settings.reg11 == 0xFFFF
        assert settings.reg12 == 0xFFFF
        assert settings.reg13 == 0xFFFF

    def test_manual_level_middle(self) -> None:
        """Test manual() with middle level (21)."""
        settings = GainSettings.manual(21)
        assert settings.level == 21
        # 21 is half of 42, so should be approximately 0x7FFF
        expected = int(21 * 0xFFFF / 42)
        assert settings.reg10 == expected
        assert settings.reg11 == expected
        assert settings.reg12 == expected
        assert settings.reg13 == expected
        # Verify it's close to 0x7FFF
        assert abs(settings.reg10 - 0x7FFF) <= 1

    def test_manual_all_registers_same(self) -> None:
        """Test that manual() sets all registers to same value."""
        for level in [0, 10, 21, 30, 42]:
            settings = GainSettings.manual(level)
            assert settings.reg10 == settings.reg11
            assert settings.reg11 == settings.reg12
            assert settings.reg12 == settings.reg13

    def test_manual_linear_mapping(self) -> None:
        """Test that manual() uses linear register mapping."""
        settings_0 = GainSettings.manual(0)
        settings_21 = GainSettings.manual(21)
        settings_42 = GainSettings.manual(42)

        # Check endpoints
        assert settings_0.reg10 == 0x0000
        assert settings_42.reg10 == 0xFFFF

        # Check middle is approximately halfway
        assert abs(settings_21.reg10 - 0xFFFF / 2) <= 1

    def test_manual_register_values_are_ints(self) -> None:
        """Test that manual() produces integer register values."""
        for level in range(0, 43):
            settings = GainSettings.manual(level)
            assert isinstance(settings.reg10, int)
            assert isinstance(settings.reg11, int)
            assert isinstance(settings.reg12, int)
            assert isinstance(settings.reg13, int)

    def test_manual_register_values_in_16bit_range(self) -> None:
        """Test that manual() register values fit in 16 bits."""
        for level in range(0, 43):
            settings = GainSettings.manual(level)
            assert 0 <= settings.reg10 <= 0xFFFF
            assert 0 <= settings.reg11 <= 0xFFFF
            assert 0 <= settings.reg12 <= 0xFFFF
            assert 0 <= settings.reg13 <= 0xFFFF


class TestGainSettingsManualValidation:
    """Test GainSettings.manual() validation."""

    def test_manual_negative_level_raises(self) -> None:
        """Test that negative level raises ValueError."""
        with pytest.raises(ValueError, match="Gain level must be 0-42"):
            GainSettings.manual(-1)

        with pytest.raises(ValueError, match="Gain level must be 0-42"):
            GainSettings.manual(-42)

    def test_manual_level_over_42_raises(self) -> None:
        """Test that level > 42 raises ValueError."""
        with pytest.raises(ValueError, match="Gain level must be 0-42"):
            GainSettings.manual(43)

        with pytest.raises(ValueError, match="Gain level must be 0-42"):
            GainSettings.manual(100)

    def test_manual_valid_levels(self) -> None:
        """Test that all valid levels (0-42) are accepted."""
        for level in range(0, 43):
            settings = GainSettings.manual(level)
            assert settings.level == level


class TestGainSettingsGainDb:
    """Test GainSettings.gain_db property."""

    def test_gain_db_minimum(self) -> None:
        """Test gain_db for minimum level (0)."""
        settings = GainSettings.manual(0)
        assert settings.gain_db == -93.0

    def test_gain_db_maximum(self) -> None:
        """Test gain_db for maximum level (42)."""
        settings = GainSettings.manual(42)
        assert settings.gain_db == 0.0

    def test_gain_db_middle(self) -> None:
        """Test gain_db for middle level (21)."""
        settings = GainSettings.manual(21)
        # 21 is half of 42, so should be halfway between -93 and 0
        expected = -93.0 + (21 * 93.0 / 42.0)
        assert abs(settings.gain_db - expected) < 0.01
        # Should be approximately -46.5 dB
        assert abs(settings.gain_db - (-46.5)) < 0.1

    def test_gain_db_linear(self) -> None:
        """Test that gain_db is linear across levels."""
        # Use equal step sizes to test linearity
        levels = [0, 10, 20, 30, 40]
        dbs = [GainSettings.manual(level).gain_db for level in levels]

        # Check that differences are approximately equal
        differences = [dbs[i + 1] - dbs[i] for i in range(len(dbs) - 1)]
        avg_diff = sum(differences) / len(differences)

        for diff in differences:
            # Allow small variance due to rounding
            assert abs(diff - avg_diff) < 0.1

    def test_gain_db_auto_mode(self) -> None:
        """Test gain_db for auto mode."""
        settings = GainSettings.auto()
        # Level is 0, so should be -93.0 dB
        assert settings.gain_db == -93.0


class TestLevelToGainDb:
    """Test level_to_gain_db() function."""

    def test_level_to_gain_db_minimum(self) -> None:
        """Test conversion for minimum level (0)."""
        db = level_to_gain_db(0)
        assert db == -93.0

    def test_level_to_gain_db_maximum(self) -> None:
        """Test conversion for maximum level (42)."""
        db = level_to_gain_db(42)
        assert db == 0.0

    def test_level_to_gain_db_middle(self) -> None:
        """Test conversion for middle level (21)."""
        db = level_to_gain_db(21)
        expected = -93.0 + (21 * 93.0 / 42.0)
        assert abs(db - expected) < 0.01

    def test_level_to_gain_db_all_valid_levels(self) -> None:
        """Test conversion for all valid levels."""
        for level in range(0, 43):
            db = level_to_gain_db(level)
            # Should be in range [-93.0, 0.0]
            assert -93.0 <= db <= 0.0

    def test_level_to_gain_db_negative_raises(self) -> None:
        """Test that negative level raises ValueError."""
        with pytest.raises(ValueError, match="Level must be 0-42"):
            level_to_gain_db(-1)

    def test_level_to_gain_db_over_42_raises(self) -> None:
        """Test that level > 42 raises ValueError."""
        with pytest.raises(ValueError, match="Level must be 0-42"):
            level_to_gain_db(43)

    def test_level_to_gain_db_matches_gain_settings(self) -> None:
        """Test that level_to_gain_db matches GainSettings.gain_db."""
        for level in range(0, 43):
            settings = GainSettings.manual(level)
            db = level_to_gain_db(level)
            assert abs(settings.gain_db - db) < 0.01


class TestGainDbToLevel:
    """Test gain_db_to_level() function."""

    def test_gain_db_to_level_minimum(self) -> None:
        """Test conversion for minimum dB (-93.0)."""
        level = gain_db_to_level(-93.0)
        assert level == 0

    def test_gain_db_to_level_maximum(self) -> None:
        """Test conversion for maximum dB (0.0)."""
        level = gain_db_to_level(0.0)
        assert level == 42

    def test_gain_db_to_level_middle(self) -> None:
        """Test conversion for middle dB (~-46.5)."""
        level = gain_db_to_level(-46.5)
        # Should be close to 21
        assert abs(level - 21) <= 1

    def test_gain_db_to_level_below_minimum(self) -> None:
        """Test conversion for dB below minimum."""
        level = gain_db_to_level(-100.0)
        assert level == 0

        level = gain_db_to_level(-200.0)
        assert level == 0

    def test_gain_db_to_level_above_maximum(self) -> None:
        """Test conversion for dB above maximum."""
        level = gain_db_to_level(10.0)
        assert level == 42

        level = gain_db_to_level(100.0)
        assert level == 42

    def test_gain_db_to_level_bounds_clipping(self) -> None:
        """Test that gain_db_to_level clips to valid range."""
        # Test various out-of-range values
        assert 0 <= gain_db_to_level(-1000.0) <= 42
        assert 0 <= gain_db_to_level(1000.0) <= 42
        assert gain_db_to_level(-1000.0) == 0
        assert gain_db_to_level(1000.0) == 42

    def test_gain_db_to_level_all_valid_dbs(self) -> None:
        """Test conversion for all valid dB values."""
        for db in range(-93, 1):
            level = gain_db_to_level(float(db))
            assert 0 <= level <= 42

    def test_gain_db_to_level_round_trip(self) -> None:
        """Test round-trip conversion level -> dB -> level."""
        for original_level in range(0, 43):
            db = level_to_gain_db(original_level)
            recovered_level = gain_db_to_level(db)
            # Should recover the same level (or very close due to rounding)
            assert abs(recovered_level - original_level) <= 1


class TestGainSettingsDataclass:
    """Test GainSettings dataclass functionality."""

    def test_manual_construction(self) -> None:
        """Test manually constructing GainSettings."""
        settings = GainSettings(
            mode=AGCMode.MANUAL,
            level=15,
            reg10=0x1000,
            reg11=0x2000,
            reg12=0x3000,
            reg13=0x4000,
        )
        assert settings.mode == AGCMode.MANUAL
        assert settings.level == 15
        assert settings.reg10 == 0x1000
        assert settings.reg11 == 0x2000
        assert settings.reg12 == 0x3000
        assert settings.reg13 == 0x4000

    def test_fields_are_accessible(self) -> None:
        """Test that GainSettings fields are accessible."""
        settings = GainSettings.manual(10)
        assert isinstance(settings.mode, AGCMode)
        assert isinstance(settings.level, int)
        assert isinstance(settings.reg10, int)
        assert isinstance(settings.reg11, int)
        assert isinstance(settings.reg12, int)
        assert isinstance(settings.reg13, int)

    def test_equality(self) -> None:
        """Test GainSettings equality."""
        settings1 = GainSettings.manual(21)
        settings2 = GainSettings.manual(21)
        settings3 = GainSettings.manual(22)

        assert settings1 == settings2
        assert settings1 != settings3

    def test_repr(self) -> None:
        """Test GainSettings string representation."""
        settings = GainSettings.manual(21)
        repr_str = repr(settings)
        assert "GainSettings" in repr_str
        assert "mode" in repr_str
        assert "level" in repr_str


class TestGainSettingsEdgeCases:
    """Test edge cases and corner conditions."""

    def test_all_modes_constructable(self) -> None:
        """Test that all AGC modes can be used."""
        for mode in AGCMode:
            settings = GainSettings(mode=mode, level=0)
            assert settings.mode == mode

    def test_register_values_never_exceed_16bit(self) -> None:
        """Test that register values never exceed 16-bit range."""
        for level in range(0, 43):
            settings = GainSettings.manual(level)
            assert 0 <= settings.reg10 <= 0xFFFF
            assert 0 <= settings.reg11 <= 0xFFFF
            assert 0 <= settings.reg12 <= 0xFFFF
            assert 0 <= settings.reg13 <= 0xFFFF

    def test_zero_gain(self) -> None:
        """Test minimum gain setting."""
        settings = GainSettings.manual(0)
        assert settings.reg10 == 0
        assert settings.gain_db == -93.0

    def test_maximum_gain(self) -> None:
        """Test maximum gain setting."""
        settings = GainSettings.manual(42)
        assert settings.reg10 == 0xFFFF
        assert settings.gain_db == 0.0

    def test_gain_db_precision(self) -> None:
        """Test that gain_db calculations are precise."""
        for level in range(0, 43):
            settings = GainSettings.manual(level)
            expected_db = -93.0 + (level * 93.0 / 42.0)
            assert abs(settings.gain_db - expected_db) < 1e-10
