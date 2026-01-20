"""
UV-K5 Radio Command Definitions and Builders.

This module implements command construction and response parsing for Quansheng
UV-K5(99) radio communication. Commands are based on reverse engineering of
QuanshengDock and quansheng-dock-fw.

Command Building:
    Commands are built as (command_id, payload) tuples that can be passed to
    protocol.build_packet() for transmission.

Response Parsing:
    Response payloads extracted via protocol.parse_packet() are decoded into
    structured data.

Example:
    >>> # Build spectrum scan command
    >>> cmd_id, payload = build_spectrum_scan(88_000_000, 108_000_000)
    >>> packet = build_packet(cmd_id, payload)
    >>> # Send packet, receive response...
    >>> resp_cmd, resp_payload = parse_packet(response)
    >>> rssi_values = parse_spectrum_response(resp_payload)
"""

import struct
from dataclasses import dataclass
from datetime import datetime

# Command IDs (from QuanshengDock reverse engineering)
# NOTE: These are the QuanshengDock firmware command IDs
CMD_HELLO = 0x0514
CMD_IM_HERE = 0x0515  # Response to HELLO
CMD_SPECTRUM_SCAN = 0x0527  # Legacy - Get RSSI
CMD_SPECTRUM_REPLY = 0x0528
CMD_READ_EEPROM = 0x051B
CMD_READ_EEPROM_REPLY = 0x051C
CMD_WRITE_EEPROM = 0x051D
CMD_WRITE_EEPROM_REPLY = 0x051E

# QuanshengDock-specific commands
CMD_KEY_PRESS = 0x0801  # Different from older firmware
CMD_GET_SCREEN = 0x0803
CMD_SCAN = 0x0808  # Spectrum scan
CMD_SCAN_ADJUST = 0x0809
CMD_SCAN_REPLY = 0x0908  # Spectrum scan response
CMD_WRITE_REGISTERS = 0x0850
CMD_READ_REGISTERS = 0x0851
CMD_REGISTER_INFO = 0x0951
CMD_WRITE_GPIO = 0x0860
CMD_READ_GPIO = 0x0861
CMD_GPIO_PULSE = 0x0862
CMD_GPIO_INFO = 0x0961
CMD_ENTER_HARDWARE_MODE = 0x0870
CMD_EXIT_HARDWARE_MODE = 0x0871
CMD_SET_MODULATION = 0x0872  # XVFO modulation mode command

# Key codes for CMD_KEY_PRESS (0x0801)
# Re-exported from constants module for backward compatibility
from quanshnoop.radio.constants import (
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
    KEY_PTT_RELEASE,
    FREQ_MIN_HZ,
    FREQ_MAX_HZ,
)

# Protocol frequency unit conversion
FREQ_UNIT_HZ = 10  # Protocol uses 10Hz units


def build_hello(timestamp: int = 0) -> tuple[int, bytes]:
    """
    Build hello/handshake command.

    The hello command initiates communication with the radio. The timestamp
    parameter's exact purpose is not fully documented but appears to be used
    for session tracking.

    Args:
        timestamp: Optional timestamp value (default: 0 for no timestamp)

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Examples:
        >>> cmd_id, payload = build_hello()
        >>> cmd_id == CMD_HELLO
        True
        >>> len(payload) == 4
        True

        >>> # With current time
        >>> cmd_id, payload = build_hello(int(time.time()))
        >>> len(payload) == 4
        True
    """
    # Timestamp is sent as little-endian uint32
    payload = struct.pack("<I", timestamp)
    return (CMD_HELLO, payload)


