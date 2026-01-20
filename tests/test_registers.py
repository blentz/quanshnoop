"""
Tests for BK4819 register read/write commands.

This test suite provides comprehensive coverage of the register access layer:
- Register write command building and validation
- Register read command building and validation
- Register response parsing
- Edge cases and error handling
"""

import struct

import pytest

from quanshnoop.radio.commands import (
    CMD_READ_REGISTERS,
    CMD_WRITE_REGISTERS,
    REGISTER_ADDR_MAX,
    REGISTER_ADDR_MIN,
    REGISTER_READ_COUNT_MAX,
    REGISTER_READ_COUNT_MIN,
    REGISTER_VALUE_MAX,
    REGISTER_VALUE_MIN,
    build_read_registers,
    build_write_registers,
    parse_register_info_response,
)
from quanshnoop.radio.registers import BK4819Registers


class TestBuildWriteRegisters:
    """Test BK4819 register write command building."""

    def test_build_write_registers_basic(self) -> None:
        """Build basic register write command."""
        cmd_id, payload = build_write_registers(0x38, 0x1234)

        assert cmd_id == CMD_WRITE_REGISTERS
        # Payload: 2 byte count + 2 byte addr + 2 byte value = 6 bytes
        assert len(payload) == 6

        # Verify payload structure (QuanshengDock format)
        count, reg_addr, value = struct.unpack("<HHH", payload)
        assert count == 1
        assert reg_addr == 0x38
        assert value == 0x1234

    def test_build_write_registers_zero_value(self) -> None:
        """Write zero value to register."""
        cmd_id, payload = build_write_registers(0x10, 0x0000)

        assert cmd_id == CMD_WRITE_REGISTERS
        assert len(payload) == 6

        count, reg_addr, value = struct.unpack("<HHH", payload)
        assert count == 1
        assert reg_addr == 0x10
        assert value == 0x0000

    def test_build_write_registers_max_value(self) -> None:
        """Write maximum value (0xFFFF) to register."""
        cmd_id, payload = build_write_registers(0x7F, 0xFFFF)

        assert cmd_id == CMD_WRITE_REGISTERS
        assert len(payload) == 6

        count, reg_addr, value = struct.unpack("<HHH", payload)
        assert count == 1
        assert reg_addr == 0x7F
        assert value == 0xFFFF

    def test_build_write_registers_min_address(self) -> None:
        """Write to minimum register address (0x00)."""
        cmd_id, payload = build_write_registers(REGISTER_ADDR_MIN, 0x5555)

        assert cmd_id == CMD_WRITE_REGISTERS
        count, reg_addr, value = struct.unpack("<HHH", payload)
        assert count == 1
        assert reg_addr == REGISTER_ADDR_MIN
        assert value == 0x5555

    def test_build_write_registers_max_address(self) -> None:
        """Write to maximum register address (0x7F)."""
        cmd_id, payload = build_write_registers(REGISTER_ADDR_MAX, 0xAAAA)

        assert cmd_id == CMD_WRITE_REGISTERS
        count, reg_addr, value = struct.unpack("<HHH", payload)
        assert count == 1
        assert reg_addr == REGISTER_ADDR_MAX
        assert value == 0xAAAA

    def test_build_write_registers_various_addresses(self) -> None:
        """Write to various valid register addresses."""
        test_cases = [
            (0x00, 0x0000),
            (0x01, 0x0001),
            (0x10, 0x1000),
            (0x38, 0x3800),
            (0x50, 0x5050),  # Audio path register
            (0x67, 0x6767),
            (0x7E, 0x7E7E),
            (0x7F, 0xFFFF),
        ]

        for addr, val in test_cases:
            cmd_id, payload = build_write_registers(addr, val)
            assert cmd_id == CMD_WRITE_REGISTERS
            assert len(payload) == 6

    def test_build_write_registers_bk4819_constants(self) -> None:
        """Write using BK4819Registers constants."""
        # Test with known register constants
        cmd_id, payload = build_write_registers(BK4819Registers.FREQ_LOW, 0x1234)
        assert cmd_id == CMD_WRITE_REGISTERS

        cmd_id, payload = build_write_registers(BK4819Registers.TX_POWER, 0xABCD)
        assert cmd_id == CMD_WRITE_REGISTERS

        cmd_id, payload = build_write_registers(BK4819Registers.RSSI, 0x0000)
        assert cmd_id == CMD_WRITE_REGISTERS

    def test_build_write_registers_invalid_value_negative(self) -> None:
        """Negative value should raise ValueError."""
        with pytest.raises(ValueError, match="value must be 0x0000-0xFFFF"):
            build_write_registers(0x38, -1)

    def test_build_write_registers_invalid_value_too_high(self) -> None:
        """Value > 0xFFFF should raise ValueError."""
        with pytest.raises(ValueError, match="value must be 0x0000-0xFFFF"):
            build_write_registers(0x38, 0x10000)

    def test_build_write_registers_invalid_value_way_too_high(self) -> None:
        """Very large value should raise ValueError."""
        with pytest.raises(ValueError, match="value must be 0x0000-0xFFFF"):
            build_write_registers(0x38, 0xFFFFFFFF)


