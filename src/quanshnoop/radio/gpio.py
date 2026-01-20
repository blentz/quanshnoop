"""GPIO control for UV-K5 radio.

This module provides GPIO control for the DP32G030 MCU in the UV-K5 radio.
Allows control of flashlight, backlight, audio path, and other GPIO-controlled
features.

GPIO Pin Mapping (DP32G030 MCU):
    Port A:
        - Pins 10-13: Keyboard matrix
        - Pins 10-11: I2C SCL/SDA

    Port B:
        - Pin 6: Backlight control
        - Pin 9, 11: ST7565 LCD control
        - Pin 15: BK1080 FM chip

    Port C:
        - Pins 0-2: BK4819 SPI
        - Pin 3: Flashlight
        - Pin 4: Audio path enable
        - Pin 5: PTT button

Example:
    >>> # Turn on flashlight
    >>> cmd_id, payload = flashlight_on()
    >>> packet = build_packet(cmd_id, payload)
    >>> # Send packet...

    >>> # Control audio path
    >>> cmd_id, payload = enable_audio_path()
    >>> packet = build_packet(cmd_id, payload)

    >>> # Generic GPIO control
    >>> cmd_id, payload = build_write_gpio(GPIOPort.PORT_C, 3, high=True)
"""

import struct
from enum import IntEnum

from quanshnoop.radio.commands import CMD_READ_GPIO, CMD_WRITE_GPIO


class GPIOPort(IntEnum):
    """GPIO ports on DP32G030 MCU."""

    PORT_A = 0
    PORT_B = 1
    PORT_C = 2


class GPIOAction(IntEnum):
    """GPIO actions for write command."""

    SET_A = 0  # Set pin high on port A
    SET_B = 1  # Set pin high on port B
    SET_C = 2  # Set pin high on port C
    CLEAR_A = 3  # Set pin low on port A
    CLEAR_B = 4  # Set pin low on port B
    CLEAR_C = 5  # Set pin low on port C


class GPIOPin:
    """Common GPIO pin definitions for UV-K5 radio."""

    # Port B
    BACKLIGHT = (GPIOPort.PORT_B, 6)

    # Port C
    FLASHLIGHT = (GPIOPort.PORT_C, 3)
    AUDIO_PATH = (GPIOPort.PORT_C, 4)
    PTT = (GPIOPort.PORT_C, 5)


def build_write_gpio(port: GPIOPort, pin: int, high: bool) -> tuple[int, bytes]:
    """
    Build GPIO write command.

    Sets a GPIO pin to high or low state. The QuanshengDock protocol uses
    separate action codes for set (high) and clear (low) operations on each port.

    Payload format:
        - count (uint8): Number of operations (always 1)
        - action (uint8): Action code (SET_A/B/C or CLEAR_A/B/C)
        - pin (uint8): Pin number (0-15)

    Args:
        port: GPIO port (A, B, or C)
        pin: Pin number (0-15)
        high: True to set high, False to set low

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Raises:
        ValueError: If pin is out of range (0-15)

    Examples:
        >>> # Turn on flashlight (Port C, Pin 3, high)
        >>> cmd_id, payload = build_write_gpio(GPIOPort.PORT_C, 3, high=True)
        >>> cmd_id == CMD_WRITE_GPIO
        True
        >>> len(payload) == 3
        True

        >>> # Turn off backlight (Port B, Pin 6, low)
        >>> cmd_id, payload = build_write_gpio(GPIOPort.PORT_B, 6, high=False)
        >>> cmd_id == CMD_WRITE_GPIO
        True

        >>> # Invalid pin number
        >>> build_write_gpio(GPIOPort.PORT_A, 16, high=True)
        Traceback (most recent call last):
        ...
        ValueError: Pin must be 0-15, got 16
    """
    if not 0 <= pin <= 15:
        raise ValueError(f"Pin must be 0-15, got {pin}")

    # Calculate action code based on port and set/clear operation
    # SET: PORT_A=0, PORT_B=1, PORT_C=2
    # CLEAR: PORT_A=3, PORT_B=4, PORT_C=5
    action = int(port) if high else int(port) + 3

    # Payload format from QuanshengDock: count (1), action (1), pin (1)
    payload = struct.pack("<BBB", 1, action, pin)
    return (CMD_WRITE_GPIO, payload)


def build_read_gpio(port: GPIOPort) -> tuple[int, bytes]:
    """
    Build GPIO read command.

    Reads the current state of all pins on a GPIO port. The response will
    be returned via CMD_GPIO_INFO.

    Payload format:
        - port (uint8): Port number (0=A, 1=B, 2=C)

    Args:
        port: GPIO port to read (A, B, or C)

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Examples:
        >>> # Read Port C state
        >>> cmd_id, payload = build_read_gpio(GPIOPort.PORT_C)
        >>> cmd_id == CMD_READ_GPIO
        True
        >>> len(payload) == 1
        True

        >>> # Read Port A state
        >>> cmd_id, payload = build_read_gpio(GPIOPort.PORT_A)
        >>> cmd_id == CMD_READ_GPIO
        True
    """
    payload = struct.pack("<B", int(port))
    return (CMD_READ_GPIO, payload)


# Convenience functions for common GPIO operations


def flashlight_on() -> tuple[int, bytes]:
    """
    Turn flashlight on.

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Examples:
        >>> cmd_id, payload = flashlight_on()
        >>> cmd_id == CMD_WRITE_GPIO
        True
    """
    return build_write_gpio(*GPIOPin.FLASHLIGHT, high=True)


def flashlight_off() -> tuple[int, bytes]:
    """
    Turn flashlight off.

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Examples:
        >>> cmd_id, payload = flashlight_off()
        >>> cmd_id == CMD_WRITE_GPIO
        True
    """
    return build_write_gpio(*GPIOPin.FLASHLIGHT, high=False)


def enable_audio_path() -> tuple[int, bytes]:
    """
    Enable audio amplifier path.

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Examples:
        >>> cmd_id, payload = enable_audio_path()
        >>> cmd_id == CMD_WRITE_GPIO
        True
    """
    return build_write_gpio(*GPIOPin.AUDIO_PATH, high=True)


def disable_audio_path() -> tuple[int, bytes]:
    """
    Disable audio amplifier path.

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Examples:
        >>> cmd_id, payload = disable_audio_path()
        >>> cmd_id == CMD_WRITE_GPIO
        True
    """
    return build_write_gpio(*GPIOPin.AUDIO_PATH, high=False)
