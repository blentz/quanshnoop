"""
Tests for XVFO Hardware Mode functionality.

This test suite provides comprehensive coverage of the HardwareMode class:
- Command builders for enter/exit hardware mode
- Context manager enter/exit flow
- Error handling and edge cases
- Auto-exit on exception
- Mock-based testing without hardware requirements
"""

import contextlib
from unittest.mock import AsyncMock, patch

import pytest

from quanshnoop.radio.commands import (
    CMD_ENTER_HARDWARE_MODE,
    CMD_EXIT_HARDWARE_MODE,
    build_enter_hardware_mode,
    build_exit_hardware_mode,
)
from quanshnoop.radio.connection import RadioConnection
from quanshnoop.radio.hardware_mode import HardwareMode
from quanshnoop.radio.protocol import build_packet


class TestBuildEnterHardwareMode:
    """Test enter hardware mode command builder."""

    def test_build_enter_hardware_mode_basic(self) -> None:
        """Build enter hardware mode command returns correct tuple."""
        cmd_id, payload = build_enter_hardware_mode()

        assert cmd_id == CMD_ENTER_HARDWARE_MODE
        assert payload == b""

    def test_build_enter_hardware_mode_command_id(self) -> None:
        """Verify command ID matches specification (0x0870)."""
        cmd_id, _ = build_enter_hardware_mode()
        assert cmd_id == 0x0870

    def test_build_enter_hardware_mode_empty_payload(self) -> None:
        """Enter hardware mode command has no payload."""
        _, payload = build_enter_hardware_mode()
        assert len(payload) == 0

    def test_build_enter_hardware_mode_idempotent(self) -> None:
        """Multiple calls return identical results."""
        result1 = build_enter_hardware_mode()
        result2 = build_enter_hardware_mode()

        assert result1 == result2
        assert result1[0] == CMD_ENTER_HARDWARE_MODE
        assert result1[1] == b""


class TestBuildExitHardwareMode:
    """Test exit hardware mode command builder."""

    def test_build_exit_hardware_mode_basic(self) -> None:
        """Build exit hardware mode command returns correct tuple."""
        cmd_id, payload = build_exit_hardware_mode()

        assert cmd_id == CMD_EXIT_HARDWARE_MODE
        assert payload == b""

    def test_build_exit_hardware_mode_command_id(self) -> None:
        """Verify command ID matches specification (0x0871)."""
        cmd_id, _ = build_exit_hardware_mode()
        assert cmd_id == 0x0871

    def test_build_exit_hardware_mode_empty_payload(self) -> None:
        """Exit hardware mode command has no payload."""
        _, payload = build_exit_hardware_mode()
        assert len(payload) == 0

    def test_build_exit_hardware_mode_idempotent(self) -> None:
        """Multiple calls return identical results."""
        result1 = build_exit_hardware_mode()
        result2 = build_exit_hardware_mode()

        assert result1 == result2
        assert result1[0] == CMD_EXIT_HARDWARE_MODE
        assert result1[1] == b""


class TestHardwareModeInit:
    """Test HardwareMode initialization."""

    @pytest.mark.asyncio
    async def test_init_with_connected_radio(self, mock_serial_streams) -> None:
        """HardwareMode should initialize with connected radio."""
        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            hw_mode = HardwareMode(conn)

            assert hw_mode.serial is conn
            assert hw_mode.timeout == 1.0
            assert not hw_mode.is_active

    @pytest.mark.asyncio
    async def test_init_with_custom_timeout(self, mock_serial_streams) -> None:
        """HardwareMode should accept custom timeout."""
        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            hw_mode = HardwareMode(conn, timeout=5.0)

            assert hw_mode.timeout == 5.0

    def test_init_with_disconnected_radio(self) -> None:
        """HardwareMode should raise ValueError if radio not connected."""
        conn = RadioConnection()

        with pytest.raises(ValueError, match="RadioConnection must be connected"):
            HardwareMode(conn)

    @pytest.mark.asyncio
    async def test_init_is_active_false(self, mock_serial_streams) -> None:
        """HardwareMode should initialize with is_active=False."""
        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            hw_mode = HardwareMode(conn)

            assert not hw_mode.is_active
            assert not hw_mode._active


