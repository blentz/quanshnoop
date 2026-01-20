"""Tests for squelch control."""

import pytest

from quanshnoop.radio.squelch import (
    SQUELCH_THRESHOLDS,
    SquelchLevel,
    SquelchSettings,
    dbm_to_rssi,
    rssi_to_dbm,
)


class TestSquelchLevel:
    """Test SquelchLevel enum."""

    def test_squelch_level_values(self) -> None:
        """Test that squelch levels have correct integer values."""
        assert SquelchLevel.LEVEL_0 == 0
        assert SquelchLevel.LEVEL_1 == 1
        assert SquelchLevel.LEVEL_2 == 2
        assert SquelchLevel.LEVEL_3 == 3
        assert SquelchLevel.LEVEL_4 == 4
        assert SquelchLevel.LEVEL_5 == 5
        assert SquelchLevel.LEVEL_6 == 6
        assert SquelchLevel.LEVEL_7 == 7
        assert SquelchLevel.LEVEL_8 == 8
        assert SquelchLevel.LEVEL_9 == 9

    def test_squelch_level_enum_members(self) -> None:
        """Test that all expected squelch level members exist."""
        expected_members = {
            "LEVEL_0",
            "LEVEL_1",
            "LEVEL_2",
            "LEVEL_3",
            "LEVEL_4",
            "LEVEL_5",
            "LEVEL_6",
            "LEVEL_7",
            "LEVEL_8",
            "LEVEL_9",
        }
        actual_members = {member.name for member in SquelchLevel}
        assert actual_members == expected_members

    def test_squelch_level_is_int_enum(self) -> None:
        """Test that SquelchLevel values can be used as integers."""
        for level in SquelchLevel:
            assert isinstance(int(level), int)
            assert 0 <= int(level) <= 9

    def test_squelch_level_range(self) -> None:
        """Test that all squelch levels are in valid range 0-9."""
        for level in SquelchLevel:
            assert 0 <= level <= 9

    def test_squelch_level_count(self) -> None:
        """Test that there are exactly 10 squelch levels (0-9)."""
        assert len(SquelchLevel) == 10


class TestSquelchThresholds:
    """Test SQUELCH_THRESHOLDS table."""

    def test_thresholds_has_all_levels(self) -> None:
        """Test that SQUELCH_THRESHOLDS has entries for all squelch levels."""
        for level in SquelchLevel:
            assert level in SQUELCH_THRESHOLDS

    def test_thresholds_count(self) -> None:
        """Test that SQUELCH_THRESHOLDS has exactly 10 entries."""
        assert len(SQUELCH_THRESHOLDS) == 10

    def test_threshold_values(self) -> None:
        """Test that threshold values match expected RSSI values."""
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_0] == 0
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_1] == 20
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_2] == 40
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_3] == 60
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_4] == 80
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_5] == 100
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_6] == 120
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_7] == 140
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_8] == 160
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_9] == 180

    def test_thresholds_are_integers(self) -> None:
        """Test that all threshold values are integers."""
        for threshold in SQUELCH_THRESHOLDS.values():
            assert isinstance(threshold, int)

    def test_thresholds_are_non_negative(self) -> None:
        """Test that all threshold values are non-negative."""
        for threshold in SQUELCH_THRESHOLDS.values():
            assert threshold >= 0

    def test_thresholds_are_ascending(self) -> None:
        """Test that threshold values increase with squelch level."""
        for i in range(9):
            level_current = SquelchLevel(i)
            level_next = SquelchLevel(i + 1)
            assert SQUELCH_THRESHOLDS[level_current] < SQUELCH_THRESHOLDS[level_next]

    def test_level_0_threshold_is_zero(self) -> None:
        """Test that LEVEL_0 (open squelch) has threshold of 0."""
        assert SQUELCH_THRESHOLDS[SquelchLevel.LEVEL_0] == 0

    def test_thresholds_in_valid_rssi_range(self) -> None:
        """Test that all thresholds are in valid RSSI range (0-255)."""
        for threshold in SQUELCH_THRESHOLDS.values():
            assert 0 <= threshold <= 255


