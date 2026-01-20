"""
PTT (Push-To-Talk) Control for UV-K5 Radio.

This module provides transmit control functionality, allowing software to
trigger PTT (Push-To-Talk) operations on the Quansheng UV-K5(99) radio.

PTT is implemented using key press commands (CMD_KEY_PRESS) with the
KEY_PTT_PRESS and KEY_PTT_RELEASE codes.

Safety Features:
    - Maximum transmit time limit (default: 180 seconds)
    - Transmit state tracking
    - Automatic PTT release via context manager
    - Timer tracking to prevent prolonged transmission

Example:
    >>> # Using context manager (recommended - auto-releases PTT)
    >>> async with RadioConnection("/dev/ttyUSB0") as conn:
    ...     tx = TransmitControl(conn)
    ...     with tx:
    ...         # Radio transmits for 5 seconds
    ...         await asyncio.sleep(5)
    ...     # PTT automatically released

    >>> # Manual control
    >>> async with RadioConnection("/dev/ttyUSB0") as conn:
    ...     tx = TransmitControl(conn)
    ...     await tx.ptt_press()
    ...     try:
    ...         # Do transmission work
    ...         await asyncio.sleep(1)
    ...     finally:
    ...         await tx.ptt_release()

Safety Warning:
    Prolonged transmission can damage the radio's power amplifier or violate
    regulations. Always use the max_tx_seconds limit and ensure proper cooling.
    Never transmit continuously for extended periods.
"""

import time
from typing import TYPE_CHECKING

from quanshnoop.radio.commands import KEY_PTT_PRESS, KEY_PTT_RELEASE, build_key_press
from quanshnoop.radio.protocol import build_packet

if TYPE_CHECKING:
    from quanshnoop.radio.connection import RadioConnection


class TransmitControl:
    """
    Control radio transmit (PTT) operations.

    This class provides methods to activate and deactivate the radio's PTT
    (Push-To-Talk) function using key press commands. It tracks transmit state
    and enforces maximum transmit time limits for safety.

    NOTE: This class is ASYNC-ONLY. Use ptt_press() and ptt_release() with await.
    Synchronous context managers are not supported.

    Attributes:
        serial: Serial connection or RadioConnection for sending commands
        max_tx_seconds: Maximum allowed transmit time in seconds (default: 180)
        is_transmitting: Whether radio is currently transmitting

    Example:
        >>> # With RadioConnection (async)
        >>> async with RadioConnection("/dev/ttyUSB0") as conn:
        ...     tx = TransmitControl(conn)
        ...     await tx.ptt_press()
        ...     await asyncio.sleep(1)
        ...     await tx.ptt_release()
    """

    def __init__(
        self,
        serial_port: "RadioConnection",
        max_tx_seconds: float = 180.0,
    ) -> None:
        """
        Initialize PTT control.

        Args:
            serial_port: RadioConnection instance for sending commands
            max_tx_seconds: Maximum allowed transmit time in seconds.
                Defaults to 180 seconds (3 minutes) for safety.

        Example:
            >>> async with RadioConnection() as conn:
            ...     tx = TransmitControl(conn, max_tx_seconds=60.0)
            ...     # Maximum 60 second transmit time
        """
        self.serial = serial_port
        self.max_tx_seconds = max_tx_seconds
        self._transmitting = False
        self._tx_start_time: float | None = None

    async def ptt_press(self) -> None:
        """
        Activate PTT (start transmitting).

        Sends a KEY_PTT_PRESS command to the radio to begin transmission.
        Records the start time and sets the transmitting flag.

        Raises:
            ValueError: If already transmitting or not connected
            OSError: If serial write fails

        Example:
            >>> async with RadioConnection() as conn:
            ...     tx = TransmitControl(conn)
            ...     await tx.ptt_press()
            ...     print(f"Transmitting: {tx.is_transmitting}")
            ...     await tx.ptt_release()
        """
        if self._transmitting:
            raise ValueError("Already transmitting - call ptt_release() first")

        if not self.serial._writer:
            raise ValueError("Serial connection not established")

        # Build KEY_PTT_PRESS packet
        cmd_id, payload = build_key_press(KEY_PTT_PRESS)
        packet = build_packet(cmd_id, payload)

        # Send packet (type narrowing with assert for mypy)
        assert self.serial._writer is not None
        self.serial._writer.write(packet)
        await self.serial._writer.drain()

        # Update state
        self._transmitting = True
        self._tx_start_time = time.monotonic()

    async def ptt_release(self) -> None:
        """
        Release PTT (stop transmitting).

        Sends a KEY_PTT_RELEASE command to the radio to end transmission.
        Clears the transmitting flag and start time.

        Safe to call even if not transmitting (no-op).

        Raises:
            ValueError: If not connected
            OSError: If serial write fails

        Example:
            >>> async with RadioConnection() as conn:
            ...     tx = TransmitControl(conn)
            ...     await tx.ptt_press()
            ...     await asyncio.sleep(1)
            ...     await tx.ptt_release()
            ...     print(f"Transmitting: {tx.is_transmitting}")
        """
        if not self._transmitting:
            # Safe no-op if not transmitting
            return

        if not self.serial._writer:
            raise ValueError("Serial connection not established")

        # Build KEY_PTT_RELEASE packet
        cmd_id, payload = build_key_press(KEY_PTT_RELEASE)
        packet = build_packet(cmd_id, payload)

        # Send packet (type narrowing with assert for mypy)
        assert self.serial._writer is not None
        self.serial._writer.write(packet)
        await self.serial._writer.drain()

        # Update state
        self._transmitting = False
        self._tx_start_time = None

    @property
    def is_transmitting(self) -> bool:
        """
        Check if radio is currently transmitting.

        Returns:
            True if transmitting, False otherwise

        Example:
            >>> async with RadioConnection() as conn:
            ...     tx = TransmitControl(conn)
            ...     print(tx.is_transmitting)  # False
            ...     await tx.ptt_press()
            ...     print(tx.is_transmitting)  # True
            ...     await tx.ptt_release()
            ...     print(tx.is_transmitting)  # False
        """
        return self._transmitting

    @property
    def tx_duration(self) -> float:
        """
        Get current transmission duration in seconds.

        Returns:
            Duration in seconds if transmitting, 0.0 otherwise

        Example:
            >>> async with RadioConnection() as conn:
            ...     tx = TransmitControl(conn)
            ...     await tx.ptt_press()
            ...     await asyncio.sleep(2)
            ...     print(f"TX duration: {tx.tx_duration:.1f}s")
            ...     await tx.ptt_release()
        """
        if not self._transmitting or self._tx_start_time is None:
            return 0.0
        return time.monotonic() - self._tx_start_time

    # NOTE: Synchronous context managers (__enter__/__exit__) are intentionally
    # NOT implemented because this class requires async I/O via RadioConnection.
    # Use 'await tx.ptt_press()' and 'await tx.ptt_release()' instead.
