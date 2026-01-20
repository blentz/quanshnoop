"""
Tests for UV-K5 radio protocol implementation.

This test suite provides comprehensive coverage of the protocol layer including:
- XOR encryption/decryption round-trips
- CRC-16 XMODEM calculation with known test vectors
- Packet building and parsing
- Stateful packet parser with partial and multiple packets
- Error handling for malformed packets
"""

import pytest

from quanshnoop.radio.protocol import (
    MIN_PACKET_SIZE,
    OVERHEAD_SIZE,
    PACKET_END,
    PACKET_START,
    XOR_KEY,
    PacketParser,
    build_packet,
    crc16_xmodem,
    parse_packet,
    xor_decrypt,
    xor_encrypt,
)


class TestXOREncryption:
    """Test XOR encryption and decryption functions."""

    def test_xor_encrypt_empty(self) -> None:
        """Empty data should return empty result."""
        assert xor_encrypt(b"") == b""

    def test_xor_decrypt_empty(self) -> None:
        """Empty data should return empty result."""
        assert xor_decrypt(b"") == b""

    def test_xor_symmetric(self) -> None:
        """XOR encryption should be symmetric (encrypt == decrypt)."""
        data = b"test data"
        encrypted = xor_encrypt(data)
        decrypted = xor_decrypt(encrypted)
        assert decrypted == data

    def test_xor_roundtrip(self) -> None:
        """Encrypting twice should return original data."""
        data = b"The quick brown fox jumps over the lazy dog"
        encrypted = xor_encrypt(data)
        assert encrypted != data  # Should be different
        decrypted = xor_encrypt(encrypted)
        assert decrypted == data

    def test_xor_key_length(self) -> None:
        """XOR should repeat key for data longer than key."""
        # Test with data exactly one key length
        data1 = b"A" * len(XOR_KEY)
        encrypted1 = xor_encrypt(data1)
        assert len(encrypted1) == len(data1)

        # Test with data longer than key (should repeat)
        data2 = b"A" * (len(XOR_KEY) * 2 + 5)
        encrypted2 = xor_encrypt(data2)
        assert len(encrypted2) == len(data2)

        # Verify key repeats: first 16 bytes should equal second 16 bytes
        assert encrypted2[: len(XOR_KEY)] == encrypted2[len(XOR_KEY) : len(XOR_KEY) * 2]

    def test_xor_single_byte(self) -> None:
        """Test encryption of single byte."""
        data = b"\x42"
        encrypted = xor_encrypt(data)
        assert len(encrypted) == 1
        # First byte should be XORed with first key byte
        assert encrypted[0] == (0x42 ^ XOR_KEY[0])

    def test_xor_known_values(self) -> None:
        """Test with known input/output values."""
        # Using first 3 bytes of key
        data = b"\x00\x00\x00"
        encrypted = xor_encrypt(data)
        # XOR with 0x00 should give key bytes
        assert encrypted == bytes(XOR_KEY[:3])

    def test_xor_binary_data(self) -> None:
        """Test with binary data including null bytes."""
        data = bytes(range(256))
        encrypted = xor_encrypt(data)
        decrypted = xor_decrypt(encrypted)
        assert decrypted == data


class TestCRC16XMODEM:
    """Test CRC-16 XMODEM checksum calculation."""

    def test_crc_empty(self) -> None:
        """CRC of empty data should be 0."""
        assert crc16_xmodem(b"") == 0

    def test_crc_known_vector_123456789(self) -> None:
        """Test with standard CRC-16 XMODEM test vector."""
        # Standard test vector: ASCII "123456789" should have CRC 0x31C3
        assert crc16_xmodem(b"123456789") == 0x31C3

    def test_crc_single_byte(self) -> None:
        """Test CRC of single byte."""
        crc = crc16_xmodem(b"\x00")
        assert crc == 0x0000

        crc = crc16_xmodem(b"\x01")
        assert crc == 0x1021  # After one iteration with bit set

    def test_crc_deterministic(self) -> None:
        """Same input should always produce same CRC."""
        data = b"test data for CRC"
        crc1 = crc16_xmodem(data)
        crc2 = crc16_xmodem(data)
        assert crc1 == crc2

    def test_crc_different_data(self) -> None:
        """Different data should (usually) produce different CRC."""
        crc1 = crc16_xmodem(b"data1")
        crc2 = crc16_xmodem(b"data2")
        assert crc1 != crc2

    def test_crc_range(self) -> None:
        """CRC should always be in valid 16-bit range."""
        test_cases = [
            b"",
            b"\x00",
            b"\xff",
            b"\x00" * 100,
            b"\xff" * 100,
            bytes(range(256)),
        ]
        for data in test_cases:
            crc = crc16_xmodem(data)
            assert 0 <= crc <= 0xFFFF

    def test_crc_sensitivity(self) -> None:
        """CRC should change with single bit flip."""
        data1 = b"test"
        data2 = b"Test"  # Only first bit different
        crc1 = crc16_xmodem(data1)
        crc2 = crc16_xmodem(data2)
        assert crc1 != crc2