def build_spectrum_scan(
    start_hz: int,
    end_hz: int,
    step_hz: int = 25_000,
) -> tuple[int, bytes]:
    """
    Build spectrum scan command (QuanshengDock CMD_SCAN format).

    Requests the radio to scan a frequency range and return RSSI measurements.
    The QuanshengDock protocol uses center frequency + step + steps format.

    Payload format:
        - mid (uint32): Center frequency in 100Hz units
        - step (uint32): Step size in 100Hz units
        - steps (uint16): Number of frequency steps

    Args:
        start_hz: Starting frequency in Hz (18 MHz - 1300 MHz)
        end_hz: Ending frequency in Hz (18 MHz - 1300 MHz)
        step_hz: Step size in Hz (default: 25000 = 25 kHz)

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Raises:
        ValueError: If frequencies are out of range (18 MHz - 1300 MHz)
        ValueError: If start_hz >= end_hz
        ValueError: If step_hz <= 0

    Examples:
        >>> # FM broadcast band scan
        >>> cmd_id, payload = build_spectrum_scan(88_000_000, 108_000_000)
        >>> cmd_id == CMD_SCAN
        True

        >>> # 2-meter ham band
        >>> cmd_id, payload = build_spectrum_scan(144_000_000, 148_000_000, step_hz=12_500)
        >>> len(payload) == 10  # 4 + 4 + 2 bytes
        True

        >>> # Invalid: start > end
        >>> build_spectrum_scan(108_000_000, 88_000_000)
        Traceback (most recent call last):
        ...
        ValueError: start_hz must be less than end_hz
    """
    # Validate frequency range
    if start_hz < FREQ_MIN_HZ or start_hz > FREQ_MAX_HZ:
        raise ValueError(
            f"start_hz must be between {FREQ_MIN_HZ} Hz and {FREQ_MAX_HZ} Hz, got {start_hz} Hz"
        )

    if end_hz < FREQ_MIN_HZ or end_hz > FREQ_MAX_HZ:
        raise ValueError(
            f"end_hz must be between {FREQ_MIN_HZ} Hz and {FREQ_MAX_HZ} Hz, got {end_hz} Hz"
        )

    if start_hz >= end_hz:
        raise ValueError("start_hz must be less than end_hz")

    if step_hz <= 0:
        raise ValueError(f"step_hz must be positive, got {step_hz}")

    # Calculate center frequency and number of steps
    # QuanshengDock uses 10Hz units for BOTH frequency AND step size
    # See SpectrumAnalyzer.cs line 50:
    #   mid = (uint)Math.Round(midVM.Value * 100000.0)  // MHz * 100000 = 10Hz units
    #   step = (uint)Math.Round(stepVM.Value * 100.0)   // kHz * 100 = 10Hz units
    mid_hz = (start_hz + end_hz) // 2
    mid_units = mid_hz // 10  # Convert to 10Hz units
    step_units = step_hz // 10  # Convert to 10Hz units

    # Calculate number of steps to cover the range
    total_range_hz = end_hz - start_hz
    steps = total_range_hz // step_hz

    # Ensure odd number of steps (QuanshengDock uses | 1)
    if steps % 2 == 0:
        steps += 1

    # Validate step fits in uint16
    if steps > 65535:
        raise ValueError(f"Too many steps: {steps} exceeds maximum 65535")

    # Validate step_units fits in uint32
    if step_units > 0xFFFFFFFF:
        raise ValueError("step_hz too large")

    # Build payload: mid(u32) + step(u32) + steps(u16)
    payload = struct.pack(
        "<IIH",
        mid_units,
        step_units,
        steps,
    )

    return (CMD_SCAN, payload)


def parse_spectrum_response(payload: bytes) -> list[int]:
    """
    Parse spectrum scan response payload (CMD_SCAN_REPLY format).

    The QuanshengDock scan reply payload format:
    - Byte 0: Length of RSSI data in this packet
    - Byte 1: Sync counter (0 = start of new complete scan)
    - Bytes 2+: RSSI values (signal strength 0-255)

    Note: The cmd+prmLen header is stripped by parse_packet(), so the payload
    starts directly with the spectrum data (len, sync, rssi...).

    The radio sends multiple packets per scan sweep. When sync=0, it indicates
    the start of a new complete sweep. Collect all packets until sync=0 again
    for a complete scan.

    Args:
        payload: Raw response payload from CMD_SCAN_REPLY (after parse_packet)

    Returns:
        List of RSSI values (uint8, 0-255) for this packet chunk

    Examples:
        >>> # Parse response with RSSI data
        >>> payload = bytes([5, 0, 60, 65, 70, 75, 80])
        >>> rssi = parse_spectrum_response(payload)
        >>> len(rssi)
        5
        >>> rssi[0]
        60

        >>> # Empty/short response
        >>> parse_spectrum_response(b'\\x00\\x00')
        []
    """
    # Need at least 2 bytes for length + sync
    if len(payload) < 2:
        return []

    data_len = payload[0]
    # sync = payload[1]  # 0 = start of new scan sweep

    # Validate we have enough data
    if len(payload) < 2 + data_len:
        # Return what we have
        return list(payload[2:])

    return list(payload[2 : 2 + data_len])


def build_key_press(key_code: int) -> tuple[int, bytes]:
    """
    Build key press simulation command (QuanshengDock CMD_KEY_PRESS format).

    Simulates pressing a key on the radio's keypad. This allows software
    control of radio functions that would normally require physical button
    presses.

    QuanshengDock key codes:
        13 = PTT release
        19 = Exit/back

    Args:
        key_code: Key code to simulate (0-65535, uint16)

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Raises:
        ValueError: If key_code is out of range (0-65535)

    Examples:
        >>> cmd_id, payload = build_key_press(13)
        >>> cmd_id == CMD_KEY_PRESS
        True
        >>> len(payload) == 2
        True

        >>> # Invalid key code
        >>> build_key_press(65536)
        Traceback (most recent call last):
        ...
        ValueError: key_code must be 0-65535, got 65536
    """
    if key_code < 0 or key_code > 65535:
        raise ValueError(f"key_code must be 0-65535, got {key_code}")

    payload = struct.pack("<H", key_code)
    return (CMD_KEY_PRESS, payload)