class TestBuildReadRegisters:
    """Test BK4819 register read command building."""

    def test_build_read_registers_basic(self) -> None:
        """Build basic register read command (single register)."""
        cmd_id, payload = build_read_registers(0x38)

        assert cmd_id == CMD_READ_REGISTERS
        # Payload: count(u16) + addr(u16) = 4 bytes
        assert len(payload) == 4

        # Verify payload structure
        count, reg_addr = struct.unpack("<HH", payload)
        assert count == 1  # Single register
        assert reg_addr == 0x38

    def test_build_read_registers_with_count(self) -> None:
        """Build register read command with count > 1."""
        cmd_id, payload = build_read_registers(0x10, count=4)

        assert cmd_id == CMD_READ_REGISTERS
        # Payload: count(u16) + 4 * addr(u16) = 10 bytes
        assert len(payload) == 10

        # Unpack: count + 4 consecutive addresses
        count, addr1, addr2, addr3, addr4 = struct.unpack("<HHHHH", payload)
        assert count == 4
        assert addr1 == 0x10
        assert addr2 == 0x11
        assert addr3 == 0x12
        assert addr4 == 0x13

    def test_build_read_registers_count_one(self) -> None:
        """Read single register with explicit count=1."""
        cmd_id, payload = build_read_registers(0x38, count=1)

        assert cmd_id == CMD_READ_REGISTERS
        count, reg_addr = struct.unpack("<HH", payload)
        assert count == 1
        assert reg_addr == 0x38

    def test_build_read_registers_max_count(self) -> None:
        """Read maximum number of registers (16)."""
        cmd_id, payload = build_read_registers(0x00, count=16)

        assert cmd_id == CMD_READ_REGISTERS
        # Payload: count(u16) + 16 * addr(u16) = 34 bytes
        assert len(payload) == 34
        count = struct.unpack("<H", payload[:2])[0]
        assert count == 16
        # First address should be 0x00
        first_addr = struct.unpack("<H", payload[2:4])[0]
        assert first_addr == 0x00

    def test_build_read_registers_min_address(self) -> None:
        """Read from minimum register address."""
        cmd_id, payload = build_read_registers(REGISTER_ADDR_MIN, count=1)

        assert cmd_id == CMD_READ_REGISTERS
        count, reg_addr = struct.unpack("<HH", payload)
        assert reg_addr == REGISTER_ADDR_MIN

    def test_build_read_registers_max_address(self) -> None:
        """Read from maximum register address."""
        cmd_id, payload = build_read_registers(REGISTER_ADDR_MAX, count=1)

        assert cmd_id == CMD_READ_REGISTERS
        count, reg_addr = struct.unpack("<HH", payload)
        assert reg_addr == REGISTER_ADDR_MAX

    def test_build_read_registers_various_counts(self) -> None:
        """Read with various valid count values."""
        for cnt in range(REGISTER_READ_COUNT_MIN, REGISTER_READ_COUNT_MAX + 1):
            cmd_id, payload = build_read_registers(0x00, count=cnt)
            assert cmd_id == CMD_READ_REGISTERS
            # Payload: count(u16) + cnt * addr(u16)
            expected_len = 2 + cnt * 2
            assert len(payload) == expected_len
            payload_count = struct.unpack("<H", payload[:2])[0]
            assert payload_count == cnt

    def test_build_read_registers_consecutive_range(self) -> None:
        """Read consecutive registers near end of range."""
        # Read 8 registers starting from 0x70
        cmd_id, payload = build_read_registers(0x70, count=8)

        assert cmd_id == CMD_READ_REGISTERS
        # Payload: count(u16) + 8 * addr(u16) = 18 bytes
        assert len(payload) == 18
        count = struct.unpack("<H", payload[:2])[0]
        assert count == 8
        # Verify addresses are consecutive 0x70..0x77
        addrs = struct.unpack("<8H", payload[2:])
        assert addrs == (0x70, 0x71, 0x72, 0x73, 0x74, 0x75, 0x76, 0x77)

    def test_build_read_registers_bk4819_constants(self) -> None:
        """Read using BK4819Registers constants."""
        # Read RSSI register
        cmd_id, payload = build_read_registers(BK4819Registers.RSSI)
        assert cmd_id == CMD_READ_REGISTERS

        # Read AGC registers (4 consecutive)
        cmd_id, payload = build_read_registers(BK4819Registers.AGC_0, count=4)
        assert cmd_id == CMD_READ_REGISTERS
        count = struct.unpack("<H", payload[:2])[0]
        assert count == 4
        first_addr = struct.unpack("<H", payload[2:4])[0]
        assert first_addr == BK4819Registers.AGC_0

    def test_build_read_registers_multiple_non_consecutive(self) -> None:
        """Read multiple non-consecutive registers using varargs."""
        cmd_id, payload = build_read_registers(0x67, 0x65, 0x69)

        assert cmd_id == CMD_READ_REGISTERS
        # Payload: count(u16) + 3 * addr(u16) = 8 bytes
        assert len(payload) == 8
        count, addr1, addr2, addr3 = struct.unpack("<HHHH", payload)
        assert count == 3
        assert addr1 == 0x67
        assert addr2 == 0x65
        assert addr3 == 0x69

    def test_build_read_registers_invalid_addr_negative(self) -> None:
        """Negative register address should raise ValueError."""
        with pytest.raises(ValueError, match="reg_addr must be 0x00-0x7F"):
            build_read_registers(-1)

    def test_build_read_registers_invalid_addr_too_high(self) -> None:
        """Register address > 0x7F should raise ValueError."""
        with pytest.raises(ValueError, match="reg_addr must be 0x00-0x7F"):
            build_read_registers(0x80)

    def test_build_read_registers_invalid_count_zero(self) -> None:
        """Count of 0 should raise ValueError."""
        with pytest.raises(ValueError, match="count must be 1-16"):
            build_read_registers(0x38, count=0)

    def test_build_read_registers_invalid_count_negative(self) -> None:
        """Negative count should raise ValueError."""
        with pytest.raises(ValueError, match="count must be 1-16"):
            build_read_registers(0x38, count=-1)

    def test_build_read_registers_invalid_count_too_high(self) -> None:
        """Count > 16 should raise ValueError."""
        with pytest.raises(ValueError, match="count must be 1-16"):
            build_read_registers(0x38, count=17)

    def test_build_read_registers_invalid_count_way_too_high(self) -> None:
        """Very large count should raise ValueError."""
        with pytest.raises(ValueError, match="count must be 1-16"):
            build_read_registers(0x38, count=100)

    def test_build_read_registers_exceeds_range(self) -> None:
        """Read that would exceed register range should raise ValueError."""
        # Starting at 0x7F, can only read 1 register
        with pytest.raises(ValueError, match="reg_addr \\+ count would exceed"):
            build_read_registers(0x7F, count=2)

    def test_build_read_registers_exceeds_range_by_many(self) -> None:
        """Read that greatly exceeds range should raise ValueError."""
        with pytest.raises(ValueError, match="reg_addr \\+ count would exceed"):
            build_read_registers(0x71, count=16)  # 0x71 + 16 = 0x81 (exceeds 0x7F)

    def test_build_read_registers_boundary_valid(self) -> None:
        """Read up to exactly 0x7F should work."""
        # Starting at 0x78, reading 8 registers goes to 0x7F (inclusive)
        cmd_id, payload = build_read_registers(0x78, count=8)
        assert cmd_id == CMD_READ_REGISTERS
        # 0x78 + 8 = 0x80, but we read 0x78..0x7F (8 registers)


