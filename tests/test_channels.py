"""
Tests for channel reading and management.

This test suite provides comprehensive coverage of:
- Reading EEPROM chunks synchronously
- Reading all channels from EEPROM
- Progress callback handling
- Filtering valid channels
- Error handling for EEPROM read failures
"""

import struct
from unittest.mock import MagicMock, Mock, call

import pytest
import serial

from quanshnoop.radio.channels import (
    EEPROM_VFO_STATE_OFFSET,
    EEPROM_VFO_STATE_SIZE,
    VFO_A_CHANNEL_BYTE,
    VFO_B_CHANNEL_BYTE,
    VFOState,
    get_valid_channels,
    read_channel_frequency_sync,
    read_channels_sync,
    read_current_vfo_state_sync,
    read_eeprom_chunk_sync,
)
from quanshnoop.radio.commands import (
    CMD_READ_EEPROM_REPLY,
    EEPROM_CHANNEL_ATTR_OFFSET,
    EEPROM_CHANNEL_ATTR_SIZE,
    EEPROM_CHANNEL_DATA_OFFSET,
    EEPROM_CHANNEL_DATA_SIZE,
    EEPROM_CHANNEL_NAME_OFFSET,
    EEPROM_CHANNEL_NAME_SIZE,
    EEPROM_MAX_READ_SIZE,
    Channel,
)
from quanshnoop.radio.protocol import PacketParser


class TestReadEepromChunkSync:
    """Test synchronous EEPROM chunk reading."""

    def test_read_eeprom_chunk_success(self) -> None:
        """Read EEPROM chunk successfully."""
        mock_serial = MagicMock(spec=serial.Serial)
        parser = PacketParser(validate_crc=False)

        # Build a mock response packet
        offset = 100
        data = b"\xde\xad\xbe\xef"

        # Create response payload: offset(2) + size(2) + data
        response_payload = struct.pack("<HH", offset, len(data)) + data

        # Mock serial.read to return a complete response packet
        # We'll feed it directly to the parser
        mock_serial.read.return_value = b""  # Will be set in test

        # Parse response through parser to get proper packet
        from quanshnoop.radio.protocol import build_packet

        response_packet = build_packet(CMD_READ_EEPROM_REPLY, response_payload)

        # Setup mock to return the response packet
        mock_serial.read.return_value = response_packet

        result = read_eeprom_chunk_sync(mock_serial, parser, offset, len(data))

        assert result == data
        assert mock_serial.reset_input_buffer.called
        assert mock_serial.write.called
        assert mock_serial.flush.called

    def test_read_eeprom_chunk_timeout(self) -> None:
        """Read EEPROM chunk times out."""
        mock_serial = MagicMock(spec=serial.Serial)
        parser = PacketParser(validate_crc=False)

        # Mock serial.read to return empty (timeout)
        mock_serial.read.return_value = b""

        result = read_eeprom_chunk_sync(mock_serial, parser, 0, 16, timeout=0.1)

        assert result is None

    def test_read_eeprom_chunk_wrong_offset(self) -> None:
        """Read EEPROM chunk returns wrong offset."""
        mock_serial = MagicMock(spec=serial.Serial)
        parser = PacketParser(validate_crc=False)

        # Build response with wrong offset
        wrong_offset = 999
        data = b"\xaa\xbb\xcc\xdd"
        response_payload = struct.pack("<HH", wrong_offset, len(data)) + data

        from quanshnoop.radio.protocol import build_packet

        response_packet = build_packet(CMD_READ_EEPROM_REPLY, response_payload)

        mock_serial.read.return_value = response_packet

        # Request different offset
        result = read_eeprom_chunk_sync(mock_serial, parser, 100, len(data), timeout=0.1)

        # Should return None because offset doesn't match
        assert result is None

    def test_read_eeprom_chunk_max_size(self) -> None:
        """Read EEPROM chunk with maximum size."""
        mock_serial = MagicMock(spec=serial.Serial)
        parser = PacketParser(validate_crc=False)

        offset = 0
        data = bytes(range(128))  # Max size
        response_payload = struct.pack("<HH", offset, len(data)) + data

        from quanshnoop.radio.protocol import build_packet

        response_packet = build_packet(CMD_READ_EEPROM_REPLY, response_payload)

        mock_serial.read.return_value = response_packet

        result = read_eeprom_chunk_sync(mock_serial, parser, offset, 128)

        assert result == data