class TestSquelchSettingsFromLevel:
    """Test SquelchSettings.from_level method."""

    def test_from_level_0(self) -> None:
        """Test creating settings from level 0."""
        settings = SquelchSettings.from_level(0)
        assert settings.level == SquelchLevel.LEVEL_0
        assert settings.threshold_rssi == 0

    def test_from_level_5(self) -> None:
        """Test creating settings from level 5 (default)."""
        settings = SquelchSettings.from_level(5)
        assert settings.level == SquelchLevel.LEVEL_5
        assert settings.threshold_rssi == 100

    def test_from_level_9(self) -> None:
        """Test creating settings from level 9 (highest)."""
        settings = SquelchSettings.from_level(9)
        assert settings.level == SquelchLevel.LEVEL_9
        assert settings.threshold_rssi == 180

    def test_from_level_all_valid_levels(self) -> None:
        """Test creating settings from all valid levels (0-9)."""
        for level in range(10):
            settings = SquelchSettings.from_level(level)
            assert settings.level == SquelchLevel(level)
            assert settings.threshold_rssi == SQUELCH_THRESHOLDS[SquelchLevel(level)]

    def test_from_level_negative_raises(self) -> None:
        """Test that negative level raises ValueError."""
        with pytest.raises(ValueError, match="Squelch level must be 0-9"):
            SquelchSettings.from_level(-1)

        with pytest.raises(ValueError, match="Squelch level must be 0-9"):
            SquelchSettings.from_level(-10)

    def test_from_level_over_9_raises(self) -> None:
        """Test that level > 9 raises ValueError."""
        with pytest.raises(ValueError, match="Squelch level must be 0-9"):
            SquelchSettings.from_level(10)

        with pytest.raises(ValueError, match="Squelch level must be 0-9"):
            SquelchSettings.from_level(100)

    def test_from_level_threshold_matches_table(self) -> None:
        """Test that from_level uses values from SQUELCH_THRESHOLDS table."""
        for level in range(10):
            settings = SquelchSettings.from_level(level)
            sq_level = SquelchLevel(level)
            assert settings.threshold_rssi == SQUELCH_THRESHOLDS[sq_level]

    def test_from_level_creates_correct_enum(self) -> None:
        """Test that from_level creates correct SquelchLevel enum value."""
        for level in range(10):
            settings = SquelchSettings.from_level(level)
            assert isinstance(settings.level, SquelchLevel)
            assert int(settings.level) == level


class TestSquelchSettingsIsOpen:
    """Test SquelchSettings.is_open method."""

    def test_is_open_level_0_always_open(self) -> None:
        """Test that level 0 squelch is always open."""
        settings = SquelchSettings.from_level(0)
        # Should be open for any RSSI value
        assert settings.is_open(0) is True
        assert settings.is_open(1) is True
        assert settings.is_open(100) is True
        assert settings.is_open(255) is True

    def test_is_open_at_threshold(self) -> None:
        """Test that squelch opens exactly at threshold."""
        settings = SquelchSettings.from_level(5)
        # Threshold is 100 for level 5
        assert settings.is_open(100) is True

    def test_is_open_above_threshold(self) -> None:
        """Test that squelch is open above threshold."""
        settings = SquelchSettings.from_level(5)
        assert settings.is_open(101) is True
        assert settings.is_open(150) is True
        assert settings.is_open(255) is True

    def test_is_open_below_threshold(self) -> None:
        """Test that squelch is closed below threshold."""
        settings = SquelchSettings.from_level(5)
        # Threshold is 100 for level 5
        assert settings.is_open(99) is False
        assert settings.is_open(50) is False
        assert settings.is_open(0) is False

    def test_is_open_level_1_boundary(self) -> None:
        """Test is_open boundary for level 1."""
        settings = SquelchSettings.from_level(1)
        # Threshold is 20 for level 1
        assert settings.is_open(19) is False
        assert settings.is_open(20) is True
        assert settings.is_open(21) is True

    def test_is_open_level_9_boundary(self) -> None:
        """Test is_open boundary for level 9."""
        settings = SquelchSettings.from_level(9)
        # Threshold is 180 for level 9
        assert settings.is_open(179) is False
        assert settings.is_open(180) is True
        assert settings.is_open(181) is True

    def test_is_open_all_levels(self) -> None:
        """Test is_open for all squelch levels."""
        for level in range(10):
            settings = SquelchSettings.from_level(level)
            threshold = SQUELCH_THRESHOLDS[SquelchLevel(level)]

            # Below threshold should be closed
            if threshold > 0:
                assert settings.is_open(threshold - 1) is False

            # At and above threshold should be open
            assert settings.is_open(threshold) is True
            assert settings.is_open(threshold + 1) is True


