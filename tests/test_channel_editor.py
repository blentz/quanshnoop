"""
Tests for EEPROM write commands and channel editor.

This test suite provides comprehensive coverage of:
- EEPROM write command building
- Channel data serialization (build_channel_data)
- Channel attribute serialization (build_channel_attr)
- Channel name serialization (build_channel_name)
- ChannelEditor functionality
- Roundtrip serialization/deserialization
"""

import struct
from unittest.mock import MagicMock, patch

import pytest
import serial

from quanshnoop.radio.channel_editor import ChannelEditor
from quanshnoop.radio.commands import (
    CMD_WRITE_EEPROM,
    EEPROM_CHANNEL_ATTR_OFFSET,
    EEPROM_CHANNEL_DATA_OFFSET,
    EEPROM_CHANNEL_NAME_OFFSET,
    Channel,
    build_channel_attr,
    build_channel_data,
    build_channel_name,
    build_write_eeprom,
    parse_channel,
)


class TestBuildWriteEeprom:
    """Test EEPROM write command building."""

    def test_build_write_eeprom_basic(self) -> None:
        """Build basic EEPROM write command."""
        cmd_id, payload = build_write_eeprom(0, b"\xde\xad\xbe\xef")

        assert cmd_id == CMD_WRITE_EEPROM
        # Payload: offset(2) + size(2) + data(4) + timestamp(4) = 12 bytes
        assert len(payload) == 12

        # Verify structure
        offset = struct.unpack("<H", payload[0:2])[0]
        size = struct.unpack("<H", payload[2:4])[0]
        data = payload[4:8]
        timestamp = struct.unpack("<I", payload[8:12])[0]

        assert offset == 0
        assert size == 4
        assert data == b"\xde\xad\xbe\xef"
        assert timestamp == 0

    def test_build_write_eeprom_with_offset(self) -> None:
        """Build write command with non-zero offset."""
        cmd_id, payload = build_write_eeprom(1234, b"\x01\x02\x03")

        offset = struct.unpack("<H", payload[0:2])[0]
        size = struct.unpack("<H", payload[2:4])[0]

        assert offset == 1234
        assert size == 3

    def test_build_write_eeprom_with_timestamp(self) -> None:
        """Build write command with timestamp."""
        cmd_id, payload = build_write_eeprom(0, b"\xaa", timestamp=1234567890)

        timestamp = struct.unpack("<I", payload[-4:])[0]
        assert timestamp == 1234567890

    def test_build_write_eeprom_max_offset(self) -> None:
        """Build write command with maximum offset."""
        cmd_id, payload = build_write_eeprom(65535, b"\xff")

        offset = struct.unpack("<H", payload[0:2])[0]
        assert offset == 65535

    def test_build_write_eeprom_max_size(self) -> None:
        """Build write command with maximum data size (128 bytes)."""
        data = bytes(range(128))
        cmd_id, payload = build_write_eeprom(0, data)

        size = struct.unpack("<H", payload[2:4])[0]
        assert size == 128
        assert payload[4:132] == data

    def test_build_write_eeprom_single_byte(self) -> None:
        """Build write command with single byte."""
        cmd_id, payload = build_write_eeprom(100, b"\x42")

        size = struct.unpack("<H", payload[2:4])[0]
        assert size == 1
        assert payload[4] == 0x42

    def test_build_write_eeprom_offset_too_low(self) -> None:
        """Negative offset should raise ValueError."""
        with pytest.raises(ValueError, match="offset must be 0-65535"):
            build_write_eeprom(-1, b"\x00")

    def test_build_write_eeprom_offset_too_high(self) -> None:
        """Offset > 65535 should raise ValueError."""
        with pytest.raises(ValueError, match="offset must be 0-65535"):
            build_write_eeprom(65536, b"\x00")

    def test_build_write_eeprom_data_too_short(self) -> None:
        """Empty data should raise ValueError."""
        with pytest.raises(ValueError, match="data length must be 1-128"):
            build_write_eeprom(0, b"")

    def test_build_write_eeprom_data_too_long(self) -> None:
        """Data > 128 bytes should raise ValueError."""
        with pytest.raises(ValueError, match="data length must be 1-128"):
            build_write_eeprom(0, bytes(129))


