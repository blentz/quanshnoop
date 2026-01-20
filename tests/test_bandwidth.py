"""Tests for bandwidth control."""

from quanshnoop.radio.bandwidth import (
    Bandwidth,
    bandwidth_to_khz,
    get_bandwidth_register_value,
)


class TestBandwidth:
    """Test Bandwidth enum."""

    def test_bandwidth_values(self) -> None:
        """Test that bandwidth modes have correct integer values."""
        assert Bandwidth.WIDE == 18856
        assert Bandwidth.NARROW == 18440
        assert Bandwidth.THIN == 13912
        assert Bandwidth.ULTRA_WIDE == 32620
        assert Bandwidth.ULTRA_LOW == 88

    def test_bandwidth_enum_members(self) -> None:
        """Test that all expected bandwidth members exist."""
        expected_members = {"WIDE", "NARROW", "THIN", "ULTRA_WIDE", "ULTRA_LOW"}
        actual_members = {member.name for member in Bandwidth}
        assert actual_members == expected_members

    def test_bandwidth_is_int_enum(self) -> None:
        """Test that Bandwidth values can be used as integers."""
        for bw in Bandwidth:
            assert isinstance(int(bw), int)
            assert 0 <= int(bw) <= 0xFFFF


class TestGetBandwidthRegisterValue:
    """Test get_bandwidth_register_value function."""

    def test_wide_bandwidth(self) -> None:
        """Test getting register value for WIDE bandwidth."""
        value = get_bandwidth_register_value(Bandwidth.WIDE)
        assert value == 18856
        assert value == int(Bandwidth.WIDE)

    def test_narrow_bandwidth(self) -> None:
        """Test getting register value for NARROW bandwidth."""
        value = get_bandwidth_register_value(Bandwidth.NARROW)
        assert value == 18440
        assert value == int(Bandwidth.NARROW)

    def test_thin_bandwidth(self) -> None:
        """Test getting register value for THIN bandwidth."""
        value = get_bandwidth_register_value(Bandwidth.THIN)
        assert value == 13912
        assert value == int(Bandwidth.THIN)

    def test_ultra_wide_bandwidth(self) -> None:
        """Test getting register value for ULTRA_WIDE bandwidth."""
        value = get_bandwidth_register_value(Bandwidth.ULTRA_WIDE)
        assert value == 32620
        assert value == int(Bandwidth.ULTRA_WIDE)

    def test_ultra_low_bandwidth(self) -> None:
        """Test getting register value for ULTRA_LOW bandwidth."""
        value = get_bandwidth_register_value(Bandwidth.ULTRA_LOW)
        assert value == 88
        assert value == int(Bandwidth.ULTRA_LOW)

    def test_all_bandwidths(self) -> None:
        """Test getting register values for all bandwidths."""
        for bw in Bandwidth:
            value = get_bandwidth_register_value(bw)
            assert value == int(bw)
            # Verify value fits in 16 bits
            assert 0 <= value <= 0xFFFF

    def test_register_value_is_16bit(self) -> None:
        """Test that all register values fit in 16 bits."""
        for bw in Bandwidth:
            value = get_bandwidth_register_value(bw)
            assert value <= 0xFFFF
            assert value >= 0


class TestBandwidthToKhz:
    """Test bandwidth_to_khz function."""

    def test_wide_to_khz(self) -> None:
        """Test converting WIDE bandwidth to kHz."""
        khz = bandwidth_to_khz(Bandwidth.WIDE)
        assert khz == 25.0

    def test_narrow_to_khz(self) -> None:
        """Test converting NARROW bandwidth to kHz."""
        khz = bandwidth_to_khz(Bandwidth.NARROW)
        assert khz == 12.5

    def test_thin_to_khz(self) -> None:
        """Test converting THIN bandwidth to kHz."""
        khz = bandwidth_to_khz(Bandwidth.THIN)
        assert khz == 6.25

    def test_ultra_wide_to_khz(self) -> None:
        """Test converting ULTRA_WIDE bandwidth to kHz."""
        khz = bandwidth_to_khz(Bandwidth.ULTRA_WIDE)
        assert khz == 50.0

    def test_ultra_low_to_khz(self) -> None:
        """Test converting ULTRA_LOW bandwidth to kHz."""
        khz = bandwidth_to_khz(Bandwidth.ULTRA_LOW)
        assert khz == 2.5

    def test_all_bandwidths_to_khz(self) -> None:
        """Test converting all bandwidths to kHz."""
        expected_values = {
            Bandwidth.WIDE: 25.0,
            Bandwidth.NARROW: 12.5,
            Bandwidth.THIN: 6.25,
            Bandwidth.ULTRA_WIDE: 50.0,
            Bandwidth.ULTRA_LOW: 2.5,
        }
        for bw, expected_khz in expected_values.items():
            assert bandwidth_to_khz(bw) == expected_khz

    def test_khz_values_are_float(self) -> None:
        """Test that kHz values are floats."""
        for bw in Bandwidth:
            khz = bandwidth_to_khz(bw)
            assert isinstance(khz, float)

    def test_khz_values_are_positive(self) -> None:
        """Test that kHz values are positive."""
        for bw in Bandwidth:
            khz = bandwidth_to_khz(bw)
            assert khz > 0.0

    def test_bandwidth_ordering(self) -> None:
        """Test that bandwidth kHz values are ordered correctly."""
        # ULTRA_LOW < THIN < NARROW < WIDE < ULTRA_WIDE
        assert bandwidth_to_khz(Bandwidth.ULTRA_LOW) < bandwidth_to_khz(Bandwidth.THIN)
        assert bandwidth_to_khz(Bandwidth.THIN) < bandwidth_to_khz(Bandwidth.NARROW)
        assert bandwidth_to_khz(Bandwidth.NARROW) < bandwidth_to_khz(Bandwidth.WIDE)
        assert bandwidth_to_khz(Bandwidth.WIDE) < bandwidth_to_khz(Bandwidth.ULTRA_WIDE)