class TestBuildPacket:
    """Test packet building function."""

    def test_build_minimal_packet(self) -> None:
        """Build packet with command only (no payload)."""
        packet = build_packet(0x0527, b"")

        # Verify structure
        assert packet[:2] == PACKET_START
        assert packet[-2:] == PACKET_END

        # Verify length field: cmd(2) + prmLen(2) + payload(0) = 4 bytes
        encrypted_length = int.from_bytes(packet[2:4], byteorder="little")
        assert encrypted_length == 4  # cmd(2) + prmLen(2)

    def test_build_with_payload(self) -> None:
        """Build packet with command and payload data."""
        command = 0x051B
        payload = b"\x00\x10\x00\x80"
        packet = build_packet(command, payload)

        # Check markers
        assert packet[:2] == PACKET_START
        assert packet[-2:] == PACKET_END

        # Length should be cmd(2) + prmLen(2) + payload(4) = 8
        encrypted_length = int.from_bytes(packet[2:4], byteorder="little")
        assert encrypted_length == 8

    def test_build_packet_size(self) -> None:
        """Verify packet size calculation."""
        payload = b"test"
        packet = build_packet(0x0001, payload)

        # Size = HEADER(4) + encrypted_data(cmd(2)+prmLen(2)+payload) + CRC(2) + FOOTER(2)
        # HEADER = AB CD + len(2) = 4
        # FOOTER = DC BA = 2
        # CRC = 2
        # encrypted_data = 2 + 2 + len(payload)
        expected_size = 4 + (2 + 2 + len(payload)) + 2 + 2
        assert len(packet) == expected_size

    def test_build_command_little_endian(self) -> None:
        """Verify command is encoded as little-endian."""
        command = 0x1234
        packet = build_packet(command, b"")

        # Decrypt the payload to check command encoding
        encrypted_len = int.from_bytes(packet[2:4], byteorder="little")
        encrypted_payload = packet[4 : 4 + encrypted_len]
        decrypted = xor_decrypt(encrypted_payload)

        # First two bytes should be command in little-endian
        assert decrypted[0] == 0x34  # Low byte
        assert decrypted[1] == 0x12  # High byte

    def test_build_invalid_command_negative(self) -> None:
        """Negative command should raise ValueError."""
        with pytest.raises(ValueError, match="Command must be 16-bit"):
            build_packet(-1, b"")

    def test_build_invalid_command_too_large(self) -> None:
        """Command > 0xFFFF should raise ValueError."""
        with pytest.raises(ValueError, match="Command must be 16-bit"):
            build_packet(0x10000, b"")

    def test_build_max_command(self) -> None:
        """Maximum valid command (0xFFFF) should work."""
        packet = build_packet(0xFFFF, b"")
        assert packet is not None
        assert len(packet) >= MIN_PACKET_SIZE

    def test_build_large_payload(self) -> None:
        """Build packet with large payload."""
        payload = b"A" * 1000
        packet = build_packet(0x0001, payload)
        # Size = HEADER(4) + encrypted_data(cmd(2)+prmLen(2)+payload(1000)) + CRC(2) + FOOTER(2)
        assert len(packet) == 4 + (2 + 2 + 1000) + 2 + 2

    def test_build_max_payload_size(self) -> None:
        """Maximum payload size (65535 - 4 for cmd+prmLen) should work."""
        # Max encrypted payload is 65535, minus 4 for cmd+prmLen = 65531
        max_payload = b"X" * (65535 - 4)
        packet = build_packet(0x0001, max_payload)
        assert packet is not None

    def test_build_oversized_payload(self) -> None:
        """Payload too large should raise ValueError."""
        oversized = b"X" * 65536  # Will exceed 65535 with cmd+prmLen
        with pytest.raises(ValueError, match="too large"):
            build_packet(0x0001, oversized)

    def test_build_crc_included(self) -> None:
        """Verify CRC is included in packet (calculated on plaintext, then XOR'd)."""
        command = 0x0527
        payload = b"test"
        packet = build_packet(command, payload)

        # Extract encrypted payload
        encrypted_len = int.from_bytes(packet[2:4], byteorder="little")
        encrypted_payload = packet[4 : 4 + encrypted_len]

        # Decrypt to get plaintext
        decrypted = bytes(b ^ XOR_KEY[i % len(XOR_KEY)] for i, b in enumerate(encrypted_payload))

        # CRC is calculated on plaintext in QuanshengDock format
        expected_crc = crc16_xmodem(decrypted)

        # Extract and decrypt CRC from packet (2 bytes before end marker)
        encrypted_crc_lo = packet[-4]
        encrypted_crc_hi = packet[-3]
        xor_offset = encrypted_len
        crc_lo = encrypted_crc_lo ^ XOR_KEY[xor_offset % len(XOR_KEY)]
        crc_hi = encrypted_crc_hi ^ XOR_KEY[(xor_offset + 1) % len(XOR_KEY)]
        packet_crc = crc_lo | (crc_hi << 8)

        assert packet_crc == expected_crc