class TestParseRegisterInfoResponse:
    """Test BK4819 register read response parsing."""

    def test_parse_register_info_single_value(self) -> None:
        """Parse response with single register value."""
        # addr=0x38, count=1, value=0x1234 (lo=0x34, hi=0x12)
        payload = bytes([0x38, 1, 0x34, 0x12])
        result = parse_register_info_response(payload)

        assert len(result) == 1
        assert result[0] == (0x38, 0x1234)

    def test_parse_register_info_multiple_values(self) -> None:
        """Parse response with multiple register values."""
        # addr=0x10, count=3, values=0xBBAA, 0xDDCC, 0xFFEE
        payload = bytes([0x10, 3, 0xAA, 0xBB, 0xCC, 0xDD, 0xEE, 0xFF])
        result = parse_register_info_response(payload)

        assert len(result) == 3
        assert result[0] == (0x10, 0xBBAA)
        assert result[1] == (0x11, 0xDDCC)
        assert result[2] == (0x12, 0xFFEE)

    def test_parse_register_info_max_count(self) -> None:
        """Parse response with maximum count (16 registers)."""
        # Build payload with 16 register values
        payload_data = [0x00, 16]  # addr=0x00, count=16
        for i in range(16):
            # Each value is i*0x0101 (e.g., 0x0000, 0x0101, 0x0202, ...)
            val = i * 0x0101
            payload_data.extend([val & 0xFF, (val >> 8) & 0xFF])

        payload = bytes(payload_data)
        result = parse_register_info_response(payload)

        assert len(result) == 16
        for i in range(16):
            assert result[i] == (i, i * 0x0101)

    def test_parse_register_info_zero_values(self) -> None:
        """Parse response with all zero values."""
        # addr=0x20, count=4, all values=0x0000
        payload = bytes([0x20, 4, 0, 0, 0, 0, 0, 0, 0, 0])
        result = parse_register_info_response(payload)

        assert len(result) == 4
        for i in range(4):
            assert result[i] == (0x20 + i, 0x0000)

    def test_parse_register_info_max_values(self) -> None:
        """Parse response with maximum values (0xFFFF)."""
        # addr=0x7F, count=1, value=0xFFFF
        payload = bytes([0x7F, 1, 0xFF, 0xFF])
        result = parse_register_info_response(payload)

        assert len(result) == 1
        assert result[0] == (0x7F, 0xFFFF)

    def test_parse_register_info_incremental_addresses(self) -> None:
        """Verify addresses increment correctly."""
        # addr=0x30, count=5
        payload = bytes([0x30, 5, 0x01, 0x00, 0x02, 0x00, 0x03, 0x00, 0x04, 0x00, 0x05, 0x00])
        result = parse_register_info_response(payload)

        assert len(result) == 5
        assert result[0][0] == 0x30
        assert result[1][0] == 0x31
        assert result[2][0] == 0x32
        assert result[3][0] == 0x33
        assert result[4][0] == 0x34

    def test_parse_register_info_empty_payload(self) -> None:
        """Parse empty payload returns empty list."""
        result = parse_register_info_response(b"")
        assert result == []

    def test_parse_register_info_too_short_header(self) -> None:
        """Parse payload with incomplete header returns empty list."""
        # Only 1 byte (need at least 2)
        result = parse_register_info_response(bytes([0x38]))
        assert result == []

    def test_parse_register_info_truncated_values(self) -> None:
        """Parse truncated response returns partial results."""
        # addr=0x38, count=3, but only 2 complete values provided
        payload = bytes([0x38, 3, 0x34, 0x12, 0x78, 0x56])
        result = parse_register_info_response(payload)

        # Should return 2 values even though count says 3
        assert len(result) == 2
        assert result[0] == (0x38, 0x1234)
        assert result[1] == (0x39, 0x5678)

    def test_parse_register_info_single_byte_truncated(self) -> None:
        """Parse response with only one byte of value data."""
        # addr=0x38, count=2, but only 1 byte of value data
        payload = bytes([0x38, 2, 0x34])
        result = parse_register_info_response(payload)

        # Should return 0 values (can't make a complete 16-bit value)
        assert len(result) == 0

    def test_parse_register_info_various_addresses(self) -> None:
        """Parse responses from various register addresses."""
        test_cases = [
            (0x00, 0x0001),
            (0x10, 0x1010),
            (0x38, 0x3838),
            (0x67, 0x6767),
            (0x7F, 0x7F7F),
        ]

        for addr, val in test_cases:
            payload = bytes([addr, 1, val & 0xFF, (val >> 8) & 0xFF])
            result = parse_register_info_response(payload)
            assert len(result) == 1
            assert result[0] == (addr, val)

    def test_parse_register_info_little_endian(self) -> None:
        """Verify values are parsed as little-endian."""
        # Value should be 0x1234 (lo=0x34, hi=0x12), not 0x3412
        payload = bytes([0x00, 1, 0x34, 0x12])
        result = parse_register_info_response(payload)

        assert result[0] == (0x00, 0x1234)

        # Another test with different values
        payload = bytes([0x00, 1, 0xAB, 0xCD])
        result = parse_register_info_response(payload)

        assert result[0] == (0x00, 0xCDAB)