class TestHardwareModeEnter:
    """Test entering hardware mode."""

    @pytest.mark.asyncio
    async def test_enter_success(self, mock_serial_streams) -> None:
        """Enter should send CMD_ENTER_HARDWARE_MODE and mark active."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # Feed response for enter command
            response = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            mock_reader.feed_data(response)

            hw_mode = HardwareMode(conn)
            await hw_mode.enter()

            # Verify command was sent
            written_data = mock_writer.get_written_data()
            expected_packet = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            assert expected_packet in written_data

            # Verify active state
            assert hw_mode.is_active

    @pytest.mark.asyncio
    async def test_enter_twice_raises_error(self, mock_serial_streams) -> None:
        """Entering hardware mode twice should raise ValueError."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # Feed response
            response = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            mock_reader.feed_data(response)

            hw_mode = HardwareMode(conn)
            await hw_mode.enter()

            # Try to enter again
            with pytest.raises(ValueError, match="Already in hardware mode"):
                await hw_mode.enter()

    @pytest.mark.asyncio
    async def test_enter_no_response_raises_error(self, mock_serial_streams) -> None:
        """Enter should raise RuntimeError if no response from radio."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # Don't feed response - will timeout
            hw_mode = HardwareMode(conn, timeout=0.1)

            with pytest.raises(RuntimeError, match="No response from radio"):
                await hw_mode.enter()

            # Should not be active
            assert not hw_mode.is_active

    @pytest.mark.asyncio
    async def test_enter_sets_active_flag(self, mock_serial_streams) -> None:
        """Enter should set _active flag to True."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            response = build_packet(CMD_ENTER_HARDWARE_MODE, b"ok")
            mock_reader.feed_data(response)

            hw_mode = HardwareMode(conn)
            assert not hw_mode._active

            await hw_mode.enter()

            assert hw_mode._active
            assert hw_mode.is_active


class TestHardwareModeExit:
    """Test exiting hardware mode."""

    @pytest.mark.asyncio
    async def test_exit_success(self, mock_serial_streams) -> None:
        """Exit should send CMD_EXIT_HARDWARE_MODE and mark inactive."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # Enter first
            enter_response = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_response)

            hw_mode = HardwareMode(conn)
            await hw_mode.enter()
            assert hw_mode.is_active

            # Now exit
            exit_response = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            mock_reader.feed_data(exit_response)

            await hw_mode.exit()

            # Verify exit command was sent
            written_data = mock_writer.get_written_data()
            expected_packet = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            assert expected_packet in written_data

            # Verify inactive state
            assert not hw_mode.is_active

    @pytest.mark.asyncio
    async def test_exit_without_enter(self, mock_serial_streams) -> None:
        """Exit should work even if never entered (idempotent)."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # Feed exit response (though we won't use it)
            exit_response = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            mock_reader.feed_data(exit_response)

            hw_mode = HardwareMode(conn)
            assert not hw_mode.is_active

            # Should not raise
            await hw_mode.exit()

            assert not hw_mode.is_active

    @pytest.mark.asyncio
    async def test_exit_clears_active_flag(self, mock_serial_streams) -> None:
        """Exit should set _active flag to False."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # Enter
            enter_resp = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_resp)
            hw_mode = HardwareMode(conn)
            await hw_mode.enter()

            # Exit
            exit_resp = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            mock_reader.feed_data(exit_resp)
            await hw_mode.exit()

            assert not hw_mode._active
            assert not hw_mode.is_active

    @pytest.mark.asyncio
    async def test_exit_clears_flag_even_on_send_failure(self, mock_serial_streams) -> None:
        """Exit should clear active flag even if send fails."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # Enter
            enter_resp = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_resp)
            hw_mode = HardwareMode(conn)
            await hw_mode.enter()
            assert hw_mode.is_active

            # Make send_and_receive fail
            conn.send_and_receive = AsyncMock(side_effect=Exception("Send failed"))

            # Exit should still clear flag
            with contextlib.suppress(Exception):
                await hw_mode.exit()

            # Flag should still be cleared
            assert not hw_mode._active


