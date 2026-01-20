"""Tests for compander control."""

import pytest

from quanshnoop.radio.compander import CompanderMode, CompanderSettings


class TestCompanderMode:
    """Test CompanderMode enum."""

    def test_compander_mode_values(self) -> None:
        """Test that compander modes have correct integer values."""
        assert int(CompanderMode.OFF) == 0
        assert int(CompanderMode.RX_ONLY) == 1
        assert int(CompanderMode.TX_ONLY) == 2
        assert int(CompanderMode.BOTH) == 3

    def test_compander_mode_enum_members(self) -> None:
        """Test that all expected compander mode members exist."""
        expected_members = {
            "OFF",
            "RX_ONLY",
            "TX_ONLY",
            "BOTH",
        }
        actual_members = {member.name for member in CompanderMode}
        assert actual_members == expected_members

    def test_compander_mode_is_int_enum(self) -> None:
        """Test that CompanderMode values can be used as integers."""
        for mode in CompanderMode:
            assert isinstance(int(mode), int)
            assert 0 <= int(mode) <= 3

    def test_compander_mode_range(self) -> None:
        """Test that all compander modes are in valid range 0-3."""
        for mode in CompanderMode:
            assert 0 <= mode <= 3

    def test_compander_mode_count(self) -> None:
        """Test that there are exactly 4 compander modes (0-3)."""
        assert len(CompanderMode) == 4


class TestCompanderSettingsOff:
    """Test CompanderSettings.off factory method."""

    def test_off_creates_off_mode(self) -> None:
        """Test that off() creates settings with OFF mode."""
        settings = CompanderSettings.off()
        assert settings.mode == CompanderMode.OFF

    def test_off_zeros_all_registers(self) -> None:
        """Test that off() sets all register values to 0."""
        settings = CompanderSettings.off()
        assert settings.reg28_value == 0
        assert settings.reg29_value == 0
        assert settings.reg31_value == 0

    def test_off_is_consistent(self) -> None:
        """Test that multiple calls to off() return equivalent settings."""
        settings1 = CompanderSettings.off()
        settings2 = CompanderSettings.off()
        assert settings1 == settings2


class TestCompanderSettingsRxOnly:
    """Test CompanderSettings.rx_only factory method."""

    def test_rx_only_creates_rx_only_mode(self) -> None:
        """Test that rx_only() creates settings with RX_ONLY mode."""
        settings = CompanderSettings.rx_only()
        assert settings.mode == CompanderMode.RX_ONLY

    def test_rx_only_sets_reg31_value(self) -> None:
        """Test that rx_only() sets reg31_value."""
        settings = CompanderSettings.rx_only()
        # Placeholder value 0x0001 as per spec
        assert settings.reg31_value == 0x0001

    def test_rx_only_reg28_default(self) -> None:
        """Test that rx_only() leaves reg28_value at default."""
        settings = CompanderSettings.rx_only()
        assert settings.reg28_value == 0

    def test_rx_only_reg29_default(self) -> None:
        """Test that rx_only() leaves reg29_value at default."""
        settings = CompanderSettings.rx_only()
        assert settings.reg29_value == 0

    def test_rx_only_is_consistent(self) -> None:
        """Test that multiple calls to rx_only() return equivalent settings."""
        settings1 = CompanderSettings.rx_only()
        settings2 = CompanderSettings.rx_only()
        assert settings1 == settings2


class TestCompanderSettingsTxOnly:
    """Test CompanderSettings.tx_only factory method."""

    def test_tx_only_creates_tx_only_mode(self) -> None:
        """Test that tx_only() creates settings with TX_ONLY mode."""
        settings = CompanderSettings.tx_only()
        assert settings.mode == CompanderMode.TX_ONLY

    def test_tx_only_sets_reg31_value(self) -> None:
        """Test that tx_only() sets reg31_value."""
        settings = CompanderSettings.tx_only()
        # Placeholder value 0x0002 as per spec
        assert settings.reg31_value == 0x0002

    def test_tx_only_reg28_default(self) -> None:
        """Test that tx_only() leaves reg28_value at default."""
        settings = CompanderSettings.tx_only()
        assert settings.reg28_value == 0

    def test_tx_only_reg29_default(self) -> None:
        """Test that tx_only() leaves reg29_value at default."""
        settings = CompanderSettings.tx_only()
        assert settings.reg29_value == 0

    def test_tx_only_is_consistent(self) -> None:
        """Test that multiple calls to tx_only() return equivalent settings."""
        settings1 = CompanderSettings.tx_only()
        settings2 = CompanderSettings.tx_only()
        assert settings1 == settings2