class TestParsePacket:
    """Test packet parsing function."""

    def test_parse_valid_packet(self) -> None:
        """Parse a valid packet."""
        command = 0x0527
        payload = b"test"
        packet = build_packet(command, payload)

        result = parse_packet(packet)
        assert result is not None
        parsed_cmd, parsed_payload = result
        assert parsed_cmd == command
        assert parsed_payload == payload

    def test_parse_empty_payload(self) -> None:
        """Parse packet with no payload (command only)."""
        command = 0x051B
        packet = build_packet(command, b"")

        result = parse_packet(packet)
        assert result is not None
        parsed_cmd, parsed_payload = result
        assert parsed_cmd == command
        assert parsed_payload == b""

    def test_parse_roundtrip(self) -> None:
        """Build and parse should be perfect round-trip."""
        test_cases = [
            (0x0001, b""),
            (0x0527, b"spectrum"),
            (0xFFFF, b"\x00\x01\x02\x03"),
            (0x1234, b"A" * 100),
        ]

        for command, payload in test_cases:
            packet = build_packet(command, payload)
            result = parse_packet(packet)
            assert result is not None
            parsed_cmd, parsed_payload = result
            assert parsed_cmd == command
            assert parsed_payload == payload

    def test_parse_too_short(self) -> None:
        """Packet shorter than minimum should return None."""
        assert parse_packet(b"") is None
        assert parse_packet(b"\xab") is None
        assert parse_packet(b"\xab\xcd\x00") is None
        assert parse_packet(b"\xab\xcd\x00\x00\xdc") is None

    def test_parse_invalid_start_marker(self) -> None:
        """Packet with wrong start marker should return None."""
        packet = build_packet(0x0001, b"test")
        bad_packet = b"\xff\xff" + packet[2:]  # Replace start marker
        assert parse_packet(bad_packet) is None

    def test_parse_invalid_end_marker(self) -> None:
        """Packet with wrong end marker should return None."""
        packet = build_packet(0x0001, b"test")
        bad_packet = packet[:-2] + b"\xff\xff"  # Replace end marker
        assert parse_packet(bad_packet) is None

    def test_parse_length_mismatch(self) -> None:
        """Packet with wrong length field should return None."""
        packet = build_packet(0x0001, b"test")
        # Modify length field to incorrect value
        bad_packet = packet[:2] + b"\xff\xff" + packet[4:]
        assert parse_packet(bad_packet) is None

    def test_parse_bad_crc(self) -> None:
        """Packet with incorrect CRC should return None."""
        packet = build_packet(0x0001, b"test")
        # Flip bits in CRC
        bad_packet = bytearray(packet)
        bad_packet[-3] ^= 0xFF
        assert parse_packet(bytes(bad_packet)) is None

    def test_parse_corrupted_payload(self) -> None:
        """Packet with corrupted payload should fail CRC check."""
        packet = bytearray(build_packet(0x0001, b"test"))
        # Corrupt one byte in payload
        packet[5] ^= 0xFF
        assert parse_packet(bytes(packet)) is None

    def test_parse_truncated_packet(self) -> None:
        """Packet cut short should return None."""
        packet = build_packet(0x0001, b"test")
        truncated = packet[:-1]  # Remove last byte
        assert parse_packet(truncated) is None

    def test_parse_extra_data(self) -> None:
        """Packet with trailing garbage should return None."""
        packet = build_packet(0x0001, b"test")
        with_garbage = packet + b"\xff\xff\xff"
        assert parse_packet(with_garbage) is None

    def test_parse_garbage_data(self) -> None:
        """Complete garbage should return None."""
        assert parse_packet(b"not a valid packet at all") is None
        assert parse_packet(b"\xff" * 100) is None

    def test_parse_min_size_packet(self) -> None:
        """Minimal valid packet should parse."""
        # Command only, no additional payload
        packet = build_packet(0x0000, b"")
        result = parse_packet(packet)
        assert result is not None
        cmd, payload = result
        assert cmd == 0x0000
        assert payload == b""


