"""
Tests for PTT (Push-To-Talk) transmit control.

This test suite provides comprehensive coverage of the TransmitControl class:
- Key code constants validation
- PTT press/release packet building
- Transmit state tracking
- Context manager behavior
- Error handling and edge cases
"""

import struct
import time
from unittest.mock import AsyncMock, MagicMock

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
    KEY_DOWN,
    KEY_EXIT,
    KEY_F,
    KEY_HASH,
    KEY_MENU,
    KEY_PTT_PRESS,
    KEY_PTT_RELEASE,
    KEY_STAR,
    KEY_UP,
    build_key_press,
)
from quanshnoop.radio.protocol import build_packet, parse_packet
from quanshnoop.radio.transmit import TransmitControl


class TestKeyCodeConstants:
    """Test key code constant definitions."""

    def test_key_numeric_codes(self) -> None:
        """Verify numeric key codes (0-9) are correct."""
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

    def test_key_special_codes(self) -> None:
        """Verify special key codes (*, #, F)."""
        assert KEY_STAR == 10
        assert KEY_HASH == 11
        assert KEY_F == 12

    def test_key_navigation_codes(self) -> None:
        """Verify navigation key codes (MENU, UP, DOWN, EXIT)."""
        assert KEY_MENU == 13
        assert KEY_UP == 14
        assert KEY_DOWN == 15
        assert KEY_EXIT == 19

    def test_key_ptt_codes(self) -> None:
        """Verify PTT key codes are correct."""
        assert KEY_PTT_PRESS == 16
        assert KEY_PTT_RELEASE == 19

    def test_ptt_release_equals_exit(self) -> None:
        """Verify PTT_RELEASE and EXIT share the same code."""
        # This is intentional - EXIT key releases PTT
        assert KEY_PTT_RELEASE == KEY_EXIT


class TestBuildKeyPressPackets:
    """Test building key press packets for PTT control."""

    def test_build_ptt_press_packet(self) -> None:
        """Build PTT press packet and verify structure."""
        cmd_id, payload = build_key_press(KEY_PTT_PRESS)

        assert cmd_id == CMD_KEY_PRESS
        assert len(payload) == 2  # uint16

        # Verify key code is encoded correctly
        key_code = struct.unpack("<H", payload)[0]
        assert key_code == KEY_PTT_PRESS
        assert key_code == 16

    def test_build_ptt_release_packet(self) -> None:
        """Build PTT release packet and verify structure."""
        cmd_id, payload = build_key_press(KEY_PTT_RELEASE)

        assert cmd_id == CMD_KEY_PRESS
        assert len(payload) == 2

        # Verify key code is encoded correctly
        key_code = struct.unpack("<H", payload)[0]
        assert key_code == KEY_PTT_RELEASE
        assert key_code == 19

    def test_ptt_press_packet_roundtrip(self) -> None:
        """Build PTT press packet, wrap in protocol, and verify parsing."""
        cmd_id, payload = build_key_press(KEY_PTT_PRESS)
        packet = build_packet(cmd_id, payload)

        # Parse packet back
        result = parse_packet(packet)
        assert result is not None

        parsed_cmd, parsed_payload = result
        assert parsed_cmd == CMD_KEY_PRESS
        assert len(parsed_payload) == 2

        # Verify key code survived round-trip
        key_code = struct.unpack("<H", parsed_payload)[0]
        assert key_code == KEY_PTT_PRESS

    def test_ptt_release_packet_roundtrip(self) -> None:
        """Build PTT release packet, wrap in protocol, and verify parsing."""
        cmd_id, payload = build_key_press(KEY_PTT_RELEASE)
        packet = build_packet(cmd_id, payload)

        result = parse_packet(packet)
        assert result is not None

        parsed_cmd, parsed_payload = result
        assert parsed_cmd == CMD_KEY_PRESS

        key_code = struct.unpack("<H", parsed_payload)[0]
        assert key_code == KEY_PTT_RELEASE


