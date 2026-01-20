"""Tests for RF gain and AGC control."""

import pytest

from quanshnoop.radio.gain import (
    AGC_GAIN_TABLE,
    DEFAULT_GAIN_LEVEL,
    MAX_GAIN_LEVEL,
    MIN_GAIN_LEVEL,
    AGCMode,
    GainEntry,
    GainSettings,
    GainStages,
    decode_reg13,
    encode_reg13,
    gain_db_to_level,
    level_to_gain_db,
)


class TestGainTable:
    """Test the AGC gain table constants."""

    def test_gain_table_has_43_entries(self) -> None:
        """Test that gain table has exactly 43 entries (0-42)."""
        assert len(AGC_GAIN_TABLE) == 43

    def test_gain_table_entries_are_gain_entry(self) -> None:
        """Test that all entries are GainEntry tuples."""
        for entry in AGC_GAIN_TABLE:
            assert isinstance(entry, GainEntry)
            assert isinstance(entry.reg13, int)
            assert isinstance(entry.gain_db, int)

    def test_gain_table_index_0_is_default(self) -> None:
        """Test that index 0 is firmware default (-7dB)."""
        assert AGC_GAIN_TABLE[0].reg13 == 0x03BE
        assert AGC_GAIN_TABLE[0].gain_db == -7

    def test_gain_table_index_1_is_minimum(self) -> None:
        """Test that index 1 is minimum gain (-93dB)."""
        assert AGC_GAIN_TABLE[1].reg13 == 0x0000
        assert AGC_GAIN_TABLE[1].gain_db == -93

    def test_gain_table_index_42_is_maximum(self) -> None:
        """Test that index 42 is maximum gain (0dB)."""
        assert AGC_GAIN_TABLE[42].reg13 == 0x03FF
        assert AGC_GAIN_TABLE[42].gain_db == 0

    def test_gain_table_reg13_values_are_16bit(self) -> None:
        """Test that all reg13 values fit in 16 bits."""
        for entry in AGC_GAIN_TABLE:
            assert 0 <= entry.reg13 <= 0xFFFF

    def test_gain_table_gain_db_range(self) -> None:
        """Test that gain values are in expected range."""
        for entry in AGC_GAIN_TABLE:
            assert -93 <= entry.gain_db <= 0

    def test_gain_table_monotonic_from_1_to_42(self) -> None:
        """Test that gain increases monotonically from index 1 to 42."""
        for i in range(2, 43):
            assert AGC_GAIN_TABLE[i].gain_db > AGC_GAIN_TABLE[i - 1].gain_db


class TestGainConstants:
    """Test gain module constants."""

    def test_min_gain_level(self) -> None:
        """Test MIN_GAIN_LEVEL is 1."""
        assert MIN_GAIN_LEVEL == 1

    def test_max_gain_level(self) -> None:
        """Test MAX_GAIN_LEVEL is 42."""
        assert MAX_GAIN_LEVEL == 42

    def test_default_gain_level(self) -> None:
        """Test DEFAULT_GAIN_LEVEL is 0."""
        assert DEFAULT_GAIN_LEVEL == 0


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


