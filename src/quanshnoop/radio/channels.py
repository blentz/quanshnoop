"""
Channel management for UV-K5 radio.

This module provides functions for reading and managing radio channels
stored in the radio's EEPROM.

The UV-K5 stores 200 channels in EEPROM with the following layout:
- Channel data (3200 bytes at offset 0): 16 bytes per channel
- Channel attributes (200 bytes at offset 3424): 1 byte per channel
- Channel names (3200 bytes at offset 3920): 16 bytes per channel (first 10 used)

Example:
    >>> import serial
    >>> from quanshnoop.radio.channels import read_channels_sync
    >>> ser = serial.Serial('/dev/ttyUSB0', 38400, timeout=1)
    >>> channels = read_channels_sync(ser)
    >>> valid_channels = [ch for ch in channels if ch.is_valid]
    >>> for ch in valid_channels[:5]:
    ...     print(f"{ch.display_name}: {ch.frequency_mhz:.5f} MHz")
"""

import logging
import struct
import time
from dataclasses import dataclass
from typing import Callable

import serial

from quanshnoop.radio.commands import (
    CHANNEL_DATA_SIZE,
    EEPROM_CHANNEL_ATTR_OFFSET,
    EEPROM_CHANNEL_ATTR_SIZE,
    EEPROM_CHANNEL_DATA_OFFSET,
    EEPROM_CHANNEL_DATA_SIZE,
    EEPROM_CHANNEL_NAME_OFFSET,
    EEPROM_CHANNEL_NAME_SIZE,
    EEPROM_MAX_READ_SIZE,
    CMD_READ_EEPROM,
    CMD_READ_EEPROM_REPLY,
    Channel,
    build_key_press,
    build_read_eeprom,
    parse_channels,
    parse_read_eeprom_response,
)
from quanshnoop.radio.protocol import PacketParser, build_packet
from quanshnoop.radio.constants import KEY_EXIT

logger = logging.getLogger(__name__)


def send_key_press_sync(ser: serial.Serial, key_code: int) -> None:
    """
    Send a key press command synchronously.

    Args:
        ser: Open serial connection to radio
        key_code: Key code to send (e.g., 19 for Exit)
    """
    cmd_id, payload = build_key_press(key_code)
    packet = build_packet(cmd_id, payload)
    ser.write(packet)
    ser.flush()
    logger.debug("Sent key press: %d", key_code)


def stop_spectrum_mode_sync(ser: serial.Serial) -> None:
    """
    Stop spectrum scanning mode by sending Exit key presses.

    The radio must exit spectrum mode before it will respond to EEPROM
    read commands. This sends multiple Exit key presses with delays
    to ensure the radio exits any nested menus.

    Args:
        ser: Open serial connection to radio
    """
    logger.info("Sending Exit key presses to stop spectrum mode")

    # Clear any pending data first
    ser.reset_input_buffer()

    # Send Exit key multiple times with delays
    for _ in range(3):
        send_key_press_sync(ser, KEY_EXIT)
        time.sleep(0.1)

    # Give the radio time to fully exit spectrum mode
    time.sleep(0.2)
    logger.info("Spectrum mode should be stopped")


# VFO State EEPROM Layout
# The radio stores VFO state at offset 0x0E80 (3712)
# This contains the currently selected channel indices for VFO A and VFO B
EEPROM_VFO_STATE_OFFSET = 0x0E80  # 3712 decimal
EEPROM_VFO_STATE_SIZE = 8  # Read 8 bytes for VFO state

# VFO state byte offsets within the 8-byte block:
#   Byte 0: VFO A MR channel index (0-199)
#   Byte 3: VFO B MR channel index (0-199)
VFO_A_CHANNEL_BYTE = 0
VFO_B_CHANNEL_BYTE = 3


def read_eeprom_chunk_sync(
    ser: serial.Serial,
    parser: PacketParser,
    offset: int,
    size: int,
    timeout: float = 2.0,
) -> bytes | None:
    """
    Read a chunk of EEPROM data synchronously.

    Args:
        ser: Open serial connection to radio
        parser: PacketParser instance for parsing responses
        offset: EEPROM offset to read from
        size: Number of bytes to read (max 128)
        timeout: Timeout in seconds

    Returns:
        EEPROM data bytes if successful, None if failed
    """
    # Build and send read command
    cmd_id, payload = build_read_eeprom(offset, size)
    packet = build_packet(cmd_id, payload)

    # Clear any pending data
    ser.reset_input_buffer()
    parser.reset()

    # Send command
    ser.write(packet)
    ser.flush()

    # Wait for response
    start_time = time.monotonic()
    while time.monotonic() - start_time < timeout:
        data = ser.read(256)
        if data:
            packets = parser.feed(data)
            for resp_cmd, resp_payload in packets:
                if resp_cmd == CMD_READ_EEPROM_REPLY:
                    result = parse_read_eeprom_response(resp_payload)
                    if result:
                        resp_offset, resp_data = result
                        if resp_offset == offset:
                            return resp_data
        else:
            time.sleep(0.01)

    logger.warning("EEPROM read timeout at offset %d", offset)
    return None