class TestHardwareModeContextManager:
    """Test HardwareMode as async context manager."""

    @pytest.mark.asyncio
    async def test_context_manager_enter_exit(self, mock_serial_streams) -> None:
        """Context manager should enter on __aenter__ and exit on __aexit__."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # Feed responses
            enter_resp = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            exit_resp = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_resp + exit_resp)

            async with HardwareMode(conn) as hw:
                # Should be active inside context
                assert hw.is_active

            # Should be inactive after context
            assert not hw.is_active

    @pytest.mark.asyncio
    async def test_context_manager_returns_self(self, mock_serial_streams) -> None:
        """Context manager should return self on __aenter__."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            enter_resp = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            exit_resp = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_resp + exit_resp)

            hw_mode = HardwareMode(conn)
            async with hw_mode as hw:
                # Should return same instance
                assert hw is hw_mode

    @pytest.mark.asyncio
    async def test_context_manager_exit_on_exception(self, mock_serial_streams) -> None:
        """Context manager should exit even if exception occurs."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            enter_resp = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            exit_resp = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_resp + exit_resp)

            hw_mode = None
            try:
                async with HardwareMode(conn) as hw_mode:
                    assert hw_mode.is_active
                    raise ValueError("Test exception")
            except ValueError:
                pass

            # Should have exited despite exception
            assert hw_mode is not None
            assert not hw_mode.is_active

    @pytest.mark.asyncio
    async def test_context_manager_multiple_uses(self, mock_serial_streams) -> None:
        """Context manager should work for multiple enter/exit cycles."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # First cycle
            enter_resp1 = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            exit_resp1 = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_resp1 + exit_resp1)

            async with HardwareMode(conn) as hw:
                assert hw.is_active

            # Second cycle
            enter_resp2 = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            exit_resp2 = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_resp2 + exit_resp2)

            async with HardwareMode(conn) as hw:
                assert hw.is_active


class TestHardwareModeIsActive:
    """Test is_active property."""

    @pytest.mark.asyncio
    async def test_is_active_initially_false(self, mock_serial_streams) -> None:
        """is_active should be False initially."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            hw_mode = HardwareMode(conn)
            assert not hw_mode.is_active

    @pytest.mark.asyncio
    async def test_is_active_true_after_enter(self, mock_serial_streams) -> None:
        """is_active should be True after enter()."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            enter_resp = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_resp)

            hw_mode = HardwareMode(conn)
            await hw_mode.enter()

            assert hw_mode.is_active

    @pytest.mark.asyncio
    async def test_is_active_false_after_exit(self, mock_serial_streams) -> None:
        """is_active should be False after exit()."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            enter_resp = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            exit_resp = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_resp + exit_resp)

            hw_mode = HardwareMode(conn)
            await hw_mode.enter()
            await hw_mode.exit()

            assert not hw_mode.is_active


class TestHardwareModeEdgeCases:
    """Test edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_enter_with_different_response_payload(self, mock_serial_streams) -> None:
        """Enter should accept various response payloads."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # Response with arbitrary payload
            resp = build_packet(CMD_ENTER_HARDWARE_MODE, b"\\x01\\x02\\x03")
            mock_reader.feed_data(resp)

            hw_mode = HardwareMode(conn)
            await hw_mode.enter()

            # Should still mark as active
            assert hw_mode.is_active

    @pytest.mark.asyncio
    async def test_commands_produce_valid_packets(self, mock_serial_streams) -> None:
        """Verify commands produce valid protocol packets."""

        mock_reader, mock_writer = mock_serial_streams

        with patch(
            "quanshnoop.radio.connection.open_serial_connection",
            return_value=(mock_reader, mock_writer),
        ):
            conn = RadioConnection()
            await conn.connect()

            # Feed responses
            enter_resp = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            exit_resp = build_packet(CMD_EXIT_HARDWARE_MODE, b"")
            mock_reader.feed_data(enter_resp + exit_resp)

            hw_mode = HardwareMode(conn)
            await hw_mode.enter()
            await hw_mode.exit()

            # Verify packets are valid
            written_data = mock_writer.get_written_data()

            # Should contain both enter and exit packets
            enter_packet = build_packet(CMD_ENTER_HARDWARE_MODE, b"")
            exit_packet = build_packet(CMD_EXIT_HARDWARE_MODE, b"")

            assert enter_packet in written_data
            assert exit_packet in written_data


class TestCommandConstants:
    """Test hardware mode command constant values."""

    def test_command_id_values(self) -> None:
        """Verify command IDs match specification."""
        assert CMD_ENTER_HARDWARE_MODE == 0x0870
        assert CMD_EXIT_HARDWARE_MODE == 0x0871

    def test_command_ids_sequential(self) -> None:
        """Verify exit command ID is enter + 1."""
        assert CMD_EXIT_HARDWARE_MODE == CMD_ENTER_HARDWARE_MODE + 1