class TestBuildChannelData:
    """Test channel data serialization."""

    def test_build_channel_data_basic(self) -> None:
        """Build basic channel data block."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000)
        data = build_channel_data(channel)

        assert len(data) == 16

        # Verify RX frequency (10Hz units)
        rx_freq_units = struct.unpack("<I", data[0:4])[0]
        assert rx_freq_units == 14_652_000

    def test_build_channel_data_with_tx_offset(self) -> None:
        """Build channel data with TX offset."""
        channel = Channel(
            number=0,
            rx_frequency_hz=146_940_000,
            tx_offset_hz=600_000,  # +600 kHz
        )
        data = build_channel_data(channel)

        rx_freq_units = struct.unpack("<I", data[0:4])[0]
        tx_offset_units = struct.unpack("<I", data[4:8])[0]

        assert rx_freq_units == 14_694_000
        assert tx_offset_units == 60_000

    def test_build_channel_data_modulation_fm(self) -> None:
        """Build channel data with FM modulation."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, modulation=0)
        data = build_channel_data(channel)

        # Modulation in high nibble of byte 11
        assert (data[11] >> 4) & 0x0F == 0

    def test_build_channel_data_modulation_am(self) -> None:
        """Build channel data with AM modulation."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, modulation=1)
        data = build_channel_data(channel)

        assert (data[11] >> 4) & 0x0F == 1

    def test_build_channel_data_modulation_usb(self) -> None:
        """Build channel data with USB modulation."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, modulation=2)
        data = build_channel_data(channel)

        assert (data[11] >> 4) & 0x0F == 2

    def test_build_channel_data_bandwidth_wide(self) -> None:
        """Build channel data with wide bandwidth."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, bandwidth=0)
        data = build_channel_data(channel)

        # Bandwidth in bit 1 of byte 12
        assert (data[12] >> 1) & 0x01 == 0

    def test_build_channel_data_bandwidth_narrow(self) -> None:
        """Build channel data with narrow bandwidth."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, bandwidth=1)
        data = build_channel_data(channel)

        assert (data[12] >> 1) & 0x01 == 1

    def test_build_channel_data_power_low(self) -> None:
        """Build channel data with low power."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, power=0)
        data = build_channel_data(channel)

        # Power in bits 2-3 of byte 12
        assert (data[12] >> 2) & 0x03 == 0

    def test_build_channel_data_power_mid(self) -> None:
        """Build channel data with mid power."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, power=1)
        data = build_channel_data(channel)

        assert (data[12] >> 2) & 0x03 == 1

    def test_build_channel_data_power_high(self) -> None:
        """Build channel data with high power."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, power=2)
        data = build_channel_data(channel)

        assert (data[12] >> 2) & 0x03 == 2

    def test_build_channel_data_step_index(self) -> None:
        """Build channel data with step index."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, step_index=5)
        data = build_channel_data(channel)

        assert data[14] == 5

    def test_build_channel_data_all_parameters(self) -> None:
        """Build channel data with all parameters set."""
        channel = Channel(
            number=5,
            rx_frequency_hz=146_940_000,
            tx_offset_hz=600_000,
            modulation=1,  # AM
            bandwidth=1,  # Narrow
            power=2,  # High
            step_index=3,
        )
        data = build_channel_data(channel)

        assert len(data) == 16

        # Verify all fields
        rx_freq_units = struct.unpack("<I", data[0:4])[0]
        tx_offset_units = struct.unpack("<I", data[4:8])[0]
        modulation = (data[11] >> 4) & 0x0F
        bandwidth = (data[12] >> 1) & 0x01
        power = (data[12] >> 2) & 0x03
        step_index = data[14]

        assert rx_freq_units == 14_694_000
        assert tx_offset_units == 60_000
        assert modulation == 1
        assert bandwidth == 1
        assert power == 2
        assert step_index == 3


