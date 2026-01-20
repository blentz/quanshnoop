"""Tests for microphone gain control."""

import pytest

from quanshnoop.radio.mic_gain import (
    MIC_GAIN_BASE,
    MIC_GAIN_MASK,
    MicGainSettings,
    level_to_register,
    register_to_level,
)


class TestMicGainConstants:
    """Test microphone gain constants."""

    def test_mic_gain_base_value(self) -> None:
        """Test that MIC_GAIN_BASE has correct value."""
        assert MIC_GAIN_BASE == 0xE940

    def test_mic_gain_mask_value(self) -> None:
        """Test that MIC_GAIN_MASK has correct value."""
        assert MIC_GAIN_MASK == 0x001F

    def test_mask_covers_5_bits(self) -> None:
        """Test that mask covers exactly 5 bits (0-31)."""
        assert MIC_GAIN_MASK == 0b00011111
        assert MIC_GAIN_MASK == 31


class TestMicGainSettingsFromLevel:
    """Test MicGainSettings.from_level method."""

    def test_from_level_0(self) -> None:
        """Test creating settings from level 0."""
        settings = MicGainSettings.from_level(0)
        assert settings.level == 0
        assert settings.register_value == MIC_GAIN_BASE | 0

    def test_from_level_31(self) -> None:
        """Test creating settings from level 31 (maximum)."""
        settings = MicGainSettings.from_level(31)
        assert settings.level == 31
        assert settings.register_value == MIC_GAIN_BASE | 31

    def test_from_level_16(self) -> None:
        """Test creating settings from level 16 (middle)."""
        settings = MicGainSettings.from_level(16)
        assert settings.level == 16
        assert settings.register_value == MIC_GAIN_BASE | 16

    def test_from_level_1(self) -> None:
        """Test creating settings from level 1."""
        settings = MicGainSettings.from_level(1)
        assert settings.level == 1
        assert settings.register_value == MIC_GAIN_BASE | 1

    def test_from_level_30(self) -> None:
        """Test creating settings from level 30."""
        settings = MicGainSettings.from_level(30)
        assert settings.level == 30
        assert settings.register_value == MIC_GAIN_BASE | 30

    def test_from_level_all_valid_levels(self) -> None:
        """Test creating settings from all valid levels (0-31)."""
        for level in range(32):
            settings = MicGainSettings.from_level(level)
            assert settings.level == level
            assert settings.register_value == MIC_GAIN_BASE | level

    def test_from_level_register_preserves_base(self) -> None:
        """Test that register value preserves base bits."""
        for level in range(32):
            settings = MicGainSettings.from_level(level)
            # High bits should match base
            assert (settings.register_value & ~MIC_GAIN_MASK) == (MIC_GAIN_BASE & ~MIC_GAIN_MASK)
            # Low bits should match level
            assert (settings.register_value & MIC_GAIN_MASK) == level

    def test_from_level_negative_raises(self) -> None:
        """Test that negative level raises ValueError."""
        with pytest.raises(ValueError, match="Mic gain level must be 0-31"):
            MicGainSettings.from_level(-1)

        with pytest.raises(ValueError, match="Mic gain level must be 0-31"):
            MicGainSettings.from_level(-10)

    def test_from_level_over_31_raises(self) -> None:
        """Test that level > 31 raises ValueError."""
        with pytest.raises(ValueError, match="Mic gain level must be 0-31"):
            MicGainSettings.from_level(32)

        with pytest.raises(ValueError, match="Mic gain level must be 0-31"):
            MicGainSettings.from_level(100)

    def test_from_level_register_value_is_int(self) -> None:
        """Test that register values are integers."""
        for level in range(32):
            settings = MicGainSettings.from_level(level)
            assert isinstance(settings.register_value, int)