class TestGainStages:
    """Test GainStages named tuple and encode/decode functions."""

    def test_gain_stages_fields(self) -> None:
        """Test GainStages has correct fields."""
        stages = GainStages(lna_short=3, lna=5, mixer=3, pga=6)
        assert stages.lna_short == 3
        assert stages.lna == 5
        assert stages.mixer == 3
        assert stages.pga == 6

    def test_decode_reg13_default(self) -> None:
        """Test decoding firmware default register value."""
        # 0x03BE = 0b0000_0011_1011_1110
        # lna_short = 3, lna = 11 (but masked to 0xF = 11), mixer = 3, pga = 2
        # Wait, let me recalculate:
        # 0x03BE = 0b11_1011_1110
        # bits 8-9: 0x03 >> 8 = 3
        # bits 4-7: (0xBE >> 4) & 0xF = 0xB = 11? No...
        # 0x3BE = 958 decimal
        # binary: 0011 1011 1110
        # bits 8-9 (lna_short): (958 >> 8) & 0x03 = 3 & 3 = 3
        # bits 4-7 (lna): (958 >> 4) & 0x0F = 59 & 15 = 11?
        # Hmm 958 >> 4 = 59, 59 & 0x0F = 11
        # That's > 7, which doesn't match the comment "3 5 3 6"
        # Let me check the bit layout from the original comment
        # The comment says: 3 5 3 6 for 0x03BE
        # So the encoding must be different. Let me look at the code...
        # 0x03BE = 0b0000_0011_1011_1110
        # If we decode using the stated formula:
        #   lna_short = (v >> 8) & 0x03 = 3
        #   lna = (v >> 4) & 0x0F = 0xB = 11 (doesn't match "5")
        #
        # Actually looking at the table values, the encoding seems to be:
        # For 0x03FF (index 42): "3 7 3 7" means lna_short=3, lna=7, mixer=3, pga=7
        # (0x03FF >> 8) & 0x03 = 3 ✓
        # But (0x03FF >> 4) & 0x0F = 0x3F & 0xF = 15, not 7
        #
        # Let me re-examine. The table shows:
        # 0x03FF = 3 7 3 7 and bits are: 0b11_1111_1111
        # If format is: LL_LLLL_MMPP where L=lna, M=mixer, P=pga...
        # Hmm that doesn't match either.
        #
        # Looking at the source again:
        # (0x03BE, -7),   //  0 .. 3 5 3 6 ..
        # The numbers are: LNA_SHORT=3, LNA=5, MIXER=3, PGA=6
        #
        # 0x03BE in binary: 00000011 10111110
        # Maybe the encoding is:
        #   bits 8-9: lna_short (2 bits) = 3
        #   bits 5-7: lna (3 bits) = 5
        #   bits 3-4: mixer (2 bits) = 3
        #   bits 0-2: pga (3 bits) = 6
        #
        # Let's verify: 0x03BE = 0b00000011_10111110
        # bits 8-9: (0x3BE >> 8) & 0x3 = 3 ✓
        # bits 5-7: (0x3BE >> 5) & 0x7 = 0b1011_11 >> 5 = 0x1D & 0x7 = 5 ✓
        # bits 3-4: (0x3BE >> 3) & 0x3 = 0b10111 & 0x3 = 3 ✓
        # bits 0-2: 0x3BE & 0x7 = 6 ✓
        #
        # So the correct encoding is:
        # Bits 8-9: lna_short (2 bits, 0-3)
        # Bits 5-7: lna (3 bits, 0-7)
        # Bits 3-4: mixer (2 bits, 0-3)
        # Bits 0-2: pga (3 bits, 0-7)
        stages = decode_reg13(0x03BE)
        assert stages.lna_short == 3
        assert stages.lna == 5
        assert stages.mixer == 3
        assert stages.pga == 6

    def test_decode_reg13_minimum(self) -> None:
        """Test decoding minimum gain register value."""
        stages = decode_reg13(0x0000)
        assert stages.lna_short == 0
        assert stages.lna == 0
        assert stages.mixer == 0
        assert stages.pga == 0

    def test_decode_reg13_maximum(self) -> None:
        """Test decoding maximum gain register value."""
        stages = decode_reg13(0x03FF)
        assert stages.lna_short == 3
        assert stages.lna == 7
        assert stages.mixer == 3
        assert stages.pga == 7

    def test_encode_reg13_roundtrip(self) -> None:
        """Test encode/decode roundtrip."""
        for entry in AGC_GAIN_TABLE:
            stages = decode_reg13(entry.reg13)
            encoded = encode_reg13(stages)
            assert encoded == entry.reg13


class TestGainSettingsAuto:
    """Test GainSettings.auto() method."""

    def test_auto_creates_auto_mode(self) -> None:
        """Test that auto() creates AUTO mode settings."""
        settings = GainSettings.auto()
        assert settings.mode == AGCMode.AUTO

    def test_auto_level_is_default(self) -> None:
        """Test that auto() sets level to default (0)."""
        settings = GainSettings.auto()
        assert settings.level == DEFAULT_GAIN_LEVEL