class TestCompanderSettingsBoth:
    """Test CompanderSettings.both factory method."""

    def test_both_creates_both_mode(self) -> None:
        """Test that both() creates settings with BOTH mode."""
        settings = CompanderSettings.both()
        assert settings.mode == CompanderMode.BOTH

    def test_both_sets_reg31_value(self) -> None:
        """Test that both() sets reg31_value."""
        settings = CompanderSettings.both()
        # Placeholder value 0x0003 as per spec
        assert settings.reg31_value == 0x0003

    def test_both_reg28_default(self) -> None:
        """Test that both() leaves reg28_value at default."""
        settings = CompanderSettings.both()
        assert settings.reg28_value == 0

    def test_both_reg29_default(self) -> None:
        """Test that both() leaves reg29_value at default."""
        settings = CompanderSettings.both()
        assert settings.reg29_value == 0

    def test_both_is_consistent(self) -> None:
        """Test that multiple calls to both() return equivalent settings."""
        settings1 = CompanderSettings.both()
        settings2 = CompanderSettings.both()
        assert settings1 == settings2


class TestCompanderSettingsFromMode:
    """Test CompanderSettings.from_mode method."""

    def test_from_mode_off(self) -> None:
        """Test from_mode with OFF mode."""
        settings = CompanderSettings.from_mode(CompanderMode.OFF)
        assert settings.mode == CompanderMode.OFF
        assert settings.reg28_value == 0
        assert settings.reg29_value == 0
        assert settings.reg31_value == 0

    def test_from_mode_rx_only(self) -> None:
        """Test from_mode with RX_ONLY mode."""
        settings = CompanderSettings.from_mode(CompanderMode.RX_ONLY)
        assert settings.mode == CompanderMode.RX_ONLY
        assert settings.reg31_value == 0x0001

    def test_from_mode_tx_only(self) -> None:
        """Test from_mode with TX_ONLY mode."""
        settings = CompanderSettings.from_mode(CompanderMode.TX_ONLY)
        assert settings.mode == CompanderMode.TX_ONLY
        assert settings.reg31_value == 0x0002

    def test_from_mode_both(self) -> None:
        """Test from_mode with BOTH mode."""
        settings = CompanderSettings.from_mode(CompanderMode.BOTH)
        assert settings.mode == CompanderMode.BOTH
        assert settings.reg31_value == 0x0003

    def test_from_mode_all_modes(self) -> None:
        """Test from_mode with all valid modes."""
        for mode in CompanderMode:
            settings = CompanderSettings.from_mode(mode)
            assert settings.mode == mode

    def test_from_mode_matches_factory_methods(self) -> None:
        """Test that from_mode produces same results as factory methods."""
        assert CompanderSettings.from_mode(CompanderMode.OFF) == CompanderSettings.off()
        assert CompanderSettings.from_mode(CompanderMode.RX_ONLY) == CompanderSettings.rx_only()
        assert CompanderSettings.from_mode(CompanderMode.TX_ONLY) == CompanderSettings.tx_only()
        assert CompanderSettings.from_mode(CompanderMode.BOTH) == CompanderSettings.both()

    def test_from_mode_invalid_raises_keyerror(self) -> None:
        """Test that from_mode with invalid mode raises KeyError."""
        # Create an invalid mode value (not in enum)
        with pytest.raises(KeyError):
            # Cast to bypass type checking
            CompanderSettings.from_mode(999)  # type: ignore[arg-type]


class TestCompanderSettingsDataclass:
    """Test CompanderSettings dataclass functionality."""

    def test_manual_construction(self) -> None:
        """Test manually constructing CompanderSettings."""
        settings = CompanderSettings(
            mode=CompanderMode.RX_ONLY,
            reg28_value=0x1234,
            reg29_value=0x5678,
            reg31_value=0xABCD,
        )
        assert settings.mode == CompanderMode.RX_ONLY
        assert settings.reg28_value == 0x1234
        assert settings.reg29_value == 0x5678
        assert settings.reg31_value == 0xABCD

    def test_manual_construction_minimal(self) -> None:
        """Test manually constructing CompanderSettings with only mode."""
        settings = CompanderSettings(mode=CompanderMode.OFF)
        assert settings.mode == CompanderMode.OFF
        assert settings.reg28_value == 0
        assert settings.reg29_value == 0
        assert settings.reg31_value == 0

    def test_fields_are_accessible(self) -> None:
        """Test that CompanderSettings fields are accessible."""
        settings = CompanderSettings.both()
        assert isinstance(settings.mode, CompanderMode)
        assert isinstance(settings.reg28_value, int)
        assert isinstance(settings.reg29_value, int)
        assert isinstance(settings.reg31_value, int)

    def test_equality(self) -> None:
        """Test CompanderSettings equality."""
        settings1 = CompanderSettings(mode=CompanderMode.BOTH, reg31_value=0x0003)
        settings2 = CompanderSettings(mode=CompanderMode.BOTH, reg31_value=0x0003)
        settings3 = CompanderSettings(mode=CompanderMode.RX_ONLY, reg31_value=0x0001)

        assert settings1 == settings2
        assert settings1 != settings3

    def test_equality_with_different_registers(self) -> None:
        """Test equality when register values differ."""
        settings1 = CompanderSettings(mode=CompanderMode.BOTH, reg31_value=0x0003)
        settings2 = CompanderSettings(mode=CompanderMode.BOTH, reg31_value=0x0004)

        assert settings1 != settings2

    def test_repr(self) -> None:
        """Test CompanderSettings string representation."""
        settings = CompanderSettings(mode=CompanderMode.BOTH, reg31_value=0x0003)
        repr_str = repr(settings)
        assert "CompanderSettings" in repr_str
        assert "mode" in repr_str
        assert "reg28_value" in repr_str
        assert "reg29_value" in repr_str
        assert "reg31_value" in repr_str