@dataclass
class SpectrumData:
    """
    Structured spectrum scan data with frequency mapping.

    This dataclass combines scan parameters with RSSI measurements to provide
    a complete picture of the spectrum scan results, including calculated
    frequency mappings and dBm conversions.

    Attributes:
        start_hz: Starting frequency in Hz
        end_hz: Ending frequency in Hz
        step_hz: Step size in Hz
        rssi_values: List of raw RSSI values (0-255)
        timestamp: When the scan was performed

    Examples:
        >>> data = SpectrumData(
        ...     start_hz=144_000_000,
        ...     end_hz=146_000_000,
        ...     step_hz=25_000,
        ...     rssi_values=[50, 60, 70, 80, 90],
        ...     timestamp=datetime(2026, 1, 15, 12, 0, 0)
        ... )
        >>> len(data.frequencies)
        5
        >>> data.frequencies[0]
        144000000
        >>> data.frequencies[-1]
        144100000
        >>> len(data.to_dbm())
        5
    """

    start_hz: int
    end_hz: int
    step_hz: int
    rssi_values: list[int]
    timestamp: datetime

    @property
    def frequencies(self) -> list[int]:
        """
        Return list of frequencies corresponding to RSSI values.

        Generates the frequency for each RSSI measurement based on the scan
        parameters (start, step, and number of measurements).

        Returns:
            List of frequencies in Hz, one per RSSI value

        Examples:
            >>> data = SpectrumData(
            ...     start_hz=100_000_000,
            ...     end_hz=100_100_000,
            ...     step_hz=25_000,
            ...     rssi_values=[10, 20, 30, 40, 50],
            ...     timestamp=datetime.now()
            ... )
            >>> freqs = data.frequencies
            >>> freqs[0]
            100000000
            >>> freqs[1]
            100025000
            >>> freqs[2]
            100050000
        """
        return [self.start_hz + i * self.step_hz for i in range(len(self.rssi_values))]

    def to_dbm(self) -> list[float]:
        """
        Convert raw RSSI values to approximate dBm.

        This conversion is an approximation based on typical receiver
        characteristics. The actual conversion may vary by radio hardware
        and firmware version. The formula used is:

            dBm ≈ (RSSI / 2) - 160

        This maps:
            RSSI 0   → -160 dBm (noise floor)
            RSSI 255 → -32.5 dBm (very strong signal)

        Returns:
            List of approximate signal strength values in dBm

        Note:
            This is an approximation. For accurate measurements, calibration
            against known signal sources would be required.

        Examples:
            >>> data = SpectrumData(
            ...     start_hz=100_000_000,
            ...     end_hz=100_100_000,
            ...     step_hz=25_000,
            ...     rssi_values=[0, 100, 200, 255],
            ...     timestamp=datetime.now()
            ... )
            >>> dbm = data.to_dbm()
            >>> dbm[0]
            -160.0
            >>> dbm[1]
            -110.0
            >>> dbm[2]
            -60.0
            >>> dbm[3]
            -32.5
        """
        # Use constants for conversion
        from quanshnoop.radio.constants import RSSI_DBM_OFFSET, RSSI_SCALE_FACTOR

        return [(rssi / RSSI_SCALE_FACTOR) - RSSI_DBM_OFFSET for rssi in self.rssi_values]


# EEPROM Layout Constants (from QuanshengDock)
EEPROM_CHANNEL_DATA_OFFSET = 0  # Channel data starts at offset 0
EEPROM_CHANNEL_DATA_SIZE = 3200  # 16 bytes per channel × 200 channels
EEPROM_CHANNEL_ATTR_OFFSET = 3424  # Attributes start at offset 3424
EEPROM_CHANNEL_ATTR_SIZE = 200  # 1 byte per channel × 200 channels
EEPROM_CHANNEL_NAME_OFFSET = 3920  # Names start at offset 3920
EEPROM_CHANNEL_NAME_SIZE = 3200  # 16 bytes per channel × 200 channels
EEPROM_MAX_READ_SIZE = 128  # Maximum bytes per EEPROM read request

# Number of channels
NUM_CHANNELS = 200
CHANNEL_DATA_SIZE = 16  # Bytes per channel in data section
CHANNEL_NAME_SIZE = 16  # Bytes per channel in name section (first 10 used)