class TestMicGainSettingsPresets:
    """Test MicGainSettings preset methods."""

    def test_default_preset(self) -> None:
        """Test default mic gain preset."""
        settings = MicGainSettings.default()
        assert settings.level == 16
        expected = MIC_GAIN_BASE | 16
        assert settings.register_value == expected

    def test_minimum_preset(self) -> None:
        """Test minimum mic gain preset."""
        settings = MicGainSettings.minimum()
        assert settings.level == 0
        expected = MIC_GAIN_BASE | 0
        assert settings.register_value == expected

    def test_maximum_preset(self) -> None:
        """Test maximum mic gain preset."""
        settings = MicGainSettings.maximum()
        assert settings.level == 31
        expected = MIC_GAIN_BASE | 31
        assert settings.register_value == expected

    def test_preset_ordering(self) -> None:
        """Test that presets are ordered correctly."""
        minimum = MicGainSettings.minimum()
        default = MicGainSettings.default()
        maximum = MicGainSettings.maximum()

        assert minimum.level < default.level
        assert default.level < maximum.level
        assert minimum.register_value < default.register_value
        assert default.register_value < maximum.register_value

    def test_presets_are_valid(self) -> None:
        """Test that all presets produce valid settings."""
        for preset_method in [
            MicGainSettings.minimum,
            MicGainSettings.default,
            MicGainSettings.maximum,
        ]:
            settings = preset_method()
            assert 0 <= settings.level <= 31
            # Register value should be base OR'd with level
            assert settings.register_value == MIC_GAIN_BASE | settings.level

    def test_default_is_middle(self) -> None:
        """Test that default is approximately middle of range."""
        settings = MicGainSettings.default()
        # 16 is approximately middle of 0-31
        assert 14 <= settings.level <= 17

    def test_preset_consistency_with_from_level(self) -> None:
        """Test that presets match from_level results."""
        assert MicGainSettings.minimum() == MicGainSettings.from_level(0)
        assert MicGainSettings.default() == MicGainSettings.from_level(16)
        assert MicGainSettings.maximum() == MicGainSettings.from_level(31)


class TestLevelToRegister:
    """Test level_to_register() function."""

    def test_level_to_register_0(self) -> None:
        """Test conversion for level 0."""
        register = level_to_register(0)
        assert register == MIC_GAIN_BASE | 0

    def test_level_to_register_31(self) -> None:
        """Test conversion for level 31."""
        register = level_to_register(31)
        assert register == MIC_GAIN_BASE | 31

    def test_level_to_register_16(self) -> None:
        """Test conversion for level 16."""
        register = level_to_register(16)
        assert register == MIC_GAIN_BASE | 16

    def test_level_to_register_all_valid_levels(self) -> None:
        """Test conversion for all valid levels."""
        for level in range(32):
            register = level_to_register(level)
            assert register == MIC_GAIN_BASE | level
            # Verify low 5 bits match level
            assert (register & MIC_GAIN_MASK) == level

    def test_level_to_register_preserves_base(self) -> None:
        """Test that conversion preserves base bits."""
        for level in range(32):
            register = level_to_register(level)
            # High bits should match base
            assert (register & ~MIC_GAIN_MASK) == (MIC_GAIN_BASE & ~MIC_GAIN_MASK)

    def test_level_to_register_negative_raises(self) -> None:
        """Test that negative level raises ValueError."""
        with pytest.raises(ValueError, match="Level must be 0-31"):
            level_to_register(-1)

        with pytest.raises(ValueError, match="Level must be 0-31"):
            level_to_register(-10)

    def test_level_to_register_over_31_raises(self) -> None:
        """Test that level > 31 raises ValueError."""
        with pytest.raises(ValueError, match="Level must be 0-31"):
            level_to_register(32)

        with pytest.raises(ValueError, match="Level must be 0-31"):
            level_to_register(100)

    def test_level_to_register_matches_mic_gain_settings(self) -> None:
        """Test that level_to_register matches MicGainSettings.from_level."""
        for level in range(32):
            settings = MicGainSettings.from_level(level)
            register = level_to_register(level)
            assert register == settings.register_value


class TestRegisterToLevel:
    """Test register_to_level() function."""

    def test_register_to_level_minimum(self) -> None:
        """Test extraction from minimum register value."""
        register = MIC_GAIN_BASE | 0
        level = register_to_level(register)
        assert level == 0

    def test_register_to_level_maximum(self) -> None:
        """Test extraction from maximum register value."""
        register = MIC_GAIN_BASE | 31
        level = register_to_level(register)
        assert level == 31

    def test_register_to_level_middle(self) -> None:
        """Test extraction from middle register value."""
        register = MIC_GAIN_BASE | 16
        level = register_to_level(register)
        assert level == 16

    def test_register_to_level_all_levels(self) -> None:
        """Test extraction for all valid levels."""
        for expected_level in range(32):
            register = MIC_GAIN_BASE | expected_level
            level = register_to_level(register)
            assert level == expected_level

    def test_register_to_level_ignores_high_bits(self) -> None:
        """Test that extraction ignores high bits."""
        # Use different base values but same low bits
        for base in [0x0000, 0xE940, 0xFFE0]:
            for expected_level in range(32):
                register = base | expected_level
                level = register_to_level(register)
                # Should only extract low 5 bits
                assert level == expected_level

    def test_register_to_level_masks_correctly(self) -> None:
        """Test that extraction uses correct mask."""
        # Test that only low 5 bits are extracted
        register = 0xFFFF  # All bits set
        level = register_to_level(register)
        assert level == 31  # Only low 5 bits (0x1F = 31)

    def test_register_to_level_round_trip(self) -> None:
        """Test round-trip conversion level -> register -> level."""
        for original_level in range(32):
            register = level_to_register(original_level)
            recovered_level = register_to_level(register)
            assert recovered_level == original_level

    def test_register_to_level_with_settings_round_trip(self) -> None:
        """Test round-trip with MicGainSettings."""
        for original_level in range(32):
            settings = MicGainSettings.from_level(original_level)
            recovered_level = register_to_level(settings.register_value)
            assert recovered_level == original_level