class TestGainSettingsDefault:
    """Test GainSettings.default() method."""

    def test_default_creates_manual_mode(self) -> None:
        """Test that default() creates MANUAL mode settings."""
        settings = GainSettings.default()
        assert settings.mode == AGCMode.MANUAL

    def test_default_uses_index_0(self) -> None:
        """Test that default() uses gain table index 0."""
        settings = GainSettings.default()
        assert settings.level == 0
        assert settings.reg13 == 0x03BE
        assert settings.gain_db == -7


class TestGainSettingsManual:
    """Test GainSettings.manual() method."""

    def test_manual_creates_manual_mode(self) -> None:
        """Test that manual() creates MANUAL mode settings."""
        settings = GainSettings.manual(21)
        assert settings.mode == AGCMode.MANUAL

    def test_manual_level_0_default(self) -> None:
        """Test manual() with level 0 (firmware default)."""
        settings = GainSettings.manual(0)
        assert settings.level == 0
        assert settings.reg13 == 0x03BE
        assert settings.gain_db == -7

    def test_manual_level_1_minimum(self) -> None:
        """Test manual() with level 1 (minimum gain)."""
        settings = GainSettings.manual(1)
        assert settings.level == 1
        assert settings.reg13 == 0x0000
        assert settings.gain_db == -93

    def test_manual_level_42_maximum(self) -> None:
        """Test manual() with level 42 (maximum gain)."""
        settings = GainSettings.manual(42)
        assert settings.level == 42
        assert settings.reg13 == 0x03FF
        assert settings.gain_db == 0

    def test_manual_level_21_middle(self) -> None:
        """Test manual() with level 21."""
        settings = GainSettings.manual(21)
        assert settings.level == 21
        assert settings.reg13 == 0x003F
        assert settings.gain_db == -47

    def test_manual_all_levels_valid(self) -> None:
        """Test that all levels 0-42 produce valid settings."""
        for level in range(43):
            settings = GainSettings.manual(level)
            assert settings.level == level
            assert settings.reg13 == AGC_GAIN_TABLE[level].reg13
            assert settings.gain_db == AGC_GAIN_TABLE[level].gain_db

    def test_manual_reg13_is_16bit(self) -> None:
        """Test that reg13 values are 16-bit."""
        for level in range(43):
            settings = GainSettings.manual(level)
            assert 0 <= settings.reg13 <= 0xFFFF


class TestGainSettingsManualValidation:
    """Test GainSettings.manual() validation."""

    def test_manual_negative_level_raises(self) -> None:
        """Test that negative level raises ValueError."""
        with pytest.raises(ValueError, match="Gain level must be 0-42"):
            GainSettings.manual(-1)

    def test_manual_level_43_raises(self) -> None:
        """Test that level 43 raises ValueError."""
        with pytest.raises(ValueError, match="Gain level must be 0-42"):
            GainSettings.manual(43)

    def test_manual_level_100_raises(self) -> None:
        """Test that level 100 raises ValueError."""
        with pytest.raises(ValueError, match="Gain level must be 0-42"):
            GainSettings.manual(100)


class TestGainSettingsFromDb:
    """Test GainSettings.from_db() method."""

    def test_from_db_exact_match(self) -> None:
        """Test from_db with exact dB value."""
        settings = GainSettings.from_db(-93)
        assert settings.level == 1  # -93dB is index 1

    def test_from_db_maximum(self) -> None:
        """Test from_db with 0dB."""
        settings = GainSettings.from_db(0)
        assert settings.level == 42

    def test_from_db_finds_closest(self) -> None:
        """Test from_db finds closest level."""
        # -50dB is exactly at index 20
        settings = GainSettings.from_db(-50)
        assert settings.level == 20

    def test_from_db_below_minimum(self) -> None:
        """Test from_db with value below minimum."""
        settings = GainSettings.from_db(-100)
        assert settings.level == 1  # Should clamp to minimum

    def test_from_db_above_maximum(self) -> None:
        """Test from_db with value above maximum."""
        settings = GainSettings.from_db(10)
        assert settings.level == 42  # Should clamp to maximum


class TestGainSettingsStages:
    """Test GainSettings.stages property."""

    def test_stages_property(self) -> None:
        """Test that stages property returns decoded values."""
        settings = GainSettings.manual(0)  # Firmware default
        assert settings.stages.lna_short == 3
        assert settings.stages.lna == 5
        assert settings.stages.mixer == 3
        assert settings.stages.pga == 6