class TestRegisterConstants:
    """Test register constant definitions."""

    def test_register_limits(self) -> None:
        """Verify register limit constants."""
        assert REGISTER_ADDR_MIN == 0x00
        assert REGISTER_ADDR_MAX == 0x7F
        assert REGISTER_VALUE_MIN == 0x0000
        assert REGISTER_VALUE_MAX == 0xFFFF
        assert REGISTER_READ_COUNT_MIN == 1
        assert REGISTER_READ_COUNT_MAX == 16

    def test_bk4819_register_addresses_valid(self) -> None:
        """Verify all BK4819Registers constants are in valid range."""
        registers = [
            BK4819Registers.FREQ_LOW,
            BK4819Registers.FREQ_HIGH,
            BK4819Registers.BAND_SELECT,
            BK4819Registers.MODULATION,
            BK4819Registers.BANDWIDTH,
            BK4819Registers.TX_POWER,
            BK4819Registers.TX_ENABLE,
            BK4819Registers.MIC_GAIN,
            BK4819Registers.AF_CONTROL,
            BK4819Registers.AGC_0,
            BK4819Registers.AGC_1,
            BK4819Registers.AGC_2,
            BK4819Registers.AGC_3,
            BK4819Registers.RSSI,
        ]

        for reg_addr in registers:
            assert REGISTER_ADDR_MIN <= reg_addr <= REGISTER_ADDR_MAX

    def test_bk4819_register_addresses_unique(self) -> None:
        """Verify BK4819Registers constants are unique."""
        registers = [
            BK4819Registers.FREQ_LOW,
            BK4819Registers.FREQ_HIGH,
            BK4819Registers.BAND_SELECT,
            BK4819Registers.MODULATION,
            BK4819Registers.BANDWIDTH,
            BK4819Registers.TX_POWER,
            BK4819Registers.TX_ENABLE,
            BK4819Registers.MIC_GAIN,
            BK4819Registers.AF_CONTROL,
            BK4819Registers.AGC_0,
            BK4819Registers.AGC_1,
            BK4819Registers.AGC_2,
            BK4819Registers.AGC_3,
            BK4819Registers.RSSI,
        ]

        # All addresses should be unique
        assert len(registers) == len(set(registers))

    def test_bk4819_agc_registers_consecutive(self) -> None:
        """Verify AGC registers are consecutive."""
        assert BK4819Registers.AGC_1 == BK4819Registers.AGC_0 + 1
        assert BK4819Registers.AGC_2 == BK4819Registers.AGC_1 + 1
        assert BK4819Registers.AGC_3 == BK4819Registers.AGC_2 + 1


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_write_then_read_roundtrip(self) -> None:
        """Test write and read commands for same register."""
        reg_addr = 0x38
        value = 0x1234

        # Build write command
        write_cmd_id, write_payload = build_write_registers(reg_addr, value)
        assert write_cmd_id == CMD_WRITE_REGISTERS

        # Build read command
        read_cmd_id, read_payload = build_read_registers(reg_addr)
        assert read_cmd_id == CMD_READ_REGISTERS

        # Simulate response
        response_payload = bytes([reg_addr, 1, value & 0xFF, (value >> 8) & 0xFF])
        result = parse_register_info_response(response_payload)

        assert len(result) == 1
        assert result[0] == (reg_addr, value)

    def test_all_boundary_addresses(self) -> None:
        """Test all boundary register addresses."""
        # Test boundaries: 0x00, 0x7F
        for addr in [REGISTER_ADDR_MIN, REGISTER_ADDR_MAX]:
            # Write
            cmd_id, _ = build_write_registers(addr, 0x0000)
            assert cmd_id == CMD_WRITE_REGISTERS

            # Read
            cmd_id, _ = build_read_registers(addr)
            assert cmd_id == CMD_READ_REGISTERS

    def test_all_boundary_values(self) -> None:
        """Test all boundary values."""
        # Test boundaries: 0x0000, 0xFFFF
        for value in [REGISTER_VALUE_MIN, REGISTER_VALUE_MAX]:
            cmd_id, payload = build_write_registers(0x38, value)
            assert cmd_id == CMD_WRITE_REGISTERS

            # Verify value in payload (QuanshengDock format: count + addr + value)
            _, _, payload_value = struct.unpack("<HHH", payload)
            assert payload_value == value

    def test_read_all_registers(self) -> None:
        """Test reading all valid registers in chunks."""
        # Read all 128 registers (0x00-0x7F) in chunks of 16
        for start_addr in range(0x00, 0x80, 16):
            if start_addr + 16 <= 0x80:
                cmd_id, _ = build_read_registers(start_addr, count=16)
                assert cmd_id == CMD_READ_REGISTERS
