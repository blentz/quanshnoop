"""Channel editor for UV-K5 radio EEPROM.

This module provides functionality for writing channels to the radio's EEPROM.
It handles the serialization of Channel objects into the EEPROM format and
manages the write operations to the appropriate EEPROM offsets.

The UV-K5 stores channel data in three separate EEPROM regions:
- Channel data (16 bytes × 200 channels at offset 0)
- Channel attributes (1 byte × 200 channels at offset 3424)
- Channel names (16 bytes × 200 channels at offset 3920)

Example:
    >>> import serial
    >>> from quanshnoop.radio.channel_editor import ChannelEditor
    >>> from quanshnoop.radio.commands import Channel
    >>> ser = serial.Serial('/dev/ttyUSB0', 38400, timeout=1)
    >>> editor = ChannelEditor(ser)
    >>> ch = Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX")
    >>> editor.write_channel(ch)
"""

import logging
import time

import serial

from quanshnoop.radio.commands import (
    CMD_WRITE_EEPROM_REPLY,
    EEPROM_CHANNEL_ATTR_OFFSET,
    EEPROM_CHANNEL_DATA_OFFSET,
    EEPROM_CHANNEL_NAME_OFFSET,
    Channel,
    build_channel_attr,
    build_channel_data,
    build_channel_name,
    build_write_eeprom,
)
from quanshnoop.radio.protocol import PacketParser, build_packet

logger = logging.getLogger(__name__)


class ChannelEditor:
    """Edit and write channels to radio EEPROM.

    This class provides methods for writing individual channels or batches
    of channels to the radio's EEPROM. It handles the serialization and
    EEPROM offset calculations automatically.

    Attributes:
        serial: Open serial connection to the radio
        parser: PacketParser for parsing write responses

    Example:
        >>> import serial
        >>> ser = serial.Serial('/dev/ttyUSB0', 38400, timeout=1)
        >>> editor = ChannelEditor(ser)
        >>> ch = Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX")
        >>> editor.write_channel(ch)
    """

    def __init__(self, serial_port: serial.Serial) -> None:
        """
        Initialize the channel editor.

        Args:
            serial_port: Open serial connection to radio (38400 baud, 8N1)
        """
        self.serial = serial_port
        self.parser = PacketParser(validate_crc=False)

    def write_channel(self, channel: Channel, timeout: float = 2.0, verify: bool = False) -> None:
        """
        Write a single channel to EEPROM.

        This writes the channel data, attribute byte, and name to their
        respective EEPROM locations. Each write is followed by a short
        delay to allow the radio to process the write operation.

        Args:
            channel: Channel object to write
            timeout: Timeout in seconds for each write operation
            verify: If True, wait for write acknowledgment (slower but safer)

        Raises:
            ValueError: If channel number is out of range (0-199)
            RuntimeError: If verify=True and write fails

        Example:
            >>> ch = Channel(number=5, rx_frequency_hz=146_520_000, name="SIMPLEX")
            >>> editor.write_channel(ch)
        """
        if not 0 <= channel.number < 200:
            raise ValueError(f"Channel number must be 0-199, got {channel.number}")

        # Calculate EEPROM offsets for this channel
        data_offset = EEPROM_CHANNEL_DATA_OFFSET + (channel.number * 16)
        attr_offset = EEPROM_CHANNEL_ATTR_OFFSET + channel.number
        name_offset = EEPROM_CHANNEL_NAME_OFFSET + (channel.number * 16)

        # Build and write channel data (16 bytes)
        logger.debug("Writing channel %d data at offset %d", channel.number, data_offset)
        channel_data = build_channel_data(channel)
        self._write_eeprom_block(data_offset, channel_data, timeout, verify)

        # Small delay between writes
        time.sleep(0.05)

        # Build and write attribute byte (1 byte)
        logger.debug("Writing channel %d attr at offset %d", channel.number, attr_offset)
        attr_byte = build_channel_attr(channel)
        self._write_eeprom_block(attr_offset, bytes([attr_byte]), timeout, verify)

        # Small delay between writes
        time.sleep(0.05)

        # Build and write name (16 bytes)
        logger.debug("Writing channel %d name at offset %d", channel.number, name_offset)
        name_data = build_channel_name(channel)
        self._write_eeprom_block(name_offset, name_data, timeout, verify)

        logger.info("Channel %d written successfully: %s", channel.number, channel.display_name)

    def write_channels(
        self, channels: list[Channel], timeout: float = 2.0, verify: bool = False
    ) -> None:
        """
        Write multiple channels to EEPROM.

        This is a convenience method for writing multiple channels in sequence.
        It's more efficient than calling write_channel() repeatedly because
        it uses a single parser instance.

        Args:
            channels: List of Channel objects to write
            timeout: Timeout in seconds for each write operation
            verify: If True, wait for write acknowledgment (slower but safer)

        Raises:
            ValueError: If any channel number is out of range
            RuntimeError: If verify=True and any write fails

        Example:
            >>> channels = [
            ...     Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX"),
            ...     Channel(number=1, rx_frequency_hz=146_940_000, name="REPEATER"),
            ... ]
            >>> editor.write_channels(channels)
        """
        for i, channel in enumerate(channels):
            logger.info("Writing channel %d of %d", i + 1, len(channels))
            self.write_channel(channel, timeout, verify)
            # Brief delay between channels to avoid overwhelming the radio
            if i < len(channels) - 1:
                time.sleep(0.1)

    def _write_eeprom_block(self, offset: int, data: bytes, timeout: float, verify: bool) -> None:
        """
        Write a block of data to EEPROM.

        Internal method for writing data to EEPROM with optional verification.

        Args:
            offset: EEPROM offset to write to
            data: Data bytes to write
            timeout: Timeout in seconds
            verify: If True, wait for write acknowledgment

        Raises:
            RuntimeError: If verify=True and write acknowledgment not received
        """
        # Build and send write command
        cmd_id, payload = build_write_eeprom(offset, data)
        packet = build_packet(cmd_id, payload)

        # Clear any pending data if verifying
        if verify:
            self.serial.reset_input_buffer()
            self.parser.reset()

        # Send write command
        self.serial.write(packet)
        self.serial.flush()

        # If verify requested, wait for acknowledgment
        if verify:
            start_time = time.monotonic()
            while time.monotonic() - start_time < timeout:
                data_recv = self.serial.read(256)
                if data_recv:
                    packets = self.parser.feed(data_recv)
                    for resp_cmd, _resp_payload in packets:
                        if resp_cmd == CMD_WRITE_EEPROM_REPLY:
                            logger.debug("Write acknowledged at offset %d", offset)
                            return
                else:
                    time.sleep(0.01)

            raise RuntimeError(f"EEPROM write timeout at offset {offset}")