class TestBuildChannelAttr:
    """Test channel attribute serialization."""

    def test_build_channel_attr_basic(self) -> None:
        """Build basic channel attribute."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, band=3)
        attr = build_channel_attr(channel)

        assert attr == 3

    def test_build_channel_attr_band_0(self) -> None:
        """Build channel attribute with band 0."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, band=0)
        attr = build_channel_attr(channel)

        assert attr == 0

    def test_build_channel_attr_band_6(self) -> None:
        """Build channel attribute with band 6 (max valid)."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, band=6)
        attr = build_channel_attr(channel)

        assert attr == 6

    def test_build_channel_attr_band_15_empty(self) -> None:
        """Build channel attribute for empty channel (band 15)."""
        channel = Channel(number=0, rx_frequency_hz=0, band=15)
        attr = build_channel_attr(channel)

        assert attr == 15


class TestBuildChannelName:
    """Test channel name serialization."""

    def test_build_channel_name_basic(self) -> None:
        """Build basic channel name."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX")
        name_data = build_channel_name(channel)

        assert len(name_data) == 16
        assert name_data[:7] == b"SIMPLEX"
        # Remaining bytes should be null
        assert all(b == 0 for b in name_data[7:])

    def test_build_channel_name_empty(self) -> None:
        """Build channel name with empty string."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, name="")
        name_data = build_channel_name(channel)

        assert len(name_data) == 16
        assert all(b == 0 for b in name_data)

    def test_build_channel_name_max_length(self) -> None:
        """Build channel name with 10 characters (max)."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, name="0123456789")
        name_data = build_channel_name(channel)

        assert name_data[:10] == b"0123456789"
        assert all(b == 0 for b in name_data[10:])

    def test_build_channel_name_truncate(self) -> None:
        """Build channel name that exceeds 10 characters (should truncate)."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, name="VERYLONGNAME12345")
        name_data = build_channel_name(channel)

        assert name_data[:10] == b"VERYLONGNA"
        assert all(b == 0 for b in name_data[10:])

    def test_build_channel_name_special_chars(self) -> None:
        """Build channel name with special characters."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, name="CH-01")
        name_data = build_channel_name(channel)

        assert name_data[:5] == b"CH-01"


class TestChannelRoundtrip:
    """Test roundtrip serialization/deserialization."""

    def test_roundtrip_basic_channel(self) -> None:
        """Serialize and deserialize basic channel."""
        original = Channel(number=5, rx_frequency_hz=146_520_000, name="TEST", band=3)

        # Serialize
        data_bytes = build_channel_data(original)
        attr_byte = build_channel_attr(original)
        name_bytes = build_channel_name(original)

        # Deserialize
        parsed = parse_channel(5, data_bytes, attr_byte, name_bytes)

        # Verify
        assert parsed.number == original.number
        assert parsed.rx_frequency_hz == original.rx_frequency_hz
        assert parsed.name == original.name
        assert parsed.band == original.band

    def test_roundtrip_full_channel(self) -> None:
        """Serialize and deserialize channel with all parameters."""
        original = Channel(
            number=10,
            rx_frequency_hz=146_940_000,
            tx_offset_hz=600_000,
            name="REPEATER",
            band=3,
            modulation=0,
            bandwidth=1,
            power=2,
            step_index=5,
        )

        # Serialize
        data_bytes = build_channel_data(original)
        attr_byte = build_channel_attr(original)
        name_bytes = build_channel_name(original)

        # Deserialize
        parsed = parse_channel(10, data_bytes, attr_byte, name_bytes)

        # Verify all fields
        assert parsed.number == original.number
        assert parsed.rx_frequency_hz == original.rx_frequency_hz
        assert parsed.tx_offset_hz == original.tx_offset_hz
        assert parsed.name == original.name
        assert parsed.band == original.band
        assert parsed.modulation == original.modulation
        assert parsed.bandwidth == original.bandwidth
        assert parsed.power == original.power
        assert parsed.step_index == original.step_index

    def test_roundtrip_empty_channel(self) -> None:
        """Serialize and deserialize empty channel."""
        original = Channel(number=0, rx_frequency_hz=0, band=15)

        # Serialize
        data_bytes = build_channel_data(original)
        attr_byte = build_channel_attr(original)
        name_bytes = build_channel_name(original)

        # Deserialize
        parsed = parse_channel(0, data_bytes, attr_byte, name_bytes)

        # Verify
        assert parsed.is_valid is False
        assert parsed.band == 15

    def test_roundtrip_multiple_channels(self) -> None:
        """Serialize and deserialize multiple channels."""
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="CH1", band=3),
            Channel(number=1, rx_frequency_hz=146_940_000, name="CH2", band=3),
            Channel(number=2, rx_frequency_hz=147_000_000, name="CH3", band=3),
        ]

        for original in channels:
            data_bytes = build_channel_data(original)
            attr_byte = build_channel_attr(original)
            name_bytes = build_channel_name(original)

            parsed = parse_channel(original.number, data_bytes, attr_byte, name_bytes)

            assert parsed.rx_frequency_hz == original.rx_frequency_hz
            assert parsed.name == original.name