@dataclass
class Channel:
    """
    Represents a radio channel stored in EEPROM.

    Attributes:
        number: Channel number (0-199)
        rx_frequency_hz: RX frequency in Hz
        tx_offset_hz: TX offset in Hz
        name: Channel name (up to 10 characters)
        band: Band number (0-6, 15=empty)
        modulation: Modulation type (0=FM, 1=AM, 2=USB)
        bandwidth: Bandwidth (0=wide, 1=narrow)
        power: Output power (0=low, 1=mid, 2=high)
        step_index: Step size index
    """

    number: int
    rx_frequency_hz: int
    tx_offset_hz: int = 0
    name: str = ""
    band: int = 15  # 15 = empty/unused
    modulation: int = 0  # 0=FM, 1=AM, 2=USB
    bandwidth: int = 0  # 0=wide, 1=narrow
    power: int = 0  # 0=low, 1=mid, 2=high
    step_index: int = 0

    @property
    def is_valid(self) -> bool:
        """Check if channel is programmed (has valid frequency)."""
        return self.band <= 6 and self.rx_frequency_hz > 0

    @property
    def frequency_mhz(self) -> float:
        """Return RX frequency in MHz."""
        return self.rx_frequency_hz / 1_000_000.0

    @property
    def display_name(self) -> str:
        """Return display name (name or 'CH XXX' if no name)."""
        if self.name and self.name.strip():
            return self.name.strip()
        return f"CH {self.number + 1:03d}"

    def __str__(self) -> str:
        """Return human-readable representation."""
        if not self.is_valid:
            return f"CH {self.number + 1:03d}: (empty)"
        return f"CH {self.number + 1:03d}: {self.display_name} - {self.frequency_mhz:.5f} MHz"


def parse_channel(
    number: int,
    data_bytes: bytes,
    attr_byte: int,
    name_bytes: bytes,
) -> Channel:
    """
    Parse a single channel from EEPROM data.

    Args:
        number: Channel number (0-199)
        data_bytes: 16 bytes of channel data
        attr_byte: 1 byte of channel attributes
        name_bytes: 16 bytes of channel name

    Returns:
        Parsed Channel object

    Examples:
        >>> # Empty channel
        >>> data = bytes(16)
        >>> parse_channel(0, data, 15, bytes(16)).is_valid
        False

        >>> # Valid channel at 146.52 MHz
        >>> import struct
        >>> freq = int(146.52 * 100000)  # 100Hz units
        >>> data = struct.pack('<I', freq) + bytes(12)
        >>> ch = parse_channel(0, data, 3, b'SIMPLEX   ' + bytes(6))
        >>> ch.is_valid
        True
        >>> ch.name
        'SIMPLEX'
    """
    if len(data_bytes) < 16:
        data_bytes = data_bytes + bytes(16 - len(data_bytes))
    if len(name_bytes) < 16:
        name_bytes = name_bytes + bytes(16 - len(name_bytes))

    # RX frequency in 10Hz units (100000 = 1 MHz)
    rx_freq_units = struct.unpack("<I", data_bytes[0:4])[0]
    rx_frequency_hz = rx_freq_units * 10  # Convert to Hz

    # TX offset in 10Hz units
    tx_offset_units = struct.unpack("<I", data_bytes[4:8])[0]
    tx_offset_hz = tx_offset_units * 10

    # Modulation (high nibble of byte 11)
    modulation = (data_bytes[11] >> 4) & 0x0F

    # Bandwidth (bit 1 of byte 12)
    bandwidth = (data_bytes[12] >> 1) & 0x01

    # Power (bits 2-3 of byte 12)
    power = (data_bytes[12] >> 2) & 0x03

    # Step index (byte 14)
    step_index = data_bytes[14]

    # Band (low nibble of attr byte)
    band = attr_byte & 0x0F

    # Name (first 10 bytes, null-terminated ASCII)
    name = name_bytes[:10].rstrip(b"\x00").decode("ascii", errors="replace").strip()

    return Channel(
        number=number,
        rx_frequency_hz=rx_frequency_hz,
        tx_offset_hz=tx_offset_hz,
        name=name,
        band=band,
        modulation=modulation,
        bandwidth=bandwidth,
        power=power,
        step_index=step_index,
    )


def parse_channels(
    data_bytes: bytes,
    attr_bytes: bytes,
    name_bytes: bytes,
) -> list[Channel]:
    """
    Parse all channels from EEPROM data.

    Args:
        data_bytes: 3200 bytes of channel data (16 bytes × 200 channels)
        attr_bytes: 200 bytes of channel attributes (1 byte × 200 channels)
        name_bytes: 3200 bytes of channel names (16 bytes × 200 channels)

    Returns:
        List of 200 Channel objects

    Examples:
        >>> channels = parse_channels(bytes(3200), bytes(200), bytes(3200))
        >>> len(channels)
        200
        >>> all(not ch.is_valid for ch in channels)
        True
    """
    channels = []
    for i in range(NUM_CHANNELS):
        data_offset = i * CHANNEL_DATA_SIZE
        name_offset = i * CHANNEL_NAME_SIZE

        channel_data = data_bytes[data_offset : data_offset + CHANNEL_DATA_SIZE]
        attr_byte = attr_bytes[i] if i < len(attr_bytes) else 15
        channel_name = name_bytes[name_offset : name_offset + CHANNEL_NAME_SIZE]

        channels.append(parse_channel(i, channel_data, attr_byte, channel_name))

    return channels