class TestTransmitControl:
    """Test TransmitControl class functionality."""

    def create_mock_connection(self) -> MagicMock:
        """Create mock RadioConnection for testing."""
        mock_conn = MagicMock()
        mock_writer = MagicMock()
        # Make drain async but write sync to avoid warnings
        mock_writer.drain = AsyncMock()
        mock_conn._writer = mock_writer
        return mock_conn

    @pytest.mark.asyncio
    async def test_initial_state(self) -> None:
        """Verify initial state after construction."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn)

        assert not tx.is_transmitting
        assert tx.tx_duration == 0.0
        assert tx.max_tx_seconds == 180.0

    @pytest.mark.asyncio
    async def test_custom_max_tx_time(self) -> None:
        """Verify custom max_tx_seconds setting."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn, max_tx_seconds=60.0)

        assert tx.max_tx_seconds == 60.0

    @pytest.mark.asyncio
    async def test_ptt_press(self) -> None:
        """Test PTT press sends correct packet."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn)

        await tx.ptt_press()

        # Verify state changed
        assert tx.is_transmitting
        assert tx.tx_duration >= 0.0

        # Verify packet was sent
        mock_conn._writer.write.assert_called_once()
        mock_conn._writer.drain.assert_called_once()

        # Verify packet contents
        sent_packet = mock_conn._writer.write.call_args[0][0]
        result = parse_packet(sent_packet)
        assert result is not None

        cmd, payload = result
        assert cmd == CMD_KEY_PRESS

        key_code = struct.unpack("<H", payload)[0]
        assert key_code == KEY_PTT_PRESS

    @pytest.mark.asyncio
    async def test_ptt_release(self) -> None:
        """Test PTT release sends correct packet."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn)

        # Press first
        await tx.ptt_press()
        mock_conn._writer.reset_mock()

        # Then release
        await tx.ptt_release()

        # Verify state changed
        assert not tx.is_transmitting
        assert tx.tx_duration == 0.0

        # Verify packet was sent
        mock_conn._writer.write.assert_called_once()
        mock_conn._writer.drain.assert_called_once()

        # Verify packet contents
        sent_packet = mock_conn._writer.write.call_args[0][0]
        result = parse_packet(sent_packet)
        assert result is not None

        cmd, payload = result
        assert cmd == CMD_KEY_PRESS

        key_code = struct.unpack("<H", payload)[0]
        assert key_code == KEY_PTT_RELEASE

    @pytest.mark.asyncio
    async def test_ptt_release_when_not_transmitting(self) -> None:
        """Test PTT release is safe to call when not transmitting."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn)

        # Release without press - should be no-op
        await tx.ptt_release()

        # Verify no packet sent
        mock_conn._writer.write.assert_not_called()
        mock_conn._writer.drain.assert_not_called()

        # State should remain not transmitting
        assert not tx.is_transmitting

    @pytest.mark.asyncio
    async def test_ptt_press_when_already_transmitting(self) -> None:
        """Test PTT press raises error when already transmitting."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn)

        await tx.ptt_press()

        # Try to press again - should raise
        with pytest.raises(ValueError, match="Already transmitting"):
            await tx.ptt_press()

    @pytest.mark.asyncio
    async def test_tx_duration_tracking(self) -> None:
        """Test transmission duration tracking."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn)

        # Duration should be 0 when not transmitting
        assert tx.tx_duration == 0.0

        # Start transmitting
        await tx.ptt_press()

        # Duration should increase
        time.sleep(0.1)  # Sleep 100ms
        duration1 = tx.tx_duration
        assert duration1 >= 0.1

        time.sleep(0.1)  # Sleep another 100ms
        duration2 = tx.tx_duration
        assert duration2 >= 0.2
        assert duration2 > duration1

        # Stop transmitting
        await tx.ptt_release()

        # Duration should reset to 0
        assert tx.tx_duration == 0.0

    @pytest.mark.asyncio
    async def test_full_ptt_cycle(self) -> None:
        """Test complete PTT press/release cycle."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn)

        # Initial state
        assert not tx.is_transmitting
        assert tx.tx_duration == 0.0

        # Press
        await tx.ptt_press()
        assert tx.is_transmitting
        assert tx.tx_duration >= 0.0

        # Release
        await tx.ptt_release()
        assert not tx.is_transmitting
        assert tx.tx_duration == 0.0

        # Should be able to press again
        await tx.ptt_press()
        assert tx.is_transmitting

        await tx.ptt_release()
        assert not tx.is_transmitting

    def test_context_manager_not_supported(self) -> None:
        """Test that sync context manager is not supported."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn)

        # Verify TransmitControl does not implement context manager protocol
        assert not hasattr(tx, "__enter__") or not callable(getattr(tx, "__enter__", None))
        assert not hasattr(tx, "__exit__") or not callable(getattr(tx, "__exit__", None))

    @pytest.mark.asyncio
    async def test_multiple_releases_safe(self) -> None:
        """Test multiple releases are safe (idempotent)."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn)

        await tx.ptt_press()
        await tx.ptt_release()

        # Multiple releases should be safe no-ops
        await tx.ptt_release()
        await tx.ptt_release()

        assert not tx.is_transmitting

    @pytest.mark.asyncio
    async def test_state_persistence_across_cycles(self) -> None:
        """Test state is properly maintained across multiple TX cycles."""
        mock_conn = self.create_mock_connection()
        tx = TransmitControl(mock_conn)

        # Cycle 1
        await tx.ptt_press()
        assert tx.is_transmitting
        await tx.ptt_release()
        assert not tx.is_transmitting

        # Cycle 2
        await tx.ptt_press()
        assert tx.is_transmitting
        await tx.ptt_release()
        assert not tx.is_transmitting

        # Cycle 3
        await tx.ptt_press()
        assert tx.is_transmitting
        await tx.ptt_release()
        assert not tx.is_transmitting


class TestPacketFormat:
    """Test packet format details for PTT commands."""

    def test_ptt_press_packet_size(self) -> None:
        """Verify PTT press packet has correct total size."""
        cmd_id, payload = build_key_press(KEY_PTT_PRESS)
        packet = build_packet(cmd_id, payload)

        # Packet structure: AB CD + len(2) + encrypted(cmd+prmLen+payload) + crc(2) + DC BA
        # For KEY_PRESS: cmd(2) + prmLen(2) + key_code(2) = 6 bytes encrypted
        # Total: 2 + 2 + 6 + 2 + 2 = 14 bytes
        assert len(packet) == 14

    def test_ptt_release_packet_size(self) -> None:
        """Verify PTT release packet has correct total size."""
        cmd_id, payload = build_key_press(KEY_PTT_RELEASE)
        packet = build_packet(cmd_id, payload)

        # Same structure as press
        assert len(packet) == 14

    def test_packet_starts_with_marker(self) -> None:
        """Verify packets start with correct marker."""
        cmd_id, payload = build_key_press(KEY_PTT_PRESS)
        packet = build_packet(cmd_id, payload)

        # Should start with AB CD
        assert packet[:2] == bytes([0xAB, 0xCD])

    def test_packet_ends_with_marker(self) -> None:
        """Verify packets end with correct marker."""
        cmd_id, payload = build_key_press(KEY_PTT_PRESS)
        packet = build_packet(cmd_id, payload)

        # Should end with DC BA
        assert packet[-2:] == bytes([0xDC, 0xBA])
