"""
Tests for S-Meter display component.

Tests cover S-meter scale validation, dBm to S-unit conversion,
numeric S-value calculation, state management, and RSSI conversion.
"""

import pytest

from quanshnoop.views.smeter import (
    S_METER_SCALE,
    SMeterState,
    dbm_to_s_units,
    dbm_to_s_value,
    rssi_to_dbm,
)


class TestSMeterScale:
    """Tests for S_METER_SCALE constant."""

    def test_scale_has_all_entries(self) -> None:
        """Test that S_METER_SCALE has all expected entries."""
        expected_keys = [
            "S0",
            "S1",
            "S2",
            "S3",
            "S4",
            "S5",
            "S6",
            "S7",
            "S8",
            "S9",
            "S9+10",
            "S9+20",
            "S9+30",
            "S9+40",
            "S9+50",
            "S9+60",
        ]

        assert list(S_METER_SCALE.keys()) == expected_keys

    def test_scale_values_monotonic(self) -> None:
        """Test that S_METER_SCALE values are monotonically increasing."""
        values = list(S_METER_SCALE.values())
        for i in range(len(values) - 1):
            assert values[i] < values[i + 1]

    def test_s0_is_lowest(self) -> None:
        """Test that S0 represents the lowest signal level."""
        assert S_METER_SCALE["S0"] == -127

    def test_s9_is_standard_reference(self) -> None:
        """Test that S9 is at the standard -73 dBm reference."""
        assert S_METER_SCALE["S9"] == -73

    def test_s9_plus_increments(self) -> None:
        """Test that S9+ increments are 10 dB apart."""
        assert S_METER_SCALE["S9+10"] == -63
        assert S_METER_SCALE["S9+20"] == -53
        assert S_METER_SCALE["S9+30"] == -43
        assert S_METER_SCALE["S9+40"] == -33
        assert S_METER_SCALE["S9+50"] == -23
        assert S_METER_SCALE["S9+60"] == -13

    def test_s1_to_s9_increments(self) -> None:
        """Test that S1-S9 increments are 6 dB apart."""
        for i in range(9):
            s_current = f"S{i}"
            s_next = f"S{i + 1}"
            if s_current in S_METER_SCALE and s_next in S_METER_SCALE:
                diff = S_METER_SCALE[s_next] - S_METER_SCALE[s_current]
                assert diff == 6


class TestDbmToSUnits:
    """Tests for dbm_to_s_units function."""

    def test_very_weak_signal_returns_s0(self) -> None:
        """Test very weak signals map to S0."""
        assert dbm_to_s_units(-130) == "S0"
        assert dbm_to_s_units(-127) == "S0"

    def test_exact_boundary_values(self) -> None:
        """Test exact boundary values for each S-unit."""
        assert dbm_to_s_units(-121) == "S1"
        assert dbm_to_s_units(-115) == "S2"
        assert dbm_to_s_units(-109) == "S3"
        assert dbm_to_s_units(-103) == "S4"
        assert dbm_to_s_units(-97) == "S5"
        assert dbm_to_s_units(-91) == "S6"
        assert dbm_to_s_units(-85) == "S7"
        assert dbm_to_s_units(-79) == "S8"
        assert dbm_to_s_units(-73) == "S9"

    def test_s9_plus_boundaries(self) -> None:
        """Test S9+ boundary values."""
        assert dbm_to_s_units(-63) == "S9+10"
        assert dbm_to_s_units(-53) == "S9+20"
        assert dbm_to_s_units(-43) == "S9+30"
        assert dbm_to_s_units(-33) == "S9+40"
        assert dbm_to_s_units(-23) == "S9+50"

    def test_very_strong_signal_returns_s9_plus_60(self) -> None:
        """Test very strong signals map to S9+60."""
        assert dbm_to_s_units(-13) == "S9+60"
        assert dbm_to_s_units(-10) == "S9+60"
        assert dbm_to_s_units(0) == "S9+60"

    def test_values_between_boundaries(self) -> None:
        """Test values between S-unit boundaries."""
        assert dbm_to_s_units(-120) == "S2"
        assert dbm_to_s_units(-114) == "S3"
        assert dbm_to_s_units(-80) == "S8"
        assert dbm_to_s_units(-74) == "S9"

    def test_negative_infinity_edge_case(self) -> None:
        """Test extremely weak signal edge case."""
        assert dbm_to_s_units(-200) == "S0"

    def test_positive_dbm_edge_case(self) -> None:
        """Test positive dBm (very strong signal) edge case."""
        assert dbm_to_s_units(10) == "S9+60"


