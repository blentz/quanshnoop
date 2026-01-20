"""
Async serial communication for UV-K5 radio.

This module provides non-blocking serial I/O using pyserial-asyncio,
designed to integrate with Tornado/Bokeh's asyncio-based event loop.

The async approach ensures that serial read/write operations never block
the main event loop, keeping the UI responsive.

Example:
    >>> import asyncio
    >>> from quanshnoop.radio.async_serial import AsyncSerialConnection
    >>>
    >>> async def main():
    ...     conn = AsyncSerialConnection("/dev/ttyUSB0")
    ...     await conn.connect()
    ...     # Read packets in background
    ...     async for cmd, payload in conn.read_packets():
    ...         print(f"Received: {cmd:04x}")
    ...     await conn.close()
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from typing import TYPE_CHECKING, Any

import serial_asyncio

from quanshnoop.radio.protocol import PacketParser, build_packet
from quanshnoop.radio.scan import ScanParams, build_scan_adjust_packet, build_scan_packet

if TYPE_CHECKING:
    from asyncio import StreamReader, StreamWriter

logger = logging.getLogger(__name__)


class AsyncSerialConnection:
    """
    Async serial connection to UV-K5 radio.

    Provides non-blocking read and write operations that integrate
    with the asyncio event loop (compatible with Tornado/Bokeh).

    Attributes:
        port: Serial port path (e.g., "/dev/ttyUSB0")
        baudrate: Serial baudrate (default 38400 for UV-K5)
        is_connected: Whether the connection is currently open
    """

    def __init__(
        self,
        port: str,
        baudrate: int = 38400,
        validate_crc: bool = False,
    ) -> None:
        """
        Initialize async serial connection.

        Args:
            port: Serial port path
            baudrate: Baud rate (default 38400)
            validate_crc: Whether to validate packet CRC (default False,
                as the radio firmware often sends placeholder CRC)
        """
        self.port = port
        self.baudrate = baudrate

        self._reader: StreamReader | None = None
        self._writer: StreamWriter | None = None
        self._parser = PacketParser(validate_crc=validate_crc)
        self._running = False
        self._read_task: asyncio.Task[None] | None = None

        # Packet callback for integration with Bokeh
        self._packet_callback: Callable[[int, bytes], None] | None = None

    @property
    def is_connected(self) -> bool:
        """Check if connection is open."""
        return self._writer is not None and not self._writer.is_closing()

    async def connect(self) -> None:
        """
        Open the serial connection.

        Raises:
            serial.SerialException: If port cannot be opened
            OSError: If port does not exist
        """
        if self.is_connected:
            logger.warning("Already connected to %s", self.port)
            return

        logger.info("Connecting to %s at %d baud", self.port, self.baudrate)

        self._reader, self._writer = await serial_asyncio.open_serial_connection(
            url=self.port,
            baudrate=self.baudrate,
        )

        self._parser.reset()
        logger.info("Connected to %s", self.port)

    async def close(self) -> None:
        """Close the serial connection and stop any read tasks."""
        self._running = False

        if self._read_task and not self._read_task.done():
            self._read_task.cancel()
            try:
                await self._read_task
            except asyncio.CancelledError:
                pass
            self._read_task = None

        if self._writer:
            self._writer.close()
            try:
                await self._writer.wait_closed()
            except OSError:
                pass  # Ignore OS-level errors during close (e.g., port already closed)
            self._writer = None
            self._reader = None

        self._parser.reset()
        logger.info("Disconnected from %s", self.port)

    async def write(self, data: bytes) -> None:
        """
        Write data to the serial port (non-blocking).

        Args:
            data: Raw bytes to send

        Raises:
            ConnectionError: If not connected
        """
        if not self._writer:
            raise ConnectionError("Not connected")

        self._writer.write(data)
        await self._writer.drain()

    async def send_packet(self, command: int, payload: bytes = b"") -> None:
        """
        Build and send a protocol packet.

        Args:
            command: Command code (e.g., 0x0808 for scan)
            payload: Payload bytes (default empty)

        Raises:
            ConnectionError: If not connected
        """
        packet = build_packet(command, payload)
        await self.write(packet)
        logger.debug("Sent packet: cmd=0x%04x, payload=%d bytes", command, len(payload))

    async def read_packets(self) -> AsyncIterator[tuple[int, bytes]]:
        """
        Async generator that yields parsed packets.

        Continuously reads from serial port and yields (command, payload)
        tuples as complete packets are received.

        Yields:
            Tuple of (command: int, payload: bytes) for each packet

        Raises:
            ConnectionError: If not connected
        """
        if not self._reader:
            raise ConnectionError("Not connected")

        self._running = True
        logger.info("Starting packet read loop")

        try:
            while self._running:
                try:
                    # Read available data (non-blocking, returns when data available)
                    data = await self._reader.read(1024)

                    if not data:
                        # EOF - connection closed
                        logger.warning("Serial connection closed (EOF)")
                        break

                    # Feed to parser and yield any complete packets
                    packets = self._parser.feed(data)
                    for cmd, payload in packets:
                        yield cmd, payload

                except asyncio.CancelledError:
                    logger.info("Packet read loop cancelled")
                    raise
                except OSError as e:
                    logger.warning("Serial read error: %s", e)
                    await asyncio.sleep(0.1)  # Brief pause before retry

        finally:
            self._running = False
            logger.info("Packet read loop stopped")

    def start_reading(
        self,
        callback: Callable[[int, bytes], None],
    ) -> None:
        """
        Start background packet reading with callback.

        This method starts a background task that reads packets and
        calls the provided callback for each one. Use this for integration
        with Bokeh's event-driven model.

        Args:
            callback: Function to call with (command, payload) for each packet

        Raises:
            ConnectionError: If not connected
            RuntimeError: If already reading
        """
        if not self._reader:
            raise ConnectionError("Not connected")

        if self._read_task and not self._read_task.done():
            raise RuntimeError("Already reading")

        self._packet_callback = callback
        self._read_task = asyncio.create_task(self._read_loop())
        logger.info("Started background packet reading")

    def stop_reading(self) -> None:
        """Stop background packet reading."""
        self._running = False
        if self._read_task and not self._read_task.done():
            self._read_task.cancel()
        logger.info("Stopped background packet reading")

    async def _read_loop(self) -> None:
        """Internal read loop for callback-based reading."""
        try:
            async for cmd, payload in self.read_packets():
                if self._packet_callback:
                    try:
                        self._packet_callback(cmd, payload)
                    except Exception:  # Callback exceptions shouldn't crash read loop
                        logger.exception("Packet callback raised exception")
        except asyncio.CancelledError:
            pass
        except OSError as e:
            logger.error("Read loop terminated due to OS error: %s", e)

    def reset_parser(self) -> None:
        """Reset the packet parser buffer (use after frequency change)."""
        self._parser.reset()

    async def flush_input(self) -> None:
        """
        Flush/discard any pending input data.

        When the background read loop is running, we can't directly read from
        the serial port (would conflict). Instead, we just reset the parser
        which discards any partial packet data. The read loop will continue
        receiving data, but the parser will start fresh looking for new packets.

        This is safe because:
        1. Old partial packets are discarded via parser reset
        2. New complete packets will be parsed normally
        3. Any stale data from the old frequency will be discarded as the
           parser looks for valid packet headers
        """
        self._parser.reset()
        logger.debug("Flushed parser buffer (reset)")

    async def send_scan_command(self, params: ScanParams, *, use_adjust: bool = False) -> None:
        """
        Send a scan command to the radio (non-blocking).

        Flushes the input buffer and parser before sending to clear stale data.

        Args:
            params: Scan parameters
            use_adjust: If True, use CMD_SCAN_ADJUST instead of CMD_SCAN
        """
        if use_adjust:
            packet = build_scan_adjust_packet(params)
        else:
            packet = build_scan_packet(params)

        await self.flush_input()
        await self.write(packet)
        logger.debug(
            "Sent scan command: center=%d Hz, step=%d Hz, steps=%d, adjust=%s",
            params.center_hz,
            params.step_hz,
            params.steps,
            use_adjust,
        )

    async def send_key_press(self, key_code: int) -> None:
        """
        Send a key press command to the radio.

        Args:
            key_code: Key code (e.g., 13 for menu, 19 for exit)
        """
        from quanshnoop.radio.commands import build_key_press

        cmd_id, payload = build_key_press(key_code)
        packet = build_packet(cmd_id, payload)
        await self.write(packet)
        logger.debug("Sent key press: %d", key_code)