class TestMicGainSettingsDataclass:
    """Test MicGainSettings dataclass functionality."""

    def test_manual_construction(self) -> None:
        """Test manually constructing MicGainSettings."""
        settings = MicGainSettings(level=20, register_value=0xE954)
        assert settings.level == 20
        assert settings.register_value == 0xE954

    def test_fields_are_accessible(self) -> None:
        """Test that MicGainSettings fields are accessible."""
        settings = MicGainSettings.from_level(15)
        assert isinstance(settings.level, int)
        assert isinstance(settings.register_value, int)

    def test_equality(self) -> None:
        """Test MicGainSettings equality."""
        settings1 = MicGainSettings.from_level(10)
        settings2 = MicGainSettings.from_level(10)
        settings3 = MicGainSettings.from_level(11)

        assert settings1 == settings2
        assert settings1 != settings3

    def test_repr(self) -> None:
        """Test MicGainSettings string representation."""
        settings = MicGainSettings.from_level(20)
        repr_str = repr(settings)
        assert "MicGainSettings" in repr_str
        assert "level" in repr_str
        assert "register_value" in repr_str


class TestMicGainSettingsEdgeCases:
    """Test edge cases and corner conditions."""

    def test_level_0_register_value(self) -> None:
        """Test that level 0 produces correct register value."""
        settings = MicGainSettings.from_level(0)
        assert settings.register_value == 0xE940
        # Verify low bits are 0
        assert (settings.register_value & 0x1F) == 0

    def test_level_31_register_value(self) -> None:
        """Test that level 31 produces correct register value."""
        settings = MicGainSettings.from_level(31)
        assert settings.register_value == 0xE95F
        # Verify low bits are 31 (0x1F)
        assert (settings.register_value & 0x1F) == 31

    def test_register_value_structure(self) -> None:
        """Test register value bit structure."""
        for level in range(32):
            settings = MicGainSettings.from_level(level)
            # Register should be: 0xE940 (base) | level (0-31)
            expected = 0xE940 | level
            assert settings.register_value == expected

    def test_base_bits_never_change(self) -> None:
        """Test that base bits remain constant across levels."""
        base_bits_mask = ~MIC_GAIN_MASK
        expected_base_bits = MIC_GAIN_BASE & base_bits_mask

        for level in range(32):
            settings = MicGainSettings.from_level(level)
            actual_base_bits = settings.register_value & base_bits_mask
            assert actual_base_bits == expected_base_bits

    def test_level_bits_match_level(self) -> None:
        """Test that level bits exactly match level value."""
        for level in range(32):
            settings = MicGainSettings.from_level(level)
            level_bits = settings.register_value & MIC_GAIN_MASK
            assert level_bits == level

    def test_register_value_in_valid_range(self) -> None:
        """Test that register values are in valid 16-bit range."""
        for level in range(32):
            settings = MicGainSettings.from_level(level)
            assert 0 <= settings.register_value <= 0xFFFF

    def test_all_register_values_unique(self) -> None:
        """Test that each level produces unique register value."""
        register_values = set()
        for level in range(32):
            settings = MicGainSettings.from_level(level)
            assert settings.register_value not in register_values
            register_values.add(settings.register_value)
        # Should have 32 unique values
        assert len(register_values) == 32

    def test_register_values_sequential(self) -> None:
        """Test that register values increase sequentially."""
        prev_register = None
        for level in range(32):
            settings = MicGainSettings.from_level(level)
            if prev_register is not None:
                # Each level should increase register by 1
                assert settings.register_value == prev_register + 1
            prev_register = settings.register_value

    def test_boundary_values(self) -> None:
        """Test boundary values explicitly."""
        # Minimum
        min_settings = MicGainSettings.from_level(0)
        assert min_settings.level == 0
        assert min_settings.register_value == 0xE940

        # Maximum
        max_settings = MicGainSettings.from_level(31)
        assert max_settings.level == 31
        assert max_settings.register_value == 0xE95F

        # Difference should be exactly 31
        assert max_settings.register_value - min_settings.register_value == 31