class TestReadChannelsSync:
    """Test synchronous channel reading from EEPROM."""

    def test_read_channels_sync_success(self) -> None:
        """Read all channels successfully."""
        mock_serial = MagicMock(spec=serial.Serial)

        # Create mock data for 200 channels
        # Channel data: 16 bytes × 200 = 3200 bytes
        # Channel attrs: 1 byte × 200 = 200 bytes
        # Channel names: 16 bytes × 200 = 3200 bytes

        # Create test data with a few valid channels
        data_bytes = bytearray(EEPROM_CHANNEL_DATA_SIZE)
        attr_bytes = bytearray(EEPROM_CHANNEL_ATTR_SIZE)
        name_bytes = bytearray(EEPROM_CHANNEL_NAME_SIZE)

        # Set up channel 0 as valid (146.520 MHz simplex)
        rx_freq_units = 14_652_000  # 146.52 MHz in 10Hz units
        data_bytes[0:4] = struct.pack("<I", rx_freq_units)
        attr_bytes[0] = 3  # Band 3 (VHF)
        name_bytes[0:7] = b"SIMPLEX"

        # Set up channel 1 as valid
        rx_freq_units = 14_694_000  # 146.94 MHz
        data_bytes[16:20] = struct.pack("<I", rx_freq_units)
        attr_bytes[1] = 3
        name_bytes[16:23] = b"REPEATER"

        # Track which chunk is being requested
        chunk_index = [0]

        def mock_read_side_effect(size: int) -> bytes:
            """Return response based on what was written."""
            # Get the write call to see what was requested
            if mock_serial.write.call_count == 0:
                return b""

            # Parse the request from the last write call
            written_data = mock_serial.write.call_args_list[-1][0][0]

            # Simple mock: return appropriate data chunk
            idx = chunk_index[0]
            chunk_index[0] += 1

            # Determine which section based on call count
            total_chunks = (
                (EEPROM_CHANNEL_DATA_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE
                + (EEPROM_CHANNEL_ATTR_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE
                + (EEPROM_CHANNEL_NAME_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE
            )

            # For simplicity, we'll return chunks based on index
            if idx < (EEPROM_CHANNEL_DATA_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE:
                # Data section
                offset = idx * EEPROM_MAX_READ_SIZE
                chunk_size = min(EEPROM_MAX_READ_SIZE, EEPROM_CHANNEL_DATA_SIZE - offset)
                chunk_data = bytes(data_bytes[offset : offset + chunk_size])
                response_offset = EEPROM_CHANNEL_DATA_OFFSET + offset
            elif (
                idx
                < (EEPROM_CHANNEL_DATA_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE
                + (EEPROM_CHANNEL_ATTR_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE
            ):
                # Attr section
                data_chunks = (
                    EEPROM_CHANNEL_DATA_SIZE + EEPROM_MAX_READ_SIZE - 1
                ) // EEPROM_MAX_READ_SIZE
                attr_idx = idx - data_chunks
                offset = attr_idx * EEPROM_MAX_READ_SIZE
                chunk_size = min(EEPROM_MAX_READ_SIZE, EEPROM_CHANNEL_ATTR_SIZE - offset)
                chunk_data = bytes(attr_bytes[offset : offset + chunk_size])
                response_offset = EEPROM_CHANNEL_ATTR_OFFSET + offset
            else:
                # Name section
                data_chunks = (
                    EEPROM_CHANNEL_DATA_SIZE + EEPROM_MAX_READ_SIZE - 1
                ) // EEPROM_MAX_READ_SIZE
                attr_chunks = (
                    EEPROM_CHANNEL_ATTR_SIZE + EEPROM_MAX_READ_SIZE - 1
                ) // EEPROM_MAX_READ_SIZE
                name_idx = idx - data_chunks - attr_chunks
                offset = name_idx * EEPROM_MAX_READ_SIZE
                chunk_size = min(EEPROM_MAX_READ_SIZE, EEPROM_CHANNEL_NAME_SIZE - offset)
                chunk_data = bytes(name_bytes[offset : offset + chunk_size])
                response_offset = EEPROM_CHANNEL_NAME_OFFSET + offset

            # Build response packet
            response_payload = struct.pack("<HH", response_offset, len(chunk_data)) + chunk_data
            from quanshnoop.radio.protocol import build_packet

            return build_packet(CMD_READ_EEPROM_REPLY, response_payload)

        mock_serial.read.side_effect = mock_read_side_effect

        channels = read_channels_sync(mock_serial)

        assert len(channels) == 200

        # Check that channel 0 was parsed correctly
        assert channels[0].is_valid
        assert channels[0].rx_frequency_hz == 146_520_000
        assert channels[0].name == "SIMPLEX"

        # Check that channel 1 was parsed correctly
        assert channels[1].is_valid
        assert channels[1].rx_frequency_hz == 146_940_000
        assert channels[1].name == "REPEATER"

    def test_read_channels_sync_with_progress_callback(self) -> None:
        """Read channels with progress callback."""
        mock_serial = MagicMock(spec=serial.Serial)
        progress_callback = MagicMock()

        # Create minimal test data
        data_bytes = bytearray(EEPROM_CHANNEL_DATA_SIZE)
        attr_bytes = bytearray(EEPROM_CHANNEL_ATTR_SIZE)
        name_bytes = bytearray(EEPROM_CHANNEL_NAME_SIZE)

        chunk_index = [0]

        def mock_read_side_effect(size: int) -> bytes:
            idx = chunk_index[0]
            chunk_index[0] += 1

            if idx < (EEPROM_CHANNEL_DATA_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE:
                offset = idx * EEPROM_MAX_READ_SIZE
                chunk_size = min(EEPROM_MAX_READ_SIZE, EEPROM_CHANNEL_DATA_SIZE - offset)
                chunk_data = bytes(data_bytes[offset : offset + chunk_size])
                response_offset = EEPROM_CHANNEL_DATA_OFFSET + offset
            elif (
                idx
                < (EEPROM_CHANNEL_DATA_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE
                + (EEPROM_CHANNEL_ATTR_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE
            ):
                data_chunks = (
                    EEPROM_CHANNEL_DATA_SIZE + EEPROM_MAX_READ_SIZE - 1
                ) // EEPROM_MAX_READ_SIZE
                attr_idx = idx - data_chunks
                offset = attr_idx * EEPROM_MAX_READ_SIZE
                chunk_size = min(EEPROM_MAX_READ_SIZE, EEPROM_CHANNEL_ATTR_SIZE - offset)
                chunk_data = bytes(attr_bytes[offset : offset + chunk_size])
                response_offset = EEPROM_CHANNEL_ATTR_OFFSET + offset
            else:
                data_chunks = (
                    EEPROM_CHANNEL_DATA_SIZE + EEPROM_MAX_READ_SIZE - 1
                ) // EEPROM_MAX_READ_SIZE
                attr_chunks = (
                    EEPROM_CHANNEL_ATTR_SIZE + EEPROM_MAX_READ_SIZE - 1
                ) // EEPROM_MAX_READ_SIZE
                name_idx = idx - data_chunks - attr_chunks
                offset = name_idx * EEPROM_MAX_READ_SIZE
                chunk_size = min(EEPROM_MAX_READ_SIZE, EEPROM_CHANNEL_NAME_SIZE - offset)
                chunk_data = bytes(name_bytes[offset : offset + chunk_size])
                response_offset = EEPROM_CHANNEL_NAME_OFFSET + offset

            response_payload = struct.pack("<HH", response_offset, len(chunk_data)) + chunk_data
            from quanshnoop.radio.protocol import build_packet

            return build_packet(CMD_READ_EEPROM_REPLY, response_payload)

        mock_serial.read.side_effect = mock_read_side_effect

        channels = read_channels_sync(mock_serial, progress_callback=progress_callback)

        assert len(channels) == 200
        # Progress callback should have been called for each chunk
        assert progress_callback.call_count > 0

    def test_read_channels_sync_eeprom_failure(self) -> None:
        """Read channels fails when EEPROM read fails."""
        mock_serial = MagicMock(spec=serial.Serial)

        # Mock serial.read to always timeout (return empty)
        mock_serial.read.return_value = b""

        with pytest.raises(RuntimeError, match="Failed to read EEPROM"):
            read_channels_sync(mock_serial, timeout_per_read=0.1)


class TestGetValidChannels:
    """Test filtering of valid channels."""

    def test_get_valid_channels_empty_list(self) -> None:
        """Filter empty list returns empty."""
        result = get_valid_channels([])
        assert result == []

    def test_get_valid_channels_all_invalid(self) -> None:
        """Filter all invalid channels."""
        channels = [
            Channel(number=0, rx_frequency_hz=0, band=15),
            Channel(number=1, rx_frequency_hz=0, band=15),
            Channel(number=2, rx_frequency_hz=0, band=15),
        ]
        result = get_valid_channels(channels)
        assert result == []

    def test_get_valid_channels_all_valid(self) -> None:
        """Filter all valid channels."""
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, band=3),
            Channel(number=1, rx_frequency_hz=146_940_000, band=3),
            Channel(number=2, rx_frequency_hz=147_000_000, band=3),
        ]
        result = get_valid_channels(channels)
        assert len(result) == 3
        assert result == channels

    def test_get_valid_channels_mixed(self) -> None:
        """Filter mixed valid and invalid channels."""
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, band=3),  # Valid
            Channel(number=1, rx_frequency_hz=0, band=15),  # Invalid
            Channel(number=2, rx_frequency_hz=146_940_000, band=3),  # Valid
            Channel(number=3, rx_frequency_hz=0, band=15),  # Invalid
            Channel(number=4, rx_frequency_hz=147_000_000, band=3),  # Valid
        ]
        result = get_valid_channels(channels)
        assert len(result) == 3
        assert result[0].number == 0
        assert result[1].number == 2
        assert result[2].number == 4

    def test_get_valid_channels_preserves_order(self) -> None:
        """Filter preserves channel order."""
        channels = [
            Channel(number=5, rx_frequency_hz=146_520_000, band=3),
            Channel(number=10, rx_frequency_hz=146_940_000, band=3),
            Channel(number=15, rx_frequency_hz=147_000_000, band=3),
        ]
        result = get_valid_channels(channels)
        assert [ch.number for ch in result] == [5, 10, 15]

    def test_get_valid_channels_with_names(self) -> None:
        """Filter valid channels with names."""
        channels = [
            Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX", band=3),
            Channel(number=1, rx_frequency_hz=0, name="", band=15),
            Channel(number=2, rx_frequency_hz=146_940_000, name="REPEATER", band=3),
        ]
        result = get_valid_channels(channels)
        assert len(result) == 2
        assert result[0].name == "SIMPLEX"
        assert result[1].name == "REPEATER"


class TestVFOState:
    """Test VFO state dataclass."""

    def test_vfo_state_creation(self) -> None:
        """Create VFOState with all fields."""
        state = VFOState(
            vfo_a_channel=96,
            vfo_b_channel=109,
            vfo_a_freq_mhz=444.700,
            vfo_b_freq_mhz=447.325,
        )
        assert state.vfo_a_channel == 96
        assert state.vfo_b_channel == 109
        assert state.vfo_a_freq_mhz == 444.700
        assert state.vfo_b_freq_mhz == 447.325

    def test_vfo_state_with_none_freq(self) -> None:
        """Create VFOState with None frequencies."""
        state = VFOState(
            vfo_a_channel=0,
            vfo_b_channel=1,
            vfo_a_freq_mhz=None,
            vfo_b_freq_mhz=None,
        )
        assert state.vfo_a_freq_mhz is None
        assert state.vfo_b_freq_mhz is None


class TestReadChannelFrequencySync:
    """Test reading a single channel frequency from EEPROM."""

    def test_read_channel_frequency_success(self) -> None:
        """Read channel frequency successfully."""
        mock_serial = MagicMock(spec=serial.Serial)
        parser = PacketParser(validate_crc=False)

        # Channel 0 at offset 0, frequency 146.520 MHz
        channel_num = 0
        freq_10hz = 14_652_000  # 146.52 MHz in 10Hz units
        freq_data = struct.pack("<I", freq_10hz)

        # Build response for offset 0
        response_payload = struct.pack("<HH", 0, 4) + freq_data

        from quanshnoop.radio.protocol import build_packet

        response_packet = build_packet(CMD_READ_EEPROM_REPLY, response_payload)
        mock_serial.read.return_value = response_packet

        result = read_channel_frequency_sync(mock_serial, parser, channel_num)

        assert result is not None
        assert abs(result - 146.52) < 0.0001

    def test_read_channel_frequency_empty_channel(self) -> None:
        """Read channel frequency returns None for empty channel."""
        mock_serial = MagicMock(spec=serial.Serial)
        parser = PacketParser(validate_crc=False)

        # Empty channel (frequency = 0)
        freq_data = struct.pack("<I", 0)
        response_payload = struct.pack("<HH", 0, 4) + freq_data

        from quanshnoop.radio.protocol import build_packet

        response_packet = build_packet(CMD_READ_EEPROM_REPLY, response_payload)
        mock_serial.read.return_value = response_packet

        result = read_channel_frequency_sync(mock_serial, parser, 0)

        assert result is None

    def test_read_channel_frequency_invalid_channel_number(self) -> None:
        """Read channel frequency with invalid channel number."""
        mock_serial = MagicMock(spec=serial.Serial)
        parser = PacketParser(validate_crc=False)

        # Channel 200 is out of range (valid: 0-199)
        result = read_channel_frequency_sync(mock_serial, parser, 200)

        assert result is None
        # Should not even try to read from serial
        assert not mock_serial.write.called

    def test_read_channel_frequency_timeout(self) -> None:
        """Read channel frequency times out."""
        mock_serial = MagicMock(spec=serial.Serial)
        parser = PacketParser(validate_crc=False)

        mock_serial.read.return_value = b""

        result = read_channel_frequency_sync(mock_serial, parser, 0, timeout=0.1)

        assert result is None


class TestReadCurrentVfoStateSync:
    """Test reading current VFO state from EEPROM."""

    def test_read_vfo_state_success(self) -> None:
        """Read VFO state successfully."""
        mock_serial = MagicMock(spec=serial.Serial)

        # VFO state: A=channel 96, B=channel 109
        vfo_state_data = bytearray(8)
        vfo_state_data[VFO_A_CHANNEL_BYTE] = 96
        vfo_state_data[VFO_B_CHANNEL_BYTE] = 109

        # Channel 96 frequency: 444.700 MHz
        ch96_freq_10hz = 44_470_000  # 444.70 MHz in 10Hz units
        ch96_freq_data = struct.pack("<I", ch96_freq_10hz)

        # Channel 109 frequency: 447.325 MHz
        ch109_freq_10hz = 44_732_500  # 447.325 MHz in 10Hz units
        ch109_freq_data = struct.pack("<I", ch109_freq_10hz)

        read_call_count = [0]

        def mock_read_side_effect(size: int) -> bytes:
            from quanshnoop.radio.protocol import build_packet

            idx = read_call_count[0]
            read_call_count[0] += 1

            if idx == 0:
                # VFO state read at 0x0E80
                response_payload = struct.pack(
                    "<HH", EEPROM_VFO_STATE_OFFSET, EEPROM_VFO_STATE_SIZE
                ) + bytes(vfo_state_data)
                return build_packet(CMD_READ_EEPROM_REPLY, response_payload)
            elif idx == 1:
                # Channel 96 frequency read (offset = 96 * 16 = 1536)
                response_payload = struct.pack("<HH", 96 * 16, 4) + ch96_freq_data
                return build_packet(CMD_READ_EEPROM_REPLY, response_payload)
            elif idx == 2:
                # Channel 109 frequency read (offset = 109 * 16 = 1744)
                response_payload = struct.pack("<HH", 109 * 16, 4) + ch109_freq_data
                return build_packet(CMD_READ_EEPROM_REPLY, response_payload)
            else:
                return b""

        mock_serial.read.side_effect = mock_read_side_effect

        result = read_current_vfo_state_sync(mock_serial)

        assert result is not None
        assert result.vfo_a_channel == 96
        assert result.vfo_b_channel == 109
        assert result.vfo_a_freq_mhz is not None
        assert abs(result.vfo_a_freq_mhz - 444.70) < 0.0001
        assert result.vfo_b_freq_mhz is not None
        assert abs(result.vfo_b_freq_mhz - 447.325) < 0.0001

    def test_read_vfo_state_vfo_state_timeout(self) -> None:
        """Read VFO state fails if VFO state read times out."""
        mock_serial = MagicMock(spec=serial.Serial)
        mock_serial.read.return_value = b""

        result = read_current_vfo_state_sync(mock_serial, timeout_per_read=0.1)

        assert result is None

    def test_read_vfo_state_empty_channels(self) -> None:
        """Read VFO state with empty channels returns None frequencies."""
        mock_serial = MagicMock(spec=serial.Serial)

        # VFO state: A=channel 0, B=channel 1
        vfo_state_data = bytearray(8)
        vfo_state_data[VFO_A_CHANNEL_BYTE] = 0
        vfo_state_data[VFO_B_CHANNEL_BYTE] = 1

        # Both channels are empty (freq = 0)
        empty_freq_data = struct.pack("<I", 0)

        read_call_count = [0]

        def mock_read_side_effect(size: int) -> bytes:
            from quanshnoop.radio.protocol import build_packet

            idx = read_call_count[0]
            read_call_count[0] += 1

            if idx == 0:
                response_payload = struct.pack(
                    "<HH", EEPROM_VFO_STATE_OFFSET, EEPROM_VFO_STATE_SIZE
                ) + bytes(vfo_state_data)
                return build_packet(CMD_READ_EEPROM_REPLY, response_payload)
            elif idx == 1:
                response_payload = struct.pack("<HH", 0, 4) + empty_freq_data
                return build_packet(CMD_READ_EEPROM_REPLY, response_payload)
            elif idx == 2:
                response_payload = struct.pack("<HH", 16, 4) + empty_freq_data
                return build_packet(CMD_READ_EEPROM_REPLY, response_payload)
            else:
                return b""

        mock_serial.read.side_effect = mock_read_side_effect

        result = read_current_vfo_state_sync(mock_serial)

        assert result is not None
        assert result.vfo_a_channel == 0
        assert result.vfo_b_channel == 1
        assert result.vfo_a_freq_mhz is None
        assert result.vfo_b_freq_mhz is None