def build_get_screen() -> tuple[int, bytes]:
    """
    Build get screen command.

    Requests the radio to send back the current LCD display data.
    The response will be UI packets with 0xB5 prefix that can be
    parsed using lcd_display.parse_ui_packet().

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Examples:

        >>> cmd_id, payload = build_get_screen()
        >>> cmd_id == CMD_GET_SCREEN
        True
        >>> payload == b""
        True
    """
    return (CMD_GET_SCREEN, b"")


def build_enter_hardware_mode() -> tuple[int, bytes]:
    """
    Build command to enter XVFO hardware mode.

    XVFO hardware mode enables direct control of the BK4819 chip from the PC,
    bypassing the radio's firmware for operations like spectrum scanning and
    register manipulation. The radio must be in this mode to use advanced
    features like CMD_WRITE_REGISTERS and CMD_READ_REGISTERS.

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Examples:
        >>> cmd_id, payload = build_enter_hardware_mode()
        >>> cmd_id == CMD_ENTER_HARDWARE_MODE
        True
        >>> payload == b""
        True
    """
    return (CMD_ENTER_HARDWARE_MODE, b"")


def build_exit_hardware_mode() -> tuple[int, bytes]:
    """
    Build command to exit XVFO hardware mode.

    Exits hardware mode and returns control to the radio's firmware. This should
    be called when direct chip control is no longer needed to restore normal
    radio operation.

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Examples:
        >>> cmd_id, payload = build_exit_hardware_mode()
        >>> cmd_id == CMD_EXIT_HARDWARE_MODE
        True
        >>> payload == b""
        True
    """
    return (CMD_EXIT_HARDWARE_MODE, b"")


def build_set_modulation(mode: int) -> tuple[int, bytes]:
    """
    Build command to set modulation mode via XVFO hardware mode.

    This uses the QuanshengDock CMD_SET_MODULATION (0x0872) command format.
    The radio must be in hardware mode (via CMD_ENTER_HARDWARE_MODE) for this
    to work correctly.

    From QuanshengDock BK4819.cs Modulation():
        SendCommand(0x872, (ushort)1, vfom);
        SendCommand(Packet.WriteRegisters, (ushort)1, (ushort)0x50, ...);

    Args:
        mode: Modulation mode value:
            0 = FM (Frequency Modulation)
            1 = AM (Amplitude Modulation)
            2 = USB (Upper Sideband)
            3 = LSB (Lower Sideband) - if supported
            4 = BYP (Bypass)

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Note:
        After calling this, you should also write to register 0x50:
        - Normal modes (FM/AM/USB/LSB): 0x3b20
        - CW modes: 0xbb20

    Examples:
        >>> cmd_id, payload = build_set_modulation(0)  # FM
        >>> cmd_id == CMD_SET_MODULATION
        True
        >>> import struct
        >>> count, mode_val = struct.unpack('<HH', payload)
        >>> count == 1 and mode_val == 0
        True
    """
    # Format: count (u16) + mode (u16)
    # QuanshengDock sends: (ushort)1, vfom
    payload = struct.pack("<HH", 1, mode)
    return (CMD_SET_MODULATION, payload)


def build_read_eeprom(offset: int, size: int, timestamp: int = 0) -> tuple[int, bytes]:
    """
    Build EEPROM read command.

    Args:
        offset: EEPROM offset to read from (0-65535)
        size: Number of bytes to read (1-128)
        timestamp: Optional timestamp for session tracking

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Raises:
        ValueError: If offset or size are out of range

    Examples:
        >>> cmd_id, payload = build_read_eeprom(0, 128)
        >>> cmd_id == CMD_READ_EEPROM
        True
        >>> len(payload) == 8
        True
    """
    if not 0 <= offset <= 0xFFFF:
        raise ValueError(f"offset must be 0-65535, got {offset}")
    if not 1 <= size <= 128:
        raise ValueError(f"size must be 1-128, got {size}")

    # Payload: offset (uint16) + size (uint16) + timestamp (uint32)
    payload = struct.pack("<HHI", offset, size, timestamp)
    return (CMD_READ_EEPROM, payload)


def parse_read_eeprom_response(payload: bytes) -> tuple[int, bytes] | None:
    """
    Parse EEPROM read response.

    Args:
        payload: Response payload from CMD_READ_EEPROM_REPLY

    Returns:
        Tuple of (offset, data) if valid, None if invalid

    Examples:
        >>> # Valid response with offset 0, size 4, data
        >>> payload = bytes([0, 0, 4, 0, 0xDE, 0xAD, 0xBE, 0xEF])
        >>> offset, data = parse_read_eeprom_response(payload)
        >>> offset
        0
        >>> data.hex()
        'deadbeef'
    """
    if len(payload) < 4:
        return None

    offset = struct.unpack("<H", payload[0:2])[0]
    size = struct.unpack("<H", payload[2:4])[0]

    if len(payload) < 4 + size:
        return None

    data = payload[4 : 4 + size]
    return (offset, data)