class TestDbmToSValue:
    """Tests for dbm_to_s_value function."""

    def test_very_weak_signal_returns_zero(self) -> None:
        """Test very weak signals return 0.0."""
        assert dbm_to_s_value(-130) == 0.0
        assert dbm_to_s_value(-127) == 0.0

    def test_very_strong_signal_returns_fifteen(self) -> None:
        """Test very strong signals return 15.0."""
        assert dbm_to_s_value(-13) == 15.0
        assert dbm_to_s_value(-10) == 15.0
        assert dbm_to_s_value(0) == 15.0

    def test_s0_to_s9_linear_progression(self) -> None:
        """Test S0-S9 range has linear progression."""
        # S0 at -127 dBm should be 0.0
        assert dbm_to_s_value(-127) == pytest.approx(0.0)
        # S9 at -73 dBm should be 9.0
        assert dbm_to_s_value(-73) == pytest.approx(9.0)
        # Midpoint at -100 dBm should be 4.5
        assert dbm_to_s_value(-100) == pytest.approx(4.5)

    def test_s9_plus_range_linear_progression(self) -> None:
        """Test S9+ range has linear progression."""
        # S9 at -73 dBm should be 9.0
        assert dbm_to_s_value(-73) == pytest.approx(9.0)
        # S9+10 at -63 dBm should be 10.0
        assert dbm_to_s_value(-63) == pytest.approx(10.0)
        # S9+30 at -43 dBm should be 12.0
        assert dbm_to_s_value(-43) == pytest.approx(12.0)
        # S9+60 at -13 dBm should be 15.0
        assert dbm_to_s_value(-13) == pytest.approx(15.0)

    def test_intermediate_values(self) -> None:
        """Test intermediate values between S-units."""
        # -124 dBm: 3 dB above -127, should be 0.5
        assert dbm_to_s_value(-124) == pytest.approx(0.5)
        # -121 dBm: 6 dB above -127, should be 1.0
        assert dbm_to_s_value(-121) == pytest.approx(1.0)
        # -76 dBm: 3 dB above -79, should be 8.5
        assert dbm_to_s_value(-76) == pytest.approx(8.5)

    def test_s_value_never_exceeds_range(self) -> None:
        """Test S-value is always in valid range 0-15."""
        test_values = [-200, -127, -100, -73, -50, -13, 0, 20]
        for dbm in test_values:
            s_value = dbm_to_s_value(dbm)
            assert 0.0 <= s_value <= 15.0

    def test_s_value_monotonic_increase(self) -> None:
        """Test that S-value increases monotonically with dBm."""
        previous = dbm_to_s_value(-127)
        for dbm in range(-126, -12):
            current = dbm_to_s_value(dbm)
            assert current >= previous
            previous = current