class TestChannelEditor:
    """Test ChannelEditor class."""

    def test_channel_editor_init(self) -> None:
        """Initialize ChannelEditor."""
        mock_serial = MagicMock(spec=serial.Serial)
        editor = ChannelEditor(mock_serial)

        assert editor.serial == mock_serial
        assert editor.parser is not None

    def test_write_channel_basic(self) -> None:
        """Write basic channel to EEPROM."""
        mock_serial = MagicMock(spec=serial.Serial)
        editor = ChannelEditor(mock_serial)

        channel = Channel(number=0, rx_frequency_hz=146_520_000, name="TEST")

        # Write channel (no verification)
        editor.write_channel(channel, verify=False)

        # Should have 3 write calls (data, attr, name)
        assert mock_serial.write.call_count == 3
        assert mock_serial.flush.call_count == 3

    def test_write_channel_offset_calculation(self) -> None:
        """Verify EEPROM offset calculation for channel 5."""
        mock_serial = MagicMock(spec=serial.Serial)
        editor = ChannelEditor(mock_serial)

        channel = Channel(number=5, rx_frequency_hz=146_520_000, name="TEST")

        # Expected offsets for channel 5
        expected_data_offset = EEPROM_CHANNEL_DATA_OFFSET + (5 * 16)  # 80
        expected_attr_offset = EEPROM_CHANNEL_ATTR_OFFSET + 5  # 3429
        expected_name_offset = EEPROM_CHANNEL_NAME_OFFSET + (5 * 16)  # 4000

        # Capture write calls
        with patch("quanshnoop.radio.channel_editor.build_packet") as mock_build:
            editor.write_channel(channel, verify=False)

            # Check the offsets used in write commands
            # First call should be for data at offset 80
            first_payload = mock_build.call_args_list[0][0][1]
            data_offset = struct.unpack("<H", first_payload[0:2])[0]
            assert data_offset == expected_data_offset

            # Second call should be for attr at offset 3429
            second_payload = mock_build.call_args_list[1][0][1]
            attr_offset = struct.unpack("<H", second_payload[0:2])[0]
            assert attr_offset == expected_attr_offset

            # Third call should be for name at offset 4000
            third_payload = mock_build.call_args_list[2][0][1]
            name_offset = struct.unpack("<H", third_payload[0:2])[0]
            assert name_offset == expected_name_offset

    def test_write_channel_invalid_number_negative(self) -> None:
        """Write channel with negative number should raise ValueError."""
        mock_serial = MagicMock(spec=serial.Serial)
        editor = ChannelEditor(mock_serial)

        channel = Channel(number=-1, rx_frequency_hz=146_520_000)

        with pytest.raises(ValueError, match="Channel number must be 0-199"):
            editor.write_channel(channel)

    def test_write_channel_invalid_number_too_high(self) -> None:
        """Write channel with number >= 200 should raise ValueError."""
        mock_serial = MagicMock(spec=serial.Serial)
        editor = ChannelEditor(mock_serial)

        channel = Channel(number=200, rx_frequency_hz=146_520_000)

        with pytest.raises(ValueError, match="Channel number must be 0-199"):
            editor.write_channel(channel)

    def test_write_channels_multiple(self) -> None:
        """Write multiple channels."""
        mock_serial = MagicMock(spec=serial.Serial)
        editor = ChannelEditor(mock_serial)

        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="CH1"),
            Channel(number=1, rx_frequency_hz=146_940_000, name="CH2"),
        ]

        editor.write_channels(channels, verify=False)

        # Should have 6 write calls (3 per channel)
        assert mock_serial.write.call_count == 6

    def test_write_channel_with_all_parameters(self) -> None:
        """Write channel with all parameters set."""
        mock_serial = MagicMock(spec=serial.Serial)
        editor = ChannelEditor(mock_serial)

        channel = Channel(
            number=10,
            rx_frequency_hz=146_940_000,
            tx_offset_hz=600_000,
            name="RPT",
            band=3,
            modulation=0,
            bandwidth=1,
            power=2,
            step_index=5,
        )

        editor.write_channel(channel, verify=False)

        # Should succeed with 3 writes
        assert mock_serial.write.call_count == 3


