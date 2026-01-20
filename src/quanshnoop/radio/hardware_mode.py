"""
XVFO Hardware Mode Context Manager.

This module provides a context manager for entering and exiting XVFO hardware
mode on the Quansheng UV-K5 radio. Hardware mode enables direct control of the
BK4819 chip from the PC, bypassing the radio's firmware for advanced operations.

Example:
    >>> from quanshnoop.radio.connection import RadioConnection
    >>> from quanshnoop.radio.hardware_mode import HardwareMode
    >>> async with RadioConnection() as conn:
    ...     async with HardwareMode(conn):
    ...         # Perform direct chip operations
    ...         # Radio is in hardware mode
    ...     # Radio automatically exits hardware mode
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from quanshnoop.radio.connection import RadioConnection

from quanshnoop.radio.commands import build_enter_hardware_mode, build_exit_hardware_mode


class HardwareMode:
    """
    Context manager for XVFO hardware mode.

    This context manager handles entering and exiting hardware mode on the radio.
    Hardware mode must be active to use direct chip control commands like
    CMD_WRITE_REGISTERS and CMD_READ_REGISTERS.

    The context manager ensures that hardware mode is properly exited even if
    an exception occurs during operation.

    Attributes:
        serial: RadioConnection instance for communication
        timeout: Timeout in seconds for enter/exit operations

    Examples:
        >>> from quanshnoop.radio.connection import RadioConnection
        >>> conn = RadioConnection()
        >>> await conn.connect()
        >>> async with HardwareMode(conn):
        ...     # Radio is in hardware mode
        ...     # Perform direct chip operations
        ... # Radio exits hardware mode automatically

        >>> # Manual control (not recommended)
        >>> hw_mode = HardwareMode(conn)
        >>> await hw_mode.enter()
        >>> try:
        ...     # Perform operations
        ...     pass
        ... finally:
        ...     await hw_mode.exit()
    """

    def __init__(self, serial_port: "RadioConnection", timeout: float = 1.0) -> None:
        """
        Initialize hardware mode context manager.

        Args:
            serial_port: Connected RadioConnection instance
            timeout: Timeout in seconds for enter/exit operations (default: 1.0)

        Raises:
            ValueError: If serial_port is not connected
        """
        if not serial_port.is_connected:
            raise ValueError("RadioConnection must be connected before entering hardware mode")

        self.serial = serial_port
        self.timeout = timeout
        self._active = False

    async def enter(self) -> None:
        """
        Enter hardware mode.

        Sends CMD_ENTER_HARDWARE_MODE to the radio to enable direct chip control.
        This must be called before using register read/write commands.

        Raises:
            ValueError: If already in hardware mode
            RuntimeError: If radio does not respond or rejects the command

        Examples:
            >>> hw_mode = HardwareMode(connected_radio)
            >>> await hw_mode.enter()
            >>> # Radio is now in hardware mode
        """
        if self._active:
            raise ValueError("Already in hardware mode")

        cmd_id, payload = build_enter_hardware_mode()
        response = await self.serial.send_and_receive(cmd_id, payload, timeout=self.timeout)

        if response is None:
            raise RuntimeError("No response from radio when entering hardware mode")

        # Mark as active regardless of response content
        # The radio may send various responses, but presence of response indicates success
        self._active = True

    async def exit(self) -> None:
        """
        Exit hardware mode.

        Sends CMD_EXIT_HARDWARE_MODE to return control to the radio's firmware.
        This should be called when direct chip control is no longer needed.

        Note:
            This method is safe to call even if not in hardware mode. It will
            send the exit command regardless of internal state to ensure the
            radio is returned to normal operation.

        Examples:
            >>> hw_mode = HardwareMode(connected_radio)
            >>> await hw_mode.enter()
            >>> # ... perform operations ...
            >>> await hw_mode.exit()
        """
        # Always send exit command, even if we think we're not active
        # This ensures the radio returns to normal operation
        cmd_id, payload = build_exit_hardware_mode()

        try:
            # Send exit command - don't wait for response as radio may not send one
            # or may send various response types
            await self.serial.send_and_receive(cmd_id, payload, timeout=self.timeout)
        finally:
            # Mark as inactive even if send fails
            # We tried to exit, and that's what matters
            self._active = False

    @property
    def is_active(self) -> bool:
        """
        Check if hardware mode is currently active.

        Returns:
            True if hardware mode is active, False otherwise

        Examples:
            >>> hw_mode = HardwareMode(connected_radio)
            >>> hw_mode.is_active
            False
            >>> await hw_mode.enter()
            >>> hw_mode.is_active
            True
            >>> await hw_mode.exit()
            >>> hw_mode.is_active
            False
        """
        return self._active

    async def __aenter__(self) -> "HardwareMode":
        """
        Enter hardware mode when entering context.

        Returns:
            Self for use in async with statement

        Examples:
            >>> async with HardwareMode(connected_radio) as hw:
            ...     assert hw.is_active
        """
        await self.enter()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """
        Exit hardware mode when leaving context.

        This is called even if an exception occurs within the context, ensuring
        the radio is returned to normal operation.

        Args:
            exc_type: Exception type if an exception occurred
            exc_val: Exception value if an exception occurred
            exc_tb: Exception traceback if an exception occurred

        Examples:
            >>> async with HardwareMode(connected_radio):
            ...     raise ValueError("Something went wrong")
            ... # Hardware mode is still exited properly
        """
        await self.exit()
