"""
Tests for virtual keypad functionality.

This module tests:
- Key code constant values are correct
- build_key_press produces valid packets for each key
- Packet structure matches protocol specification
"""

import struct

import pytest

from quanshnoop.radio.commands import (
    CMD_KEY_PRESS,
    KEY_0,
    KEY_1,
    KEY_2,
    KEY_3,
    KEY_4,
    KEY_5,
    KEY_6,
    KEY_7,
    KEY_8,
    KEY_9,
    KEY_STAR,
    KEY_HASH,
    KEY_F,
    KEY_MENU,
    KEY_UP,
    KEY_DOWN,
    KEY_PTT_PRESS,
    KEY_EXIT,
    build_key_press,
)
from quanshnoop.radio.protocol import build_packet


class TestKeyCodeConstants:
    """Test key code constant values are correct."""

    def test_numeric_key_codes(self) -> None:
        """Test numeric keys 0-9 have sequential codes."""
        assert KEY_0 == 0
        assert KEY_1 == 1
        assert KEY_2 == 2
        assert KEY_3 == 3
        assert KEY_4 == 4
        assert KEY_5 == 5
        assert KEY_6 == 6
        assert KEY_7 == 7
        assert KEY_8 == 8
        assert KEY_9 == 9

    def test_special_key_codes(self) -> None:
        """Test special keys have correct codes."""
        assert KEY_STAR == 10  # *
        assert KEY_HASH == 11  # #
        assert KEY_F == 12
        assert KEY_MENU == 13
        assert KEY_UP == 14
        assert KEY_DOWN == 15
        assert KEY_PTT_PRESS == 16
        assert KEY_EXIT == 19

    def test_key_codes_unique(self) -> None:
        """Test all key codes are unique."""
        key_codes = [
            KEY_0,
            KEY_1,
            KEY_2,
            KEY_3,
            KEY_4,
            KEY_5,
            KEY_6,
            KEY_7,
            KEY_8,
            KEY_9,
            KEY_STAR,
            KEY_HASH,
            KEY_F,
            KEY_MENU,
            KEY_UP,
            KEY_DOWN,
            KEY_PTT_PRESS,
            KEY_EXIT,
        ]
        # All codes should be unique
        assert len(key_codes) == len(set(key_codes))

    def test_key_codes_in_uint16_range(self) -> None:
        """Test all key codes fit in uint16 (0-65535)."""
        key_codes = [
            KEY_0,
            KEY_1,
            KEY_2,
            KEY_3,
            KEY_4,
            KEY_5,
            KEY_6,
            KEY_7,
            KEY_8,
            KEY_9,
            KEY_STAR,
            KEY_HASH,
            KEY_F,
            KEY_MENU,
            KEY_UP,
            KEY_DOWN,
            KEY_PTT_PRESS,
            KEY_EXIT,
        ]
        for code in key_codes:
            assert 0 <= code <= 65535