class TestSMeterState:
    """Tests for SMeterState dataclass."""

    def test_default_initialization(self) -> None:
        """Test SMeterState initializes with correct defaults."""
        state = SMeterState()

        assert state.dbm == -127.0
        assert state.s_reading == "S0"
        assert state.s_value == 0.0
        assert state.peak_dbm == -127.0
        assert state.peak_hold_ms == 1000

    def test_custom_initialization(self) -> None:
        """Test SMeterState can be initialized with custom values."""
        state = SMeterState(
            dbm=-73.0,
            s_reading="S9",
            s_value=9.0,
            peak_dbm=-60.0,
            peak_hold_ms=2000,
        )

        assert state.dbm == -73.0
        assert state.s_reading == "S9"
        assert state.s_value == 9.0
        assert state.peak_dbm == -60.0
        assert state.peak_hold_ms == 2000

    def test_update_sets_dbm(self) -> None:
        """Test update() sets dbm value."""
        state = SMeterState()
        state.update(-80.0)

        assert state.dbm == -80.0

    def test_update_sets_s_reading(self) -> None:
        """Test update() sets s_reading correctly."""
        state = SMeterState()
        state.update(-80.0)

        assert state.s_reading == "S8"

    def test_update_sets_s_value(self) -> None:
        """Test update() sets s_value correctly."""
        state = SMeterState()
        state.update(-73.0)

        assert state.s_value == pytest.approx(9.0)

    def test_update_increases_peak(self) -> None:
        """Test update() increases peak when signal is stronger."""
        state = SMeterState()
        state.update(-100.0)
        assert state.peak_dbm == -100.0

        state.update(-80.0)
        assert state.peak_dbm == -80.0

    def test_update_preserves_peak(self) -> None:
        """Test update() preserves peak when signal is weaker."""
        state = SMeterState()
        state.update(-80.0)
        assert state.peak_dbm == -80.0

        state.update(-90.0)
        assert state.peak_dbm == -80.0  # Peak should not decrease

    def test_reset_peak_sets_to_current(self) -> None:
        """Test reset_peak() sets peak to current dBm."""
        state = SMeterState()
        state.update(-80.0)
        state.update(-90.0)
        assert state.peak_dbm == -80.0

        state.reset_peak()
        assert state.peak_dbm == -90.0  # Reset to current

    def test_multiple_updates_track_peak(self) -> None:
        """Test multiple updates correctly track peak hold."""
        state = SMeterState()

        state.update(-100.0)
        assert state.peak_dbm == -100.0

        state.update(-80.0)
        assert state.peak_dbm == -80.0

        state.update(-90.0)
        assert state.peak_dbm == -80.0

        state.update(-70.0)
        assert state.peak_dbm == -70.0

        state.update(-85.0)
        assert state.peak_dbm == -70.0

    def test_update_sequence_realistic_scenario(self) -> None:
        """Test realistic scenario of signal fluctuation."""
        state = SMeterState()

        # Weak signal
        state.update(-110.0)
        assert state.s_reading == "S3"
        assert state.peak_dbm == -110.0

        # Signal gets stronger
        state.update(-85.0)
        assert state.s_reading == "S7"
        assert state.peak_dbm == -85.0

        # Signal peaks
        state.update(-73.0)
        assert state.s_reading == "S9"
        assert state.peak_dbm == -73.0

        # Signal drops
        state.update(-90.0)
        assert state.s_reading == "S7"
        assert state.peak_dbm == -73.0  # Peak holds

        # Reset and verify
        state.reset_peak()
        assert state.peak_dbm == -90.0


class TestRssiToDbm:
    """Tests for rssi_to_dbm function."""

    def test_rssi_zero_converts_correctly(self) -> None:
        """Test RSSI value of 0 converts to -160 dBm."""
        assert rssi_to_dbm(0) == -160.0

    def test_rssi_max_converts_correctly(self) -> None:
        """Test RSSI value of 255 converts to -32.5 dBm."""
        assert rssi_to_dbm(255) == pytest.approx(-32.5)

    def test_rssi_midpoint_converts_correctly(self) -> None:
        """Test RSSI value of 128 converts correctly."""
        # 128 / 2 - 160 = 64 - 160 = -96
        assert rssi_to_dbm(128) == pytest.approx(-96.0)

    def test_rssi_conversion_formula(self) -> None:
        """Test RSSI conversion follows formula: (RSSI / 2) - 160."""
        test_cases = [
            (0, -160.0),
            (50, -135.0),
            (100, -110.0),
            (150, -85.0),
            (200, -60.0),
            (255, -32.5),
        ]

        for rssi, expected_dbm in test_cases:
            assert rssi_to_dbm(rssi) == pytest.approx(expected_dbm)

    def test_rssi_typical_values(self) -> None:
        """Test typical RSSI values map to reasonable dBm."""
        # Weak signal: RSSI 20 -> -150 dBm
        assert rssi_to_dbm(20) == pytest.approx(-150.0)

        # Medium signal: RSSI 120 -> -100 dBm
        assert rssi_to_dbm(120) == pytest.approx(-100.0)

        # Strong signal: RSSI 220 -> -50 dBm
        assert rssi_to_dbm(220) == pytest.approx(-50.0)

    def test_rssi_to_s_meter_integration(self) -> None:
        """Test RSSI conversion integrates with S-meter functions."""
        # RSSI 174 -> -73 dBm -> S9
        rssi = 174
        dbm = rssi_to_dbm(rssi)
        assert dbm == pytest.approx(-73.0)
        assert dbm_to_s_units(dbm) == "S9"
        assert dbm_to_s_value(dbm) == pytest.approx(9.0)

    def test_rssi_decimal_precision(self) -> None:
        """Test RSSI conversion maintains decimal precision."""
        # Odd RSSI values should produce .5 dBm
        assert rssi_to_dbm(1) == pytest.approx(-159.5)
        assert rssi_to_dbm(101) == pytest.approx(-109.5)
        assert rssi_to_dbm(201) == pytest.approx(-59.5)