def build_write_eeprom(offset: int, data: bytes, timestamp: int = 0) -> tuple[int, bytes]:
    """
    Build EEPROM write command.

    Args:
        offset: EEPROM offset to write to (0-65535)
        data: Data to write (1-128 bytes)
        timestamp: Optional timestamp for session tracking

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Raises:
        ValueError: If offset or data length out of range

    Examples:
        >>> cmd_id, payload = build_write_eeprom(0, b'\\xDE\\xAD\\xBE\\xEF')
        >>> cmd_id == CMD_WRITE_EEPROM
        True
        >>> len(payload) == 12  # 2 + 2 + 4 + 4 bytes
        True
    """
    if not 0 <= offset <= 0xFFFF:
        raise ValueError(f"offset must be 0-65535, got {offset}")
    if not 1 <= len(data) <= 128:
        raise ValueError(f"data length must be 1-128, got {len(data)}")

    # Payload: offset (uint16) + size (uint16) + data + timestamp (uint32)
    payload = struct.pack("<HH", offset, len(data)) + data + struct.pack("<I", timestamp)
    return (CMD_WRITE_EEPROM, payload)


def build_channel_data(channel: Channel) -> bytes:
    """
    Build 16-byte channel data block for EEPROM storage.

    The channel data block format (16 bytes):
        - Bytes 0-3: RX frequency in 10Hz units (uint32)
        - Bytes 4-7: TX offset in 10Hz units (uint32)
        - Bytes 8-9: RX CTCSS/DCS codes (2 bytes)
        - Bytes 10: TX CTCSS/DCS codes (1 byte)
        - Byte 11: Modulation (high nibble: 0=FM, 1=AM, 2=USB)
        - Byte 12: Flags (bandwidth bit 1, power bits 2-3)
        - Byte 13: Reserved
        - Byte 14: Step index
        - Byte 15: Reserved

    Args:
        channel: Channel object to serialize

    Returns:
        16 bytes of channel data for EEPROM

    Examples:
        >>> # Create channel at 146.52 MHz
        >>> ch = Channel(number=0, rx_frequency_hz=146_520_000)
        >>> data = build_channel_data(ch)
        >>> len(data)
        16
        >>> # Verify frequency encoding (10Hz units)
        >>> import struct
        >>> freq_units = struct.unpack('<I', data[0:4])[0]
        >>> freq_units == 14_652_000
        True
    """
    # RX frequency in 10Hz units
    rx_freq_units = channel.rx_frequency_hz // 10
    tx_offset_units = channel.tx_offset_hz // 10

    # Build data block matching EEPROM format
    data = bytearray(16)

    # Bytes 0-3: RX frequency (uint32, little-endian, 10Hz units)
    struct.pack_into("<I", data, 0, rx_freq_units)

    # Bytes 4-7: TX offset (uint32, little-endian, 10Hz units)
    struct.pack_into("<I", data, 4, tx_offset_units)

    # Bytes 8-10: RX/TX CTCSS/DCS codes (default to 0 - no tone)
    data[8] = 0
    data[9] = 0
    data[10] = 0

    # Byte 11: Modulation (high nibble)
    data[11] = (channel.modulation & 0x0F) << 4

    # Byte 12: Bandwidth (bit 1) + Power (bits 2-3)
    data[12] = ((channel.bandwidth & 0x01) << 1) | ((channel.power & 0x03) << 2)

    # Byte 13: Reserved
    data[13] = 0

    # Byte 14: Step index
    data[14] = channel.step_index & 0xFF

    # Byte 15: Reserved
    data[15] = 0

    return bytes(data)


def build_channel_attr(channel: Channel) -> int:
    """
    Build 1-byte channel attribute for EEPROM storage.

    The attribute byte contains the band information:
        - Low nibble (bits 0-3): Band number (0-6 for valid, 15 for empty)
        - High nibble (bits 4-7): Reserved

    Args:
        channel: Channel object to serialize

    Returns:
        1 byte attribute value

    Examples:
        >>> ch = Channel(number=0, rx_frequency_hz=146_520_000, band=3)
        >>> attr = build_channel_attr(ch)
        >>> attr
        3
        >>> # Empty channel
        >>> ch_empty = Channel(number=0, rx_frequency_hz=0, band=15)
        >>> build_channel_attr(ch_empty)
        15
    """
    return channel.band & 0x0F