class TestBuildKeyPressPackets:
    """Test build_key_press for each key produces valid packet."""

    def test_build_key_press_numeric_keys(self) -> None:
        """Test build_key_press for numeric keys 0-9."""
        numeric_keys = [KEY_0, KEY_1, KEY_2, KEY_3, KEY_4, KEY_5, KEY_6, KEY_7, KEY_8, KEY_9]

        for key_code in numeric_keys:
            cmd_id, payload = build_key_press(key_code)

            # Verify command ID
            assert cmd_id == CMD_KEY_PRESS

            # Verify payload is uint16 (2 bytes)
            assert len(payload) == 2

            # Verify payload contains correct key code
            decoded_code = struct.unpack("<H", payload)[0]
            assert decoded_code == key_code

    def test_build_key_press_special_keys(self) -> None:
        """Test build_key_press for special keys."""
        special_keys = [
            KEY_STAR,
            KEY_HASH,
            KEY_F,
            KEY_MENU,
            KEY_UP,
            KEY_DOWN,
            KEY_PTT_PRESS,
            KEY_EXIT,
        ]

        for key_code in special_keys:
            cmd_id, payload = build_key_press(key_code)

            # Verify command ID
            assert cmd_id == CMD_KEY_PRESS

            # Verify payload is uint16 (2 bytes)
            assert len(payload) == 2

            # Verify payload contains correct key code
            decoded_code = struct.unpack("<H", payload)[0]
            assert decoded_code == key_code

    def test_build_key_press_all_keys_individually(self) -> None:
        """Test build_key_press for each key individually."""
        test_cases = [
            (KEY_0, "KEY_0"),
            (KEY_1, "KEY_1"),
            (KEY_2, "KEY_2"),
            (KEY_3, "KEY_3"),
            (KEY_4, "KEY_4"),
            (KEY_5, "KEY_5"),
            (KEY_6, "KEY_6"),
            (KEY_7, "KEY_7"),
            (KEY_8, "KEY_8"),
            (KEY_9, "KEY_9"),
            (KEY_STAR, "KEY_STAR"),
            (KEY_HASH, "KEY_HASH"),
            (KEY_F, "KEY_F"),
            (KEY_MENU, "KEY_MENU"),
            (KEY_UP, "KEY_UP"),
            (KEY_DOWN, "KEY_DOWN"),
            (KEY_PTT_PRESS, "KEY_PTT_PRESS"),
            (KEY_EXIT, "KEY_EXIT"),
        ]

        for key_code, key_name in test_cases:
            cmd_id, payload = build_key_press(key_code)

            assert cmd_id == CMD_KEY_PRESS, f"Failed for {key_name}"
            assert len(payload) == 2, f"Failed for {key_name}"

            decoded = struct.unpack("<H", payload)[0]
            assert decoded == key_code, f"Failed for {key_name}: expected {key_code}, got {decoded}"

    def test_build_full_packet_for_key_press(self) -> None:
        """Test building full packet (with header/CRC) for key press."""
        # Build key press command for KEY_MENU
        cmd_id, payload = build_key_press(KEY_MENU)

        # Build full packet
        packet = build_packet(cmd_id, payload)

        # Packet structure (from protocol.py build_packet):
        # Plaintext: cmd(2) + prmLen(2) + payload(2) = 6 bytes
        # Encrypted: 6 bytes (XOR encrypted plaintext)
        #
        # Full packet:
        # - 2 bytes: start marker (0xABCD)
        # - 2 bytes: length of encrypted payload = 6
        # - 6 bytes: encrypted payload (cmd + prmLen + key_code)
        # - 2 bytes: encrypted CRC
        # - 2 bytes: end marker (0xDCBA)
        # Total: 2 + 2 + 6 + 2 + 2 = 14 bytes
        assert len(packet) == 14

        # Verify packet starts with correct magic bytes (ABCD)
        assert packet[0:2] == b"\xab\xcd"

        # Verify packet ends with correct magic bytes (DCBA)
        assert packet[-2:] == b"\xdc\xba"

        # Verify length field (bytes 2-3) is 6 (2 byte cmd_id + 2 byte prmLen + 2 byte payload)
        payload_len = struct.unpack("<H", packet[2:4])[0]
        assert payload_len == 6

    def test_build_key_press_max_uint16(self) -> None:
        """Test maximum uint16 value (65535) is valid."""
        cmd_id, payload = build_key_press(65535)
        assert cmd_id == CMD_KEY_PRESS
        assert len(payload) == 2
        assert struct.unpack("<H", payload)[0] == 65535

    def test_build_key_press_invalid_negative(self) -> None:
        """Test negative key code raises ValueError."""
        with pytest.raises(ValueError, match="key_code must be 0-65535"):
            build_key_press(-1)

    def test_build_key_press_invalid_too_large(self) -> None:
        """Test key code > 65535 raises ValueError."""
        with pytest.raises(ValueError, match="key_code must be 0-65535"):
            build_key_press(65536)

    def test_build_key_press_invalid_way_too_large(self) -> None:
        """Test very large key code raises ValueError."""
        with pytest.raises(ValueError, match="key_code must be 0-65535"):
            build_key_press(1_000_000)


class TestKeyPressPacketStructure:
    """Test packet structure matches protocol specification."""

    def test_different_keys_produce_different_payloads(self) -> None:
        """Test that different keys produce different payloads."""
        _, payload_0 = build_key_press(KEY_0)
        _, payload_1 = build_key_press(KEY_1)
        _, payload_menu = build_key_press(KEY_MENU)

        # All payloads should be different
        assert payload_0 != payload_1
        assert payload_0 != payload_menu
        assert payload_1 != payload_menu

    def test_same_key_produces_same_payload(self) -> None:
        """Test that calling build_key_press multiple times for same key produces same result."""
        cmd_id_1, payload_1 = build_key_press(KEY_F)
        cmd_id_2, payload_2 = build_key_press(KEY_F)

        assert cmd_id_1 == cmd_id_2 == CMD_KEY_PRESS
        assert payload_1 == payload_2

    def test_payload_is_little_endian(self) -> None:
        """Test payload uses little-endian byte order."""
        # Test with a key code that has distinct bytes
        key_code = 0x1234
        _, payload = build_key_press(key_code)

        # Little-endian: LSB first, MSB second
        assert payload[0] == 0x34  # LSB
        assert payload[1] == 0x12  # MSB

    def test_payload_length(self) -> None:
        """Test all key press payloads are exactly 2 bytes."""
        test_keys = [
            KEY_0,
            KEY_5,
            KEY_9,
            KEY_STAR,
            KEY_HASH,
            KEY_F,
            KEY_MENU,
            KEY_UP,
            KEY_DOWN,
            KEY_PTT_PRESS,
            KEY_EXIT,
        ]

        for key_code in test_keys:
            _, payload = build_key_press(key_code)
            assert len(payload) == 2, (
                f"Key code {key_code} produced payload of length {len(payload)}"
            )

    def test_command_id_is_correct(self) -> None:
        """Test all key presses use CMD_KEY_PRESS command ID."""
        test_keys = [
            KEY_0,
            KEY_5,
            KEY_9,
            KEY_STAR,
            KEY_HASH,
            KEY_F,
            KEY_MENU,
            KEY_UP,
            KEY_DOWN,
            KEY_PTT_PRESS,
            KEY_EXIT,
        ]

        for key_code in test_keys:
            cmd_id, _ = build_key_press(key_code)
            assert cmd_id == CMD_KEY_PRESS == 0x0801

    def test_roundtrip_encode_decode(self) -> None:
        """Test encoding and decoding key codes."""
        test_codes = [0, 1, 10, 11, 12, 13, 14, 15, 16, 19, 100, 1000, 65535]

        for original_code in test_codes:
            _, payload = build_key_press(original_code)
            decoded_code = struct.unpack("<H", payload)[0]
            assert decoded_code == original_code