class TestChannelEditorVerification:
    """Test ChannelEditor with verification enabled."""

    def test_write_channel_with_verify_success(self) -> None:
        """Write channel with verification succeeds."""
        from quanshnoop.radio.commands import CMD_WRITE_EEPROM_REPLY
        from quanshnoop.radio.protocol import build_packet

        mock_serial = MagicMock(spec=serial.Serial)
        editor = ChannelEditor(mock_serial)

        # Mock serial.read to return write acknowledgment
        ack_packet = build_packet(CMD_WRITE_EEPROM_REPLY, b"\x00\x00")
        mock_serial.read.return_value = ack_packet

        channel = Channel(number=0, rx_frequency_hz=146_520_000, name="TEST")

        # Should not raise
        editor.write_channel(channel, verify=True, timeout=1.0)

        # Should have 3 write calls and 3 sets of read calls (for verification)
        assert mock_serial.write.call_count == 3

    def test_write_channel_with_verify_timeout(self) -> None:
        """Write channel with verification times out."""
        mock_serial = MagicMock(spec=serial.Serial)
        editor = ChannelEditor(mock_serial)

        # Mock serial.read to return empty (timeout)
        mock_serial.read.return_value = b""

        channel = Channel(number=0, rx_frequency_hz=146_520_000, name="TEST")

        with pytest.raises(RuntimeError, match="EEPROM write timeout"):
            editor.write_channel(channel, verify=True, timeout=0.1)

    def test_write_channels_with_verify(self) -> None:
        """Write multiple channels with verification."""
        from quanshnoop.radio.commands import CMD_WRITE_EEPROM_REPLY
        from quanshnoop.radio.protocol import build_packet

        mock_serial = MagicMock(spec=serial.Serial)
        editor = ChannelEditor(mock_serial)

        # Mock serial.read to return write acknowledgment
        ack_packet = build_packet(CMD_WRITE_EEPROM_REPLY, b"\x00\x00")
        mock_serial.read.return_value = ack_packet

        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="CH1"),
            Channel(number=1, rx_frequency_hz=146_940_000, name="CH2"),
        ]

        # Should not raise
        editor.write_channels(channels, verify=True, timeout=1.0)

        # Should have 6 write calls (3 per channel)
        assert mock_serial.write.call_count == 6


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_channel_data_zero_frequency(self) -> None:
        """Build channel data with zero frequency (empty channel)."""
        channel = Channel(number=0, rx_frequency_hz=0)
        data = build_channel_data(channel)

        rx_freq_units = struct.unpack("<I", data[0:4])[0]
        assert rx_freq_units == 0

    def test_channel_data_max_frequency(self) -> None:
        """Build channel data with maximum frequency."""
        # UV-K5 max frequency is 1300 MHz
        channel = Channel(number=0, rx_frequency_hz=1_300_000_000)
        data = build_channel_data(channel)

        rx_freq_units = struct.unpack("<I", data[0:4])[0]
        assert rx_freq_units == 130_000_000

    def test_channel_name_padding(self) -> None:
        """Verify channel name is properly null-padded."""
        channel = Channel(number=0, rx_frequency_hz=146_520_000, name="A")
        name_data = build_channel_name(channel)

        assert name_data[0] == ord("A")
        assert all(b == 0 for b in name_data[1:])

    def test_write_eeprom_boundary_offsets(self) -> None:
        """Test write command at EEPROM boundaries."""
        # Test at channel data boundary
        cmd_id, payload = build_write_eeprom(EEPROM_CHANNEL_DATA_OFFSET, b"\x00")
        offset = struct.unpack("<H", payload[0:2])[0]
        assert offset == EEPROM_CHANNEL_DATA_OFFSET

        # Test at attribute boundary
        cmd_id, payload = build_write_eeprom(EEPROM_CHANNEL_ATTR_OFFSET, b"\x00")
        offset = struct.unpack("<H", payload[0:2])[0]
        assert offset == EEPROM_CHANNEL_ATTR_OFFSET

        # Test at name boundary
        cmd_id, payload = build_write_eeprom(EEPROM_CHANNEL_NAME_OFFSET, b"\x00")
        offset = struct.unpack("<H", payload[0:2])[0]
        assert offset == EEPROM_CHANNEL_NAME_OFFSET