def build_channel_name(channel: Channel) -> bytes:
    """
    Build 16-byte channel name block for EEPROM storage.

    The name block format (16 bytes):
        - Bytes 0-9: Channel name (ASCII, padded with 0x00)
        - Bytes 10-15: Reserved (0x00)

    Args:
        channel: Channel object to serialize

    Returns:
        16 bytes of channel name data for EEPROM

    Examples:
        >>> ch = Channel(number=0, rx_frequency_hz=146_520_000, name="SIMPLEX")
        >>> name_data = build_channel_name(ch)
        >>> len(name_data)
        16
        >>> name_data[:10]
        b'SIMPLEX\\x00\\x00\\x00'
    """
    # Name is stored in first 10 bytes, null-padded
    name_bytes = bytearray(16)
    name_str = channel.name[:10]  # Truncate to 10 characters
    name_bytes[0 : len(name_str)] = name_str.encode("ascii", errors="replace")
    return bytes(name_bytes)


# BK4819 Register Access
# Register addresses are 7-bit (0x00-0x7F), values are 16-bit (0x0000-0xFFFF)
REGISTER_ADDR_MIN = 0x00
REGISTER_ADDR_MAX = 0x7F
REGISTER_VALUE_MIN = 0x0000
REGISTER_VALUE_MAX = 0xFFFF
REGISTER_READ_COUNT_MIN = 1
REGISTER_READ_COUNT_MAX = 16


def build_write_registers(reg_addr: int, value: int) -> tuple[int, bytes]:
    """
    Build BK4819 register write command.

    Writes a 16-bit value to a BK4819 chip register. The BK4819 is the radio
    transceiver chip in the UV-K5. Direct register access allows fine-grained
    control of radio parameters like frequency, modulation, power, and AGC.

    Payload format (QuanshengDock protocol):
        - count (uint16): Number of register/value pairs to write
        - reg_addr (uint16): Register address
        - value (uint16): 16-bit value to write (little-endian)

    From QuanshengDock BK4819.cs:
        SendCommand(Packet.WriteRegisters, (ushort)1, (ushort)0x50, (ushort)value);

    Args:
        reg_addr: BK4819 register address (0x00-0xFF for firmware commands)
        value: 16-bit value to write (0x0000-0xFFFF)

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Raises:
        ValueError: If value is out of range (0x0000-0xFFFF)

    Examples:
        >>> # Write to audio path register
        >>> cmd_id, payload = build_write_registers(0x50, 0x3b20)
        >>> cmd_id == CMD_WRITE_REGISTERS
        True
        >>> len(payload) == 6  # 2 bytes count + 2 bytes addr + 2 bytes value
        True

        >>> # Invalid value
        >>> build_write_registers(0x38, 0x10000)
        Traceback (most recent call last):
        ...
        ValueError: value must be 0x0000-0xFFFF, got 0x10000
    """
    if not REGISTER_VALUE_MIN <= value <= REGISTER_VALUE_MAX:
        raise ValueError(f"value must be 0x0000-0xFFFF, got 0x{value:X}")

    # Payload format (from QuanshengDock):
    # count (uint16) + [reg_addr (uint16) + value (uint16)] * count
    # For single register write: count=1
    payload = struct.pack("<HHH", 1, reg_addr, value)
    return (CMD_WRITE_REGISTERS, payload)