class TestRssiToDbm:
    """Test rssi_to_dbm conversion function."""

    def test_rssi_0_to_dbm(self) -> None:
        """Test converting RSSI 0 to dBm."""
        dbm = rssi_to_dbm(0)
        assert dbm == -160.0

    def test_rssi_255_to_dbm(self) -> None:
        """Test converting RSSI 255 to dBm."""
        dbm = rssi_to_dbm(255)
        assert dbm == -32.5

    def test_rssi_128_to_dbm(self) -> None:
        """Test converting RSSI 128 to dBm (mid-range)."""
        dbm = rssi_to_dbm(128)
        assert dbm == -96.0

    def test_rssi_to_dbm_returns_float(self) -> None:
        """Test that rssi_to_dbm returns float values."""
        for rssi in [0, 1, 50, 100, 200, 255]:
            dbm = rssi_to_dbm(rssi)
            assert isinstance(dbm, float)

    def test_rssi_to_dbm_formula(self) -> None:
        """Test rssi_to_dbm follows correct formula: (rssi / 2.0) - 160.0."""
        test_values = [0, 20, 50, 100, 150, 200, 255]
        for rssi in test_values:
            expected = (rssi / 2.0) - 160.0
            actual = rssi_to_dbm(rssi)
            assert actual == expected

    def test_rssi_to_dbm_range(self) -> None:
        """Test that rssi_to_dbm produces values in expected dBm range."""
        # For RSSI 0-255, dBm should be -160.0 to -32.5
        assert rssi_to_dbm(0) == -160.0
        assert rssi_to_dbm(255) == -32.5
        # Mid-range check
        dbm_mid = rssi_to_dbm(127)
        assert -160.0 < dbm_mid < -32.5


class TestDbmToRssi:
    """Test dbm_to_rssi conversion function."""

    def test_dbm_minus_160_to_rssi(self) -> None:
        """Test converting -160 dBm to RSSI."""
        rssi = dbm_to_rssi(-160.0)
        assert rssi == 0

    def test_dbm_minus_32_5_to_rssi(self) -> None:
        """Test converting -32.5 dBm to RSSI."""
        rssi = dbm_to_rssi(-32.5)
        assert rssi == 255

    def test_dbm_minus_96_to_rssi(self) -> None:
        """Test converting -96 dBm to RSSI (mid-range)."""
        rssi = dbm_to_rssi(-96.0)
        assert rssi == 128

    def test_dbm_to_rssi_returns_int(self) -> None:
        """Test that dbm_to_rssi returns integer values."""
        for dbm in [-160.0, -100.0, -50.0, -32.5]:
            rssi = dbm_to_rssi(dbm)
            assert isinstance(rssi, int)

    def test_dbm_to_rssi_formula(self) -> None:
        """Test dbm_to_rssi follows correct formula: int((dbm + 160.0) * 2.0)."""
        test_values = [-160.0, -140.0, -100.0, -60.0, -32.5]
        for dbm in test_values:
            expected = int((dbm + 160.0) * 2.0)
            actual = dbm_to_rssi(dbm)
            assert actual == expected

    def test_dbm_to_rssi_bounds_upper(self) -> None:
        """Test that dbm_to_rssi clamps values to maximum 255."""
        # Values above -32.5 dBm should be clamped to 255
        assert dbm_to_rssi(0.0) == 255
        assert dbm_to_rssi(100.0) == 255
        assert dbm_to_rssi(-10.0) == 255

    def test_dbm_to_rssi_bounds_lower(self) -> None:
        """Test that dbm_to_rssi clamps values to minimum 0."""
        # Values below -160 dBm should be clamped to 0
        assert dbm_to_rssi(-200.0) == 0
        assert dbm_to_rssi(-300.0) == 0
        assert dbm_to_rssi(-1000.0) == 0

    def test_dbm_to_rssi_valid_range(self) -> None:
        """Test that dbm_to_rssi always returns values in 0-255 range."""
        test_values = [-200.0, -160.0, -100.0, -50.0, -32.5, 0.0, 100.0]
        for dbm in test_values:
            rssi = dbm_to_rssi(dbm)
            assert 0 <= rssi <= 255