class TestPacketParser:
    """Test stateful streaming packet parser."""

    def test_parser_init(self) -> None:
        """Parser should initialize with empty buffer."""
        parser = PacketParser()
        assert len(parser.buffer) == 0

    def test_parser_reset(self) -> None:
        """Reset should clear buffer."""
        parser = PacketParser()
        parser.feed(b"some data")
        assert len(parser.buffer) > 0
        parser.reset()
        assert len(parser.buffer) == 0

    def test_parser_complete_packet(self) -> None:
        """Parser should extract complete packet in one feed."""
        parser = PacketParser()
        packet = build_packet(0x0527, b"test")
        packets = parser.feed(packet)

        assert len(packets) == 1
        cmd, payload = packets[0]
        assert cmd == 0x0527
        assert payload == b"test"

    def test_parser_partial_packet_two_feeds(self) -> None:
        """Parser should handle packet split across two feeds."""
        parser = PacketParser()
        packet = build_packet(0x0001, b"split")

        # Feed first half
        packets = parser.feed(packet[: len(packet) // 2])
        assert len(packets) == 0
        assert len(parser.buffer) > 0

        # Feed second half
        packets = parser.feed(packet[len(packet) // 2 :])
        assert len(packets) == 1
        cmd, payload = packets[0]
        assert cmd == 0x0001
        assert payload == b"split"

    def test_parser_partial_packet_byte_by_byte(self) -> None:
        """Parser should handle packet fed one byte at a time."""
        parser = PacketParser()
        packet = build_packet(0x0002, b"abc")

        # Feed all but last byte
        for byte in packet[:-1]:
            packets = parser.feed(bytes([byte]))
            assert len(packets) == 0

        # Feed last byte
        packets = parser.feed(packet[-1:])
        assert len(packets) == 1
        cmd, payload = packets[0]
        assert cmd == 0x0002
        assert payload == b"abc"

    def test_parser_multiple_packets_one_feed(self) -> None:
        """Parser should extract multiple packets from single feed."""
        parser = PacketParser()
        p1 = build_packet(0x0001, b"first")
        p2 = build_packet(0x0002, b"second")
        p3 = build_packet(0x0003, b"third")

        packets = parser.feed(p1 + p2 + p3)
        assert len(packets) == 3

        assert packets[0][0] == 0x0001
        assert packets[0][1] == b"first"
        assert packets[1][0] == 0x0002
        assert packets[1][1] == b"second"
        assert packets[2][0] == 0x0003
        assert packets[2][1] == b"third"

    def test_parser_multiple_packets_multiple_feeds(self) -> None:
        """Parser should handle multiple packets across multiple feeds."""
        parser = PacketParser()
        p1 = build_packet(0x0001, b"A")
        p2 = build_packet(0x0002, b"B")

        # Feed first packet
        packets = parser.feed(p1)
        assert len(packets) == 1
        assert packets[0][0] == 0x0001

        # Feed second packet
        packets = parser.feed(p2)
        assert len(packets) == 1
        assert packets[0][0] == 0x0002

    def test_parser_garbage_before_packet(self) -> None:
        """Parser should discard garbage before valid packet."""
        parser = PacketParser()
        garbage = b"\xff\xfe\xfd\xfc"
        packet = build_packet(0x0001, b"data")

        packets = parser.feed(garbage + packet)
        assert len(packets) == 1
        cmd, payload = packets[0]
        assert cmd == 0x0001
        assert payload == b"data"

    def test_parser_garbage_between_packets(self) -> None:
        """Parser should handle garbage between valid packets."""
        parser = PacketParser()
        p1 = build_packet(0x0001, b"A")
        garbage = b"\x00\x11\x22\x33"
        p2 = build_packet(0x0002, b"B")

        packets = parser.feed(p1 + garbage + p2)
        assert len(packets) == 2
        assert packets[0][0] == 0x0001
        assert packets[1][0] == 0x0002

    def test_parser_only_garbage(self) -> None:
        """Parser should handle stream of only garbage."""
        parser = PacketParser()
        packets = parser.feed(b"\xff" * 1000)
        assert len(packets) == 0

    def test_parser_invalid_packet(self) -> None:
        """Parser should skip packets that fail CRC check."""
        parser = PacketParser()
        packet = bytearray(build_packet(0x0001, b"test"))

        # Corrupt the payload to fail CRC
        packet[5] ^= 0xFF

        # Feed corrupted packet followed by valid one
        valid = build_packet(0x0002, b"good")
        packets = parser.feed(bytes(packet) + valid)

        # Should only get valid packet
        assert len(packets) == 1
        assert packets[0][0] == 0x0002

    def test_parser_false_start_marker(self) -> None:
        """Parser should handle false start marker (only 0xAB without 0xCD)."""
        parser = PacketParser()
        false_start = b"\xab\x00\x00\x00"  # 0xAB but not followed by 0xCD
        valid = build_packet(0x0001, b"real")

        packets = parser.feed(false_start + valid)
        assert len(packets) == 1
        assert packets[0][0] == 0x0001

    def test_parser_partial_header(self) -> None:
        """Parser should buffer partial header."""
        parser = PacketParser()
        packet = build_packet(0x0001, b"test")

        # Feed only first 3 bytes (incomplete header)
        packets = parser.feed(packet[:3])
        assert len(packets) == 0
        assert len(parser.buffer) == 3

        # Complete the packet
        packets = parser.feed(packet[3:])
        assert len(packets) == 1

    def test_parser_declared_length_exceeds_buffer(self) -> None:
        """Parser should wait for complete packet based on length field."""
        parser = PacketParser()
        packet = build_packet(0x0001, b"X" * 100)

        # Feed header + a bit more, but not complete
        packets = parser.feed(packet[:50])
        assert len(packets) == 0

        # Complete it
        packets = parser.feed(packet[50:])
        assert len(packets) == 1

    def test_parser_state_persistence(self) -> None:
        """Parser should maintain state across multiple feed operations."""
        parser = PacketParser()
        packet = build_packet(0x0001, b"persistent")

        # Feed in 4 chunks
        chunk_size = len(packet) // 4
        for i in range(3):
            packets = parser.feed(packet[i * chunk_size : (i + 1) * chunk_size])
            assert len(packets) == 0  # Not complete yet

        # Final chunk
        packets = parser.feed(packet[3 * chunk_size :])
        assert len(packets) == 1
        assert packets[0][0] == 0x0001
        assert packets[0][1] == b"persistent"

    def test_parser_repr(self) -> None:
        """Parser repr should show buffer size."""
        parser = PacketParser()
        assert "buffer_size=0" in repr(parser)

        parser.feed(b"test")
        assert "buffer_size=" in repr(parser)

    def test_parser_empty_feed(self) -> None:
        """Feeding empty data should work without error."""
        parser = PacketParser()
        packets = parser.feed(b"")
        assert len(packets) == 0
        assert len(parser.buffer) == 0

    def test_parser_buffer_retention(self) -> None:
        """Parser should keep last byte when no start marker found."""
        parser = PacketParser()
        # Feed garbage that doesn't contain start marker except possibly last byte
        parser.feed(b"\xff\xfe\xfd\xab")  # Last byte is 0xAB (first of start marker)

        # Buffer should keep potential start marker byte
        assert len(parser.buffer) == 1
        assert parser.buffer[0] == 0xAB

    def test_parser_large_stream(self) -> None:
        """Parser should handle large stream with multiple packets."""
        parser = PacketParser()
        packets_to_send = []

        for i in range(50):
            packets_to_send.append(build_packet(i, f"packet_{i}".encode()))

        stream = b"".join(packets_to_send)
        parsed = parser.feed(stream)

        assert len(parsed) == 50
        for i, (cmd, payload) in enumerate(parsed):
            assert cmd == i
            assert payload == f"packet_{i}".encode()


class TestPacketConstants:
    """Test protocol constants are correct."""

    def test_xor_key_length(self) -> None:
        """XOR key should be 16 bytes."""
        assert len(XOR_KEY) == 16

    def test_xor_key_values(self) -> None:
        """XOR key should match specification."""
        expected = bytes(
            [
                0x16,
                0x6C,
                0x14,
                0xE6,
                0x2E,
                0x91,
                0x0D,
                0x40,
                0x21,
                0x35,
                0xD5,
                0x40,
                0x13,
                0x03,
                0xE9,
                0x80,
            ]
        )
        assert expected == XOR_KEY

    def test_packet_markers(self) -> None:
        """Packet start/end markers should match specification."""
        assert PACKET_START == b"\xab\xcd"
        assert PACKET_END == b"\xdc\xba"

    def test_overhead_size(self) -> None:
        """Overhead size should be correct."""
        assert OVERHEAD_SIZE == 8  # 4 header + 4 footer
        assert MIN_PACKET_SIZE == 8


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_zero_command(self) -> None:
        """Command 0x0000 should be valid."""
        packet = build_packet(0x0000, b"test")
        result = parse_packet(packet)
        assert result is not None
        assert result[0] == 0x0000

    def test_max_command(self) -> None:
        """Command 0xFFFF should be valid."""
        packet = build_packet(0xFFFF, b"test")
        result = parse_packet(packet)
        assert result is not None
        assert result[0] == 0xFFFF

    def test_payload_with_null_bytes(self) -> None:
        """Payload containing null bytes should work."""
        payload = b"\x00\x00\x00\x00"
        packet = build_packet(0x0001, payload)
        result = parse_packet(packet)
        assert result is not None
        assert result[1] == payload

    def test_payload_with_marker_bytes(self) -> None:
        """Payload containing packet markers should work (encrypted)."""
        # Payload that looks like markers
        payload = b"\xab\xcd\xdc\xba"
        packet = build_packet(0x0001, payload)
        result = parse_packet(packet)
        assert result is not None
        assert result[1] == payload

    def test_payload_all_same_byte(self) -> None:
        """Payload of repeated bytes should work."""
        payload = b"\x42" * 100
        packet = build_packet(0x0001, payload)
        result = parse_packet(packet)
        assert result is not None
        assert result[1] == payload

    def test_binary_payload_all_values(self) -> None:
        """Payload containing all possible byte values should work."""
        payload = bytes(range(256))
        packet = build_packet(0x0001, payload)
        result = parse_packet(packet)
        assert result is not None
        assert result[1] == payload

    def test_malformed_packet_single_byte_payload(self) -> None:
        """Packet with only 1 byte encrypted payload should return None."""
        # Manually craft a malformed packet with 1-byte encrypted payload
        # This can't happen with build_packet() since minimum is cmd(2)+prmLen(2)=4 bytes
        packet = bytearray()
        packet.extend(PACKET_START)  # AB CD
        packet.extend((1).to_bytes(2, byteorder="little"))  # len=1
        encrypted = xor_encrypt(b"\x42")  # 1 byte payload
        packet.extend(encrypted)
        # CRC is calculated on plaintext in new format
        crc = crc16_xmodem(b"\x42")
        # XOR the CRC bytes
        crc_lo = (crc & 0xFF) ^ XOR_KEY[1 % len(XOR_KEY)]
        crc_hi = ((crc >> 8) & 0xFF) ^ XOR_KEY[2 % len(XOR_KEY)]
        packet.append(crc_lo)
        packet.append(crc_hi)
        packet.extend(PACKET_END)  # DC BA

        # Should fail because we can't extract cmd(2)+prmLen(2) from 1-byte payload
        assert parse_packet(bytes(packet)) is None

    def test_malformed_packet_zero_byte_payload(self) -> None:
        """Packet with 0-byte encrypted payload should return None."""
        # Manually craft a malformed packet with empty encrypted payload
        packet = bytearray()
        packet.extend(PACKET_START)  # AB CD
        packet.extend((0).to_bytes(2, byteorder="little"))  # len=0
        encrypted = b""  # Empty payload
        crc = crc16_xmodem(b"")
        # XOR the CRC bytes (at offset 0)
        crc_lo = (crc & 0xFF) ^ XOR_KEY[0 % len(XOR_KEY)]
        crc_hi = ((crc >> 8) & 0xFF) ^ XOR_KEY[1 % len(XOR_KEY)]
        packet.append(crc_lo)
        packet.append(crc_hi)
        packet.extend(PACKET_END)  # DC BA

        # Should fail because we can't extract command from empty payload
        assert parse_packet(bytes(packet)) is None