def build_read_registers(reg_addr: int, *more_addrs: int, count: int = 1) -> tuple[int, bytes]:
    """
    Build BK4819 register read command.

    Reads one or more 16-bit values from BK4819 chip registers.
    The response will be returned via CMD_REGISTER_INFO and should be parsed
    with parse_register_info_response().

    Payload format (QuanshengDock protocol):
        - count (uint16): Number of registers to read
        - reg_addr1 (uint16): First register address
        - reg_addr2 (uint16): Second register address (if count >= 2)
        - ... (additional register addresses)

    Two calling conventions are supported:
    1. Single register + count: build_read_registers(0x10, count=4)
       Reads 4 consecutive registers starting at 0x10 (0x10, 0x11, 0x12, 0x13)
    2. Multiple registers: build_read_registers(0x67, 0x65, 0x69)
       Reads specific non-consecutive registers

    Args:
        reg_addr: First BK4819 register address (0x00-0x7F)
        *more_addrs: Additional register addresses to read
        count: Number of consecutive registers to read (only used when
               more_addrs is empty, default: 1)

    Returns:
        Tuple of (command_id, payload) for use with protocol.build_packet()

    Raises:
        ValueError: If any reg_addr is out of range (0x00-0x7F)
        ValueError: If count is out of range (1-16)
        ValueError: If reg_addr + count would exceed 0x7F (consecutive mode)

    Examples:
        >>> # Read single register
        >>> cmd_id, payload = build_read_registers(0x38)
        >>> cmd_id == CMD_READ_REGISTERS
        True
        >>> len(payload) == 4  # count(u16) + addr(u16)
        True

        >>> # Read 4 consecutive registers
        >>> cmd_id, payload = build_read_registers(0x10, count=4)
        >>> len(payload) == 10  # count(u16) + 4 * addr(u16)
        True

        >>> # Read specific non-consecutive registers
        >>> cmd_id, payload = build_read_registers(0x67, 0x65, 0x69)
        >>> len(payload) == 8  # count(u16) + 3 * addr(u16)
        True

        >>> # Invalid register address
        >>> build_read_registers(0x80)
        Traceback (most recent call last):
        ...
        ValueError: reg_addr must be 0x00-0x7F, got 0x80

        >>> # Invalid count
        >>> build_read_registers(0x38, count=17)
        Traceback (most recent call last):
        ...
        ValueError: count must be 1-16, got 17

        >>> # Read would exceed register range
        >>> build_read_registers(0x7F, count=2)
        Traceback (most recent call last):
        ...
        ValueError: reg_addr + count would exceed 0x7F (0x7F + 2 = 0x81)
    """
    # Determine which mode we're in
    if more_addrs:
        # Mode 2: Multiple specific register addresses
        all_addrs = [reg_addr, *more_addrs]
    else:
        # Mode 1: Single address + consecutive count
        # Validate first address before using it in calculations
        if not REGISTER_ADDR_MIN <= reg_addr <= REGISTER_ADDR_MAX:
            raise ValueError(f"reg_addr must be 0x00-0x7F, got 0x{reg_addr:02X}")

        if not REGISTER_READ_COUNT_MIN <= count <= REGISTER_READ_COUNT_MAX:
            raise ValueError(f"count must be 1-16, got {count}")

        # Validate that reading count registers won't exceed address space
        if reg_addr + count > REGISTER_ADDR_MAX + 1:
            raise ValueError(
                f"reg_addr + count would exceed 0x7F "
                f"(0x{reg_addr:02X} + {count} = 0x{reg_addr + count:02X})"
            )
        all_addrs = [reg_addr + i for i in range(count)]

    # Validate all addresses
    for addr in all_addrs:
        if not REGISTER_ADDR_MIN <= addr <= REGISTER_ADDR_MAX:
            raise ValueError(f"reg_addr must be 0x00-0x7F, got 0x{addr:02X}")

    if len(all_addrs) > REGISTER_READ_COUNT_MAX:
        raise ValueError(f"Cannot read more than {REGISTER_READ_COUNT_MAX} registers at once")

    # Payload format: count (u16) + [reg_addr (u16)] * count
    payload = struct.pack("<H", len(all_addrs))
    for addr in all_addrs:
        payload += struct.pack("<H", addr)

    return (CMD_READ_REGISTERS, payload)


def parse_register_info_response(payload: bytes) -> list[tuple[int, int]]:
    """
    Parse BK4819 register read response (CMD_REGISTER_INFO).

    Decodes the register values returned from a read_registers command.
    The response contains the starting register address, count, and the
    16-bit values for each register read.

    Response payload format:
        - reg_addr (uint8): Starting register address
        - count (uint8): Number of register values following
        - values: For each register (count times):
            - value_lo (uint8): Low byte of 16-bit value
            - value_hi (uint8): High byte of 16-bit value

    Args:
        payload: Response payload from CMD_REGISTER_INFO

    Returns:
        List of (address, value) tuples, one per register read.
        Returns empty list if payload is invalid.

    Examples:
        >>> # Response with single register value 0x1234 at address 0x38
        >>> payload = bytes([0x38, 1, 0x34, 0x12])
        >>> result = parse_register_info_response(payload)
        >>> len(result)
        1
        >>> result[0]
        (56, 4660)

        >>> # Response with 3 consecutive register values
        >>> payload = bytes([0x10, 3, 0xAA, 0xBB, 0xCC, 0xDD, 0xEE, 0xFF])
        >>> result = parse_register_info_response(payload)
        >>> len(result)
        3
        >>> result[0]
        (16, 48042)
        >>> result[1]
        (17, 56524)
        >>> result[2]
        (18, 65518)

        >>> # Invalid/empty response
        >>> parse_register_info_response(b'')
        []

        >>> # Truncated response (not enough data for all values)
        >>> payload = bytes([0x38, 2, 0x34, 0x12])  # Says 2 values but only 1
        >>> result = parse_register_info_response(payload)
        >>> len(result)
        1
    """
    if len(payload) < 2:
        return []

    reg_addr = payload[0]
    count = payload[1]

    # Need 2 bytes per register value
    if len(payload) < 2 + (count * 2):
        # Return partial results if we have incomplete data
        count = (len(payload) - 2) // 2

    results = []
    for i in range(count):
        offset = 2 + (i * 2)
        # Values are stored as low byte, high byte
        value_lo = payload[offset]
        value_hi = payload[offset + 1]
        value = (value_hi << 8) | value_lo

        results.append((reg_addr + i, value))

    return results