class TestRssiDbmRoundTrip:
    """Test round-trip conversions between RSSI and dBm."""

    def test_rssi_to_dbm_to_rssi(self) -> None:
        """Test converting RSSI -> dBm -> RSSI preserves value."""
        for rssi in [0, 50, 100, 150, 200, 255]:
            dbm = rssi_to_dbm(rssi)
            rssi_back = dbm_to_rssi(dbm)
            assert rssi_back == rssi

    def test_dbm_to_rssi_to_dbm_in_range(self) -> None:
        """Test converting dBm -> RSSI -> dBm for valid range."""
        # For values in valid range (-160 to -32.5), should round-trip
        for dbm in [-160.0, -140.0, -100.0, -60.0, -32.5]:
            rssi = dbm_to_rssi(dbm)
            dbm_back = rssi_to_dbm(rssi)
            # Allow small floating point error
            assert abs(dbm_back - dbm) < 0.01

    def test_dbm_to_rssi_to_dbm_out_of_range(self) -> None:
        """Test converting dBm -> RSSI -> dBm for out-of-range values."""
        # Values outside valid range get clamped
        # -200 dBm -> 0 RSSI -> -160 dBm
        assert dbm_to_rssi(-200.0) == 0
        assert rssi_to_dbm(0) == -160.0

        # 100 dBm -> 255 RSSI -> -32.5 dBm
        assert dbm_to_rssi(100.0) == 255
        assert rssi_to_dbm(255) == -32.5


class TestSquelchSettingsDataclass:
    """Test SquelchSettings dataclass functionality."""

    def test_manual_construction(self) -> None:
        """Test manually constructing SquelchSettings."""
        settings = SquelchSettings(level=SquelchLevel.LEVEL_3, threshold_rssi=60)
        assert settings.level == SquelchLevel.LEVEL_3
        assert settings.threshold_rssi == 60

    def test_fields_are_accessible(self) -> None:
        """Test that SquelchSettings fields are accessible."""
        settings = SquelchSettings.from_level(5)
        assert isinstance(settings.level, SquelchLevel)
        assert isinstance(settings.threshold_rssi, int)

    def test_equality(self) -> None:
        """Test SquelchSettings equality."""
        settings1 = SquelchSettings(level=SquelchLevel.LEVEL_5, threshold_rssi=100)
        settings2 = SquelchSettings(level=SquelchLevel.LEVEL_5, threshold_rssi=100)
        settings3 = SquelchSettings(level=SquelchLevel.LEVEL_6, threshold_rssi=120)

        assert settings1 == settings2
        assert settings1 != settings3

    def test_repr(self) -> None:
        """Test SquelchSettings string representation."""
        settings = SquelchSettings(level=SquelchLevel.LEVEL_5, threshold_rssi=100)
        repr_str = repr(settings)
        assert "SquelchSettings" in repr_str
        assert "level" in repr_str
        assert "threshold_rssi" in repr_str


class TestSquelchSettingsEdgeCases:
    """Test edge cases and corner conditions."""

    def test_consistency_across_all_levels(self) -> None:
        """Test that all levels produce consistent settings."""
        for level in range(10):
            settings = SquelchSettings.from_level(level)
            sq_level = SquelchLevel(level)

            # Verify level matches
            assert settings.level == sq_level
            assert int(settings.level) == level

            # Verify threshold matches table
            assert settings.threshold_rssi == SQUELCH_THRESHOLDS[sq_level]

    def test_threshold_consistency_with_is_open(self) -> None:
        """Test that threshold value is consistent with is_open logic."""
        for level in range(10):
            settings = SquelchSettings.from_level(level)
            threshold = settings.threshold_rssi

            # Squelch should be open at threshold
            assert settings.is_open(threshold) is True

            # Squelch should be closed just below threshold (if threshold > 0)
            if threshold > 0:
                assert settings.is_open(threshold - 1) is False