class TestLevelToGainDb:
    """Test level_to_gain_db() function."""

    def test_level_0_returns_minus_7(self) -> None:
        """Test level 0 (default) returns -7dB."""
        assert level_to_gain_db(0) == -7

    def test_level_1_returns_minus_93(self) -> None:
        """Test level 1 (minimum) returns -93dB."""
        assert level_to_gain_db(1) == -93

    def test_level_42_returns_0(self) -> None:
        """Test level 42 (maximum) returns 0dB."""
        assert level_to_gain_db(42) == 0

    def test_all_levels_return_table_values(self) -> None:
        """Test all levels return values from gain table."""
        for level in range(43):
            assert level_to_gain_db(level) == AGC_GAIN_TABLE[level].gain_db

    def test_negative_level_raises(self) -> None:
        """Test negative level raises ValueError."""
        with pytest.raises(ValueError, match="Level must be 0-42"):
            level_to_gain_db(-1)

    def test_level_43_raises(self) -> None:
        """Test level 43 raises ValueError."""
        with pytest.raises(ValueError, match="Level must be 0-42"):
            level_to_gain_db(43)


class TestGainDbToLevel:
    """Test gain_db_to_level() function."""

    def test_minus_93_returns_level_1(self) -> None:
        """Test -93dB returns level 1."""
        assert gain_db_to_level(-93) == 1

    def test_0_returns_level_42(self) -> None:
        """Test 0dB returns level 42."""
        assert gain_db_to_level(0) == 42

    def test_minus_50_returns_level_20(self) -> None:
        """Test -50dB (exact match) returns level 20."""
        assert gain_db_to_level(-50) == 20

    def test_finds_closest_level(self) -> None:
        """Test that function finds closest level."""
        # -46dB should be closer to level 21 (-47dB) than level 22 (-45dB)
        level = gain_db_to_level(-46)
        assert level in (21, 22)  # Accept either due to rounding

    def test_below_minimum_returns_level_1(self) -> None:
        """Test values below minimum return level 1."""
        assert gain_db_to_level(-100) == 1
        assert gain_db_to_level(-200) == 1

    def test_above_maximum_returns_level_42(self) -> None:
        """Test values above maximum return level 42."""
        assert gain_db_to_level(10) == 42
        assert gain_db_to_level(100) == 42

    def test_skips_index_0(self) -> None:
        """Test that function skips index 0 (firmware default)."""
        # -7dB is the firmware default (index 0)
        # But gain_db_to_level should never return 0
        level = gain_db_to_level(-7)
        # Should return level 38 (-9dB) or level 39 (-6dB), not 0
        assert level != 0
        assert level in (38, 39)


class TestGainSettingsDataclass:
    """Test GainSettings dataclass functionality."""

    def test_manual_construction(self) -> None:
        """Test manually constructing GainSettings."""
        settings = GainSettings(mode=AGCMode.MANUAL, level=15, reg13=0x000D)
        assert settings.mode == AGCMode.MANUAL
        assert settings.level == 15
        assert settings.reg13 == 0x000D

    def test_fields_are_accessible(self) -> None:
        """Test that GainSettings fields are accessible."""
        settings = GainSettings.manual(10)
        assert isinstance(settings.mode, AGCMode)
        assert isinstance(settings.level, int)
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
        assert "reg13" in repr_str


class TestGainSettingsEdgeCases:
    """Test edge cases and corner conditions."""

    def test_all_modes_constructable(self) -> None:
        """Test that all AGC modes can be used."""
        for mode in AGCMode:
            settings = GainSettings(mode=mode, level=0)
            assert settings.mode == mode

    def test_register_values_match_table(self) -> None:
        """Test that all settings match gain table entries."""
        for level in range(43):
            settings = GainSettings.manual(level)
            entry = AGC_GAIN_TABLE[level]
            assert settings.reg13 == entry.reg13
            assert settings.gain_db == entry.gain_db

    def test_gain_db_property_matches_function(self) -> None:
        """Test gain_db property matches level_to_gain_db function."""
        for level in range(43):
            settings = GainSettings.manual(level)
            assert settings.gain_db == level_to_gain_db(level)