class TestCompanderSettingsRegisterValues:
    """Test register value assignments in CompanderSettings."""

    def test_off_mode_register_values(self) -> None:
        """Test that OFF mode has all registers set to 0."""
        settings = CompanderSettings.off()
        assert settings.reg28_value == 0
        assert settings.reg29_value == 0
        assert settings.reg31_value == 0

    def test_rx_only_mode_register_values(self) -> None:
        """Test that RX_ONLY mode has correct register values."""
        settings = CompanderSettings.rx_only()
        assert settings.reg31_value == 0x0001

    def test_tx_only_mode_register_values(self) -> None:
        """Test that TX_ONLY mode has correct register values."""
        settings = CompanderSettings.tx_only()
        assert settings.reg31_value == 0x0002

    def test_both_mode_register_values(self) -> None:
        """Test that BOTH mode has correct register values."""
        settings = CompanderSettings.both()
        assert settings.reg31_value == 0x0003

    def test_register_values_are_16bit(self) -> None:
        """Test that all register values fit in 16 bits."""
        for mode in CompanderMode:
            settings = CompanderSettings.from_mode(mode)
            assert 0 <= settings.reg28_value <= 0xFFFF
            assert 0 <= settings.reg29_value <= 0xFFFF
            assert 0 <= settings.reg31_value <= 0xFFFF

    def test_register_values_are_integers(self) -> None:
        """Test that all register values are integers."""
        for mode in CompanderMode:
            settings = CompanderSettings.from_mode(mode)
            assert isinstance(settings.reg28_value, int)
            assert isinstance(settings.reg29_value, int)
            assert isinstance(settings.reg31_value, int)


class TestCompanderSettingsEdgeCases:
    """Test edge cases and corner conditions."""

    def test_all_modes_produce_valid_settings(self) -> None:
        """Test that all modes produce valid CompanderSettings."""
        for mode in CompanderMode:
            settings = CompanderSettings.from_mode(mode)
            assert isinstance(settings, CompanderSettings)
            assert settings.mode == mode

    def test_factory_methods_return_compander_settings(self) -> None:
        """Test that all factory methods return CompanderSettings instances."""
        assert isinstance(CompanderSettings.off(), CompanderSettings)
        assert isinstance(CompanderSettings.rx_only(), CompanderSettings)
        assert isinstance(CompanderSettings.tx_only(), CompanderSettings)
        assert isinstance(CompanderSettings.both(), CompanderSettings)

    def test_mode_values_are_unique(self) -> None:
        """Test that each mode produces unique register combinations."""
        settings_list = [CompanderSettings.from_mode(mode) for mode in CompanderMode]
        # At least the mode field should be unique
        modes = [s.mode for s in settings_list]
        assert len(set(modes)) == len(modes)

    def test_register_values_consistency(self) -> None:
        """Test that register values are consistent across factory methods."""
        # OFF should always be all zeros
        assert CompanderSettings.off().reg31_value == 0
        assert CompanderSettings.from_mode(CompanderMode.OFF).reg31_value == 0

        # RX_ONLY should always be 0x0001
        assert CompanderSettings.rx_only().reg31_value == 0x0001
        assert CompanderSettings.from_mode(CompanderMode.RX_ONLY).reg31_value == 0x0001

        # TX_ONLY should always be 0x0002
        assert CompanderSettings.tx_only().reg31_value == 0x0002
        assert CompanderSettings.from_mode(CompanderMode.TX_ONLY).reg31_value == 0x0002

        # BOTH should always be 0x0003
        assert CompanderSettings.both().reg31_value == 0x0003
        assert CompanderSettings.from_mode(CompanderMode.BOTH).reg31_value == 0x0003


class TestCompanderModeIntegration:
    """Test integration between CompanderMode and CompanderSettings."""

    def test_mode_enum_values_match_settings(self) -> None:
        """Test that mode enum values are preserved in settings."""
        for mode in CompanderMode:
            settings = CompanderSettings.from_mode(mode)
            assert int(settings.mode) == int(mode)

    def test_all_enum_members_have_factory(self) -> None:
        """Test that all enum members can be created via from_mode."""
        for mode in CompanderMode:
            # Should not raise
            settings = CompanderSettings.from_mode(mode)
            assert settings is not None

    def test_mode_to_settings_is_deterministic(self) -> None:
        """Test that same mode always produces same settings."""
        for mode in CompanderMode:
            settings1 = CompanderSettings.from_mode(mode)
            settings2 = CompanderSettings.from_mode(mode)
            assert settings1 == settings2
