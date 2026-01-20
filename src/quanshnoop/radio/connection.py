"""
Async serial connection manager for UV-K5 radio communication.

This module provides an asynchronous interface for communicating with the
Quansheng UV-K5(99) radio over a serial connection using pyserial-asyncio.

The RadioConnection class handles:
- Opening and closing serial connections
- Sending command packets to the radio
- Receiving and parsing response packets
- Timeout handling for receive operations
- Connection state tracking

Example:
    >>> async with RadioConnection("/dev/ttyUSB0") as conn:
    ...     await conn.send_command(0x0527, b"")
    ...     result = await conn.receive_packet(timeout=2.0)
    ...     if result:
    ...         cmd, payload = result
    ...         print(f"Received: 0x{cmd:04x}")

Thread Safety:
    This class is NOT thread-safe. It should be used within a single asyncio
    task. If you need concurrent access, use appropriate asyncio synchronization
    primitives (Lock, etc.) in the calling code.

Connection Lifecycle:
    - Call connect() to open the serial port
    - Use send_command(), receive_packet(), or send_and_receive()
    - Call disconnect() to close the port
    - Or use as async context manager for automatic cleanup
"""

import asyncio
import logging
from typing import Self

import serial
from serial_asyncio import open_serial_connection

from quanshnoop.radio.protocol import PacketParser, build_packet

logger = logging.getLogger(__name__)