def read_channels_sync(
    ser: serial.Serial,
    progress_callback: Callable[[int, int], None] | None = None,
    timeout_per_read: float = 2.0,
    stop_spectrum: bool = True,
) -> list[Channel]:
    """
    Read all channels from radio EEPROM synchronously.

    This function reads the channel data, attributes, and names from the
    radio's EEPROM and parses them into Channel objects.

    Args:
        ser: Open serial connection to radio (38400 baud, 8N1)
        progress_callback: Optional callback(current, total) for progress updates
        timeout_per_read: Timeout in seconds for each EEPROM read operation
        stop_spectrum: If True, send Exit keys to stop spectrum mode first

    Returns:
        List of 200 Channel objects

    Raises:
        RuntimeError: If EEPROM read fails

    Example:
        >>> import serial
        >>> ser = serial.Serial('/dev/ttyUSB0', 38400, timeout=1)
        >>> channels = read_channels_sync(ser)
        >>> valid = [ch for ch in channels if ch.is_valid]
        >>> print(f"Found {len(valid)} programmed channels")
    """
    # Stop spectrum mode first if requested - radio won't respond to
    # EEPROM reads while streaming spectrum data
    if stop_spectrum:
        stop_spectrum_mode_sync(ser)

    parser = PacketParser(validate_crc=False)

    # Allocate buffers
    data_bytes = bytearray(EEPROM_CHANNEL_DATA_SIZE)
    attr_bytes = bytearray(EEPROM_CHANNEL_ATTR_SIZE)
    name_bytes = bytearray(EEPROM_CHANNEL_NAME_SIZE)

    total_reads = (
        (EEPROM_CHANNEL_DATA_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE
        + (EEPROM_CHANNEL_ATTR_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE
        + (EEPROM_CHANNEL_NAME_SIZE + EEPROM_MAX_READ_SIZE - 1) // EEPROM_MAX_READ_SIZE
    )
    current_read = 0

    # Read channel data (offset 0, 3200 bytes)
    logger.info("Reading channel data from EEPROM...")
    for offset in range(0, EEPROM_CHANNEL_DATA_SIZE, EEPROM_MAX_READ_SIZE):
        size = min(EEPROM_MAX_READ_SIZE, EEPROM_CHANNEL_DATA_SIZE - offset)
        chunk = read_eeprom_chunk_sync(
            ser, parser, EEPROM_CHANNEL_DATA_OFFSET + offset, size, timeout_per_read
        )
        if chunk is None:
            raise RuntimeError(f"Failed to read EEPROM at offset {offset}")
        data_bytes[offset : offset + len(chunk)] = chunk

        current_read += 1
        if progress_callback:
            progress_callback(current_read, total_reads)

    # Read channel attributes (offset 3424, 200 bytes)
    logger.info("Reading channel attributes from EEPROM...")
    for offset in range(0, EEPROM_CHANNEL_ATTR_SIZE, EEPROM_MAX_READ_SIZE):
        size = min(EEPROM_MAX_READ_SIZE, EEPROM_CHANNEL_ATTR_SIZE - offset)
        chunk = read_eeprom_chunk_sync(
            ser, parser, EEPROM_CHANNEL_ATTR_OFFSET + offset, size, timeout_per_read
        )
        if chunk is None:
            raise RuntimeError(f"Failed to read EEPROM attributes at offset {offset}")
        attr_bytes[offset : offset + len(chunk)] = chunk

        current_read += 1
        if progress_callback:
            progress_callback(current_read, total_reads)

    # Read channel names (offset 3920, 3200 bytes)
    logger.info("Reading channel names from EEPROM...")
    for offset in range(0, EEPROM_CHANNEL_NAME_SIZE, EEPROM_MAX_READ_SIZE):
        size = min(EEPROM_MAX_READ_SIZE, EEPROM_CHANNEL_NAME_SIZE - offset)
        chunk = read_eeprom_chunk_sync(
            ser, parser, EEPROM_CHANNEL_NAME_OFFSET + offset, size, timeout_per_read
        )
        if chunk is None:
            raise RuntimeError(f"Failed to read EEPROM names at offset {offset}")
        name_bytes[offset : offset + len(chunk)] = chunk

        current_read += 1
        if progress_callback:
            progress_callback(current_read, total_reads)

    # Parse channels
    logger.info("Parsing channel data...")
    channels = parse_channels(bytes(data_bytes), bytes(attr_bytes), bytes(name_bytes))

    valid_count = sum(1 for ch in channels if ch.is_valid)
    logger.info("Found %d valid channels out of 200", valid_count)

    return channels


def get_valid_channels(channels: list[Channel]) -> list[Channel]:
    """
    Filter channels to only return valid (programmed) ones.

    Args:
        channels: List of all channels

    Returns:
        List of valid channels only
    """
    return [ch for ch in channels if ch.is_valid]


@dataclass
class VFOState:
    """
    Current VFO state read from radio EEPROM.

    Contains the selected channel indices and frequencies for both VFO A and VFO B.

    Attributes:
        vfo_a_channel: VFO A selected channel index (0-199)
        vfo_b_channel: VFO B selected channel index (0-199)
        vfo_a_freq_mhz: VFO A frequency in MHz (None if channel is empty)
        vfo_b_freq_mhz: VFO B frequency in MHz (None if channel is empty)
    """

    vfo_a_channel: int
    vfo_b_channel: int
    vfo_a_freq_mhz: float | None
    vfo_b_freq_mhz: float | None


def read_channel_frequency_sync(
    ser: serial.Serial,
    parser: PacketParser,
    channel_num: int,
    timeout: float = 2.0,
) -> float | None:
    """
    Read frequency for a specific channel from EEPROM.

    Args:
        ser: Open serial connection to radio
        parser: PacketParser instance for parsing responses
        channel_num: Channel number (0-199)
        timeout: Timeout in seconds

    Returns:
        Frequency in MHz if successful, None if failed or channel is empty
    """
    if not 0 <= channel_num < 200:
        logger.warning("Invalid channel number: %d", channel_num)
        return None

    # Calculate EEPROM offset for this channel's data
    offset = channel_num * CHANNEL_DATA_SIZE

    # Read first 4 bytes of channel data (RX frequency in 10Hz units)
    chunk = read_eeprom_chunk_sync(ser, parser, offset, 4, timeout)
    if chunk is None or len(chunk) < 4:
        return None

    # Parse frequency (uint32, little-endian, 10Hz units)
    freq_10hz = struct.unpack("<I", chunk[0:4])[0]
    if freq_10hz == 0 or freq_10hz == 0xFFFFFFFF:
        # Empty or invalid channel
        return None

    # Convert 10Hz units to MHz
    freq_mhz = freq_10hz / 100000.0
    return freq_mhz


def read_current_vfo_state_sync(
    ser: serial.Serial,
    timeout_per_read: float = 2.0,
) -> VFOState | None:
    """
    Read current VFO state from radio EEPROM.

    Reads the VFO state block at EEPROM offset 0x0E80 to determine which
    channels are currently selected on VFO A and VFO B, then reads those
    channel frequencies.

    This is useful for displaying the actual radio frequencies rather than
    the center of the spectrum scan range.

    Args:
        ser: Open serial connection to radio (38400 baud, 8N1)
        timeout_per_read: Timeout in seconds for each EEPROM read operation

    Returns:
        VFOState object with channel indices and frequencies, or None if failed

    Example:
        >>> import serial
        >>> ser = serial.Serial('/dev/ttyUSB0', 38400, timeout=1)
        >>> state = read_current_vfo_state_sync(ser)
        >>> if state:
        ...     print(f"VFO A: M{state.vfo_a_channel + 1} = {state.vfo_a_freq_mhz} MHz")
        ...     print(f"VFO B: M{state.vfo_b_channel + 1} = {state.vfo_b_freq_mhz} MHz")
    """
    parser = PacketParser(validate_crc=False)

    # Read VFO state block from EEPROM
    vfo_state_data = read_eeprom_chunk_sync(
        ser, parser, EEPROM_VFO_STATE_OFFSET, EEPROM_VFO_STATE_SIZE, timeout_per_read
    )

    if vfo_state_data is None or len(vfo_state_data) < 4:
        logger.warning("Failed to read VFO state from EEPROM")
        return None

    # Extract channel indices
    vfo_a_channel = vfo_state_data[VFO_A_CHANNEL_BYTE]
    vfo_b_channel = vfo_state_data[VFO_B_CHANNEL_BYTE]

    logger.info("VFO state: A=M%d, B=M%d", vfo_a_channel + 1, vfo_b_channel + 1)

    # Read frequencies for the selected channels
    vfo_a_freq = read_channel_frequency_sync(ser, parser, vfo_a_channel, timeout_per_read)
    vfo_b_freq = read_channel_frequency_sync(ser, parser, vfo_b_channel, timeout_per_read)

    logger.info(
        "VFO frequencies: A=%.5f MHz, B=%.5f MHz",
        vfo_a_freq or 0.0,
        vfo_b_freq or 0.0,
    )

    return VFOState(
        vfo_a_channel=vfo_a_channel,
        vfo_b_channel=vfo_b_channel,
        vfo_a_freq_mhz=vfo_a_freq,
        vfo_b_freq_mhz=vfo_b_freq,
    )