class RadioConnection:
    """
    Async serial connection to UV-K5 radio.

    This class manages a serial connection to the radio and provides async
    methods for sending commands and receiving responses using the UV-K5
    packet protocol.

    Attributes:
        port: Serial port device path (e.g., "/dev/ttyUSB0")
        baudrate: Serial baud rate (default: 38400 for UV-K5)
        timeout: Default read timeout in seconds
        is_connected: Whether the serial port is currently open

    Example:
        >>> # Using context manager (recommended)
        >>> async with RadioConnection("/dev/ttyUSB0") as conn:
        ...     await conn.send_command(0x0527, b"")
        ...     result = await conn.receive_packet()
        ...
        >>> # Manual lifecycle management
        >>> conn = RadioConnection("/dev/ttyUSB0")
        >>> await conn.connect()
        >>> try:
        ...     await conn.send_command(0x0527, b"")
        ... finally:
        ...     await conn.disconnect()
    """

    def __init__(
        self,
        port: str = "/dev/ttyUSB0",
        baudrate: int = 38400,
        timeout: float = 1.0,
    ) -> None:
        """
        Initialize radio connection.

        Args:
            port: Serial port device path (default: /dev/ttyUSB0)
            baudrate: Serial baud rate (default: 38400, standard for UV-K5)
            timeout: Default timeout for receive operations in seconds
        """
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout

        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._parser = PacketParser()

    @property
    def is_connected(self) -> bool:
        """
        Check if serial connection is open.

        Returns:
            True if connected, False otherwise
        """
        return self._writer is not None and not self._writer.is_closing()

    async def connect(self) -> None:
        """
        Open serial connection to the radio.

        Opens the serial port with configured parameters and initializes
        the packet parser.

        Raises:
            serial.SerialException: If port cannot be opened (device not found,
                permission denied, port already open, etc.)
            ValueError: If already connected

        Example:
            >>> conn = RadioConnection("/dev/ttyUSB0")
            >>> await conn.connect()
            >>> # Use connection...
            >>> await conn.disconnect()
        """
        if self.is_connected:
            raise ValueError("Already connected")

        logger.info("Opening serial connection to %s at %d baud", self.port, self.baudrate)

        try:
            # Open serial connection using pyserial-asyncio
            self._reader, self._writer = await open_serial_connection(
                url=self.port,
                baudrate=self.baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
            )

            # Reset parser to clear any stale state
            self._parser.reset()

            logger.info("Serial connection established")

        except serial.SerialException as e:
            logger.error("Failed to open serial port %s: %s", self.port, e)
            self._reader = None
            self._writer = None
            raise

    async def disconnect(self) -> None:
        """
        Close serial connection to the radio.

        Closes the serial port and cleans up resources. Safe to call multiple
        times or when not connected.

        Example:
            >>> conn = RadioConnection()
            >>> await conn.connect()
            >>> await conn.disconnect()
            >>> # Safe to call again
            >>> await conn.disconnect()
        """
        if not self._writer:
            logger.debug("disconnect() called but not connected")
            return

        logger.info("Closing serial connection to %s", self.port)

        try:
            # Close the writer (also closes underlying serial port)
            self._writer.close()
            await self._writer.wait_closed()
        except Exception as e:
            logger.warning("Error during disconnect: %s", e)
        finally:
            self._reader = None
            self._writer = None
            self._parser.reset()

        logger.info("Serial connection closed")

    async def send_command(self, command: int, payload: bytes = b"") -> None:
        """
        Send a command packet to the radio.

        Builds a packet with the specified command and payload, then transmits
        it over the serial connection.

        Args:
            command: 16-bit command code (e.g., 0x0527 for spectrum scan)
            payload: Optional payload data (default: empty)

        Raises:
            ValueError: If not connected or invalid command/payload
            OSError: If write to serial port fails

        Example:
            >>> async with RadioConnection() as conn:
            ...     # Send spectrum scan command
            ...     await conn.send_command(0x0527, b"")
            ...     # Send EEPROM read command
            ...     await conn.send_command(0x051B, b"\\x00\\x10\\x00\\x80")
        """
        if not self.is_connected:
            raise ValueError("Not connected")

        logger.debug("Sending command 0x%04x with %d byte payload", command, len(payload))

        # Build packet using protocol module
        packet = build_packet(command, payload)

        # Write to serial port
        assert self._writer is not None  # Type narrowing for mypy
        self._writer.write(packet)
        await self._writer.drain()

        logger.debug("Sent %d bytes", len(packet))

    async def receive_packet(self, timeout: float | None = None) -> tuple[int, bytes] | None:
        """
        Receive and parse a packet from the radio.

        Reads data from the serial port and uses the streaming packet parser
        to extract complete, valid packets. Returns the first complete packet
        found.

        Args:
            timeout: Timeout in seconds (default: use instance timeout).
                    Use None to wait indefinitely.

        Returns:
            Tuple of (command, payload) if valid packet received within timeout.
            None if timeout occurs or connection is closed.

        Raises:
            ValueError: If not connected
            asyncio.CancelledError: If operation is cancelled

        Example:
            >>> async with RadioConnection() as conn:
            ...     await conn.send_command(0x0527, b"")
            ...     result = await conn.receive_packet(timeout=2.0)
            ...     if result:
            ...         cmd, payload = result
            ...         print(f"Received command: 0x{cmd:04x}")
            ...     else:
            ...         print("Timeout or connection closed")
        """
        if not self.is_connected:
            raise ValueError("Not connected")

        # Use instance timeout if not specified
        if timeout is None:
            timeout = self.timeout

        logger.debug("Waiting for packet (timeout=%.1fs)", timeout)

        try:
            # Read data with timeout
            result = await asyncio.wait_for(
                self._receive_packet_internal(), timeout=timeout
            )
            if result:
                cmd, payload = result
                logger.debug("Received command 0x%04x with %d byte payload", cmd, len(payload))
            else:
                logger.debug("Connection closed while waiting for packet")
            return result

        except TimeoutError:
            logger.debug("Receive timeout after %.1fs", timeout)
            return None

    async def _receive_packet_internal(self) -> tuple[int, bytes] | None:
        """
        Internal method to receive packet without timeout.

        Continuously reads from serial port and feeds data to the parser
        until a complete packet is extracted.

        Returns:
            Tuple of (command, payload) or None if connection closed
        """
        assert self._reader is not None  # Type narrowing for mypy

        while True:
            # Read available data from serial port
            # read() will return empty bytes if connection is closed
            data = await self._reader.read(1024)

            if not data:
                # Connection closed
                logger.debug("Connection closed (read returned empty)")
                return None

            # Feed data to parser
            packets = self._parser.feed(data)

            # Return first complete packet found
            if packets:
                return packets[0]

            # If no complete packet yet, continue reading

    async def send_and_receive(
        self,
        command: int,
        payload: bytes = b"",
        timeout: float | None = None,
    ) -> tuple[int, bytes] | None:
        """
        Send command and wait for response.

        Convenience method that combines send_command() and receive_packet()
        into a single operation.

        Args:
            command: 16-bit command code
            payload: Optional payload data
            timeout: Timeout for receive in seconds (default: use instance timeout)

        Returns:
            Tuple of (response_command, response_payload) if response received.
            None if timeout or connection closed.

        Raises:
            ValueError: If not connected or invalid command/payload
            OSError: If write fails
            asyncio.CancelledError: If operation is cancelled

        Example:
            >>> async with RadioConnection() as conn:
            ...     result = await conn.send_and_receive(0x0527, b"", timeout=2.0)
            ...     if result:
            ...         cmd, payload = result
            ...         print(f"Response: 0x{cmd:04x}")
        """
        await self.send_command(command, payload)
        return await self.receive_packet(timeout)

    async def __aenter__(self) -> Self:
        """
        Async context manager entry.

        Opens the serial connection when entering the context.

        Returns:
            Self for use in context

        Example:
            >>> async with RadioConnection("/dev/ttyUSB0") as conn:
            ...     await conn.send_command(0x0527, b"")
        """
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object | None,
    ) -> None:
        """
        Async context manager exit.

        Closes the serial connection when exiting the context, regardless
        of whether an exception occurred.

        Args:
            exc_type: Exception type if exception occurred
            exc_val: Exception value if exception occurred
            exc_tb: Exception traceback if exception occurred
        """
        await self.disconnect()
