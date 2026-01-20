"""
LCD display parsing and rendering for UV-K5 radio.

This module implements parsing and state management for UI packets (0xB5 prefix)
sent from the Quansheng UV-K5 radio. The display model tracks text elements,
status bar indicators, signal strength, and other LCD state.

UI Packet Format:
    0xB5 <packet_type> <type-specific data...>

    Where packet_type indicates the type of UI update (text, status bar,
    signal strength, etc.)

Based on QuanshengDock UI packet protocol.

Example:
    >>> display = LCDDisplay()
    >>> # Process a text draw packet
    >>> packet = b'\\xB5\\x00\\x10\\x20Hello'
    >>> updated = display.process_packet(packet)
    >>> if updated:
    ...     print(f"Text elements: {len(display.state.text_elements)}")
"""

from dataclasses import dataclass, field
from enum import IntEnum


class UIPacketType(IntEnum):
    """UI packet types from QuanshengDock protocol."""

    DRAW_TEXT = 0  # Standard text
    DRAW_TEXT_VAR = 1  # Variable size text
    DRAW_TEXT_INV = 2  # Inverted large text
    DRAW_TEXT_DBL = 3  # Double size text
    CLEAR_LINES = 5  # Clear screen lines
    STATUS_BAR = 6  # TX/RX/PS, battery, indicators
    CHANNEL_ARROW = 7  # Channel selector arrow
    SIGNAL_BAR = 8  # Signal strength bar
    FSK_DATA = 9  # FSK/Messenger data
    DTMF_DIGIT = 10  # DTMF digit received


@dataclass
class TextElement:
    """
    A text element on the display.

    Represents a single piece of text drawn at a specific position
    with optional size and inversion attributes.

    Attributes:
        x: Horizontal position (0-127)
        y: Vertical position (0-63)
        text: Text content to display
        size: Size multiplier (1=normal, 2=double)
        inverted: Whether text should be displayed inverted (white on black)
    """

    x: int
    y: int
    text: str
    size: int = 1  # 1=normal, 2=double
    inverted: bool = False


@dataclass
class StatusBar:
    """
    Radio status bar state.

    Tracks the state of all status indicators shown on the radio's
    top status bar including TX/RX state, battery level, and various
    feature indicators.

    Attributes:
        tx_active: Transmitting indicator
        rx_active: Receiving indicator
        power_save: Power save mode indicator
        battery_level: Battery charge level (0-100)
        battery_charging: Battery charging indicator
        dual_watch: Dual watch mode indicator
        cross_band: Cross-band operation indicator
        vox_enabled: Voice-activated transmit indicator
        keylock: Keypad lock indicator
    """

    tx_active: bool = False
    rx_active: bool = False
    power_save: bool = False
    battery_level: int = 100  # 0-100
    battery_charging: bool = False
    dual_watch: bool = False
    cross_band: bool = False
    vox_enabled: bool = False
    keylock: bool = False


@dataclass
class LCDState:
    """
    Complete LCD display state.

    Maintains the full state of the radio's LCD display including all
    text lines, drawn elements, status indicators, and UI state.

    Attributes:
        lines: Seven text lines (standard UV-K5 display has 7 lines)
        text_elements: List of positioned text elements
        status_bar: Status bar indicator state
        signal_strength: Signal strength in bars (0-9)
        channel_selected: Selected channel (0=A, 1=B)
    """

    lines: list[str] = field(default_factory=lambda: [""] * 7)  # 7 lines
    text_elements: list[TextElement] = field(default_factory=list)
    status_bar: StatusBar = field(default_factory=StatusBar)
    signal_strength: int = 0  # 0-9 bars
    channel_selected: int = 0  # 0 or 1 (A/B)

    def clear(self) -> None:
        """
        Clear all display content.

        Resets lines to empty strings and clears all text elements.
        Does not reset status bar or other state.
        """
        self.lines = [""] * 7
        self.text_elements = []


def parse_ui_packet(payload: bytes) -> tuple[UIPacketType, dict[str, int | bool | str]] | None:
    """
    Parse a UI packet from the radio.

    UI packets have 0xB5 as the first byte after the command header.
    This function extracts the packet type and parses type-specific data
    into a dictionary.

    Args:
        payload: Raw packet payload starting with 0xB5

    Returns:
        Tuple of (packet_type, parsed_data) or None if not a valid UI packet.
        The parsed_data dictionary contains type-specific fields:
        - DRAW_TEXT: x, y, text
        - STATUS_BAR: tx_active, rx_active, power_save, battery_level
        - SIGNAL_BAR: strength
        - CLEAR_LINES: start_line, end_line

    Examples:
        >>> # Parse a text draw packet
        >>> packet = b'\\xB5\\x00\\x10\\x20Hello'
        >>> result = parse_ui_packet(packet)
        >>> result is not None
        True
        >>> packet_type, data = result
        >>> packet_type == UIPacketType.DRAW_TEXT
        True
        >>> data['x'] == 16 and data['y'] == 32
        True

        >>> # Invalid packet returns None
        >>> parse_ui_packet(b'\\xFF\\x00')
    """
    if len(payload) < 2:
        return None

    if payload[0] != 0xB5:
        return None

    # Validate packet type is in valid range
    if payload[1] > 10:
        return None

    packet_type = UIPacketType(payload[1])
    data: dict[str, int | bool | str] = {}

    if packet_type == UIPacketType.DRAW_TEXT:  # noqa: SIM102
        # Format: 0xB5, type, x, y, text...
        if len(payload) >= 4:
            data["x"] = payload[2]
            data["y"] = payload[3]
            data["text"] = payload[4:].decode("ascii", errors="replace").rstrip("\x00")

    elif packet_type == UIPacketType.STATUS_BAR:  # noqa: SIM102
        # Format: 0xB5, type, status_byte1, status_byte2, battery, ...
        if len(payload) >= 5:
            status = payload[2]
            data["tx_active"] = bool(status & 0x01)
            data["rx_active"] = bool(status & 0x02)
            data["power_save"] = bool(status & 0x04)
            data["battery_level"] = payload[4]

    elif packet_type == UIPacketType.SIGNAL_BAR:  # noqa: SIM102
        # Format: 0xB5, type, strength
        if len(payload) >= 3:
            data["strength"] = payload[2]

    elif packet_type == UIPacketType.CLEAR_LINES:  # noqa: SIM102
        # Format: 0xB5, type, start_line, end_line
        if len(payload) >= 4:
            data["start_line"] = payload[2]
            data["end_line"] = payload[3]

    return (packet_type, data)


class LCDDisplay:
    """
    Manages LCD display state from radio packets.

    This class processes UI packets from the radio and maintains
    a complete model of the LCD display state. It handles various
    packet types including text drawing, status updates, and signal
    strength indicators.

    Attributes:
        state: Current LCD display state

    Examples:
        >>> display = LCDDisplay()
        >>> # Process a status bar update
        >>> packet = b'\\xB5\\x06\\x01\\x00\\x64'  # TX on, battery 100%
        >>> display.process_packet(packet)
        True
        >>> display.state.status_bar.tx_active
        True
    """

    def __init__(self) -> None:
        """Initialize display with clean state."""
        self.state = LCDState()

    def process_packet(self, payload: bytes) -> bool:
        """
        Process a UI packet and update display state.

        Parses the packet and updates the appropriate parts of the
        display state based on the packet type.

        Args:
            payload: Raw packet payload (should start with 0xB5)

        Returns:
            True if display was updated, False if packet was invalid
            or not a UI packet.

        Examples:
            >>> display = LCDDisplay()
            >>> # Process a text packet
            >>> text_packet = b'\\xB5\\x00\\x00\\x00Test'
            >>> display.process_packet(text_packet)
            True
            >>> len(display.state.text_elements)
            1

            >>> # Invalid packet returns False
            >>> display.process_packet(b'\\xFF\\xFF')
            False
        """
        result = parse_ui_packet(payload)
        if result is None:
            return False

        packet_type, data = result

        if packet_type == UIPacketType.DRAW_TEXT:
            x_val = data.get("x", 0)
            y_val = data.get("y", 0)
            text_val = data.get("text", "")
            elem = TextElement(
                x=int(x_val) if isinstance(x_val, int) else 0,
                y=int(y_val) if isinstance(y_val, int) else 0,
                text=str(text_val) if isinstance(text_val, str) else "",
            )
            self.state.text_elements.append(elem)
            return True

        elif packet_type == UIPacketType.STATUS_BAR:
            tx_val = data.get("tx_active", False)
            rx_val = data.get("rx_active", False)
            ps_val = data.get("power_save", False)
            batt_val = data.get("battery_level", 100)
            self.state.status_bar.tx_active = bool(tx_val) if isinstance(tx_val, bool) else False
            self.state.status_bar.rx_active = bool(rx_val) if isinstance(rx_val, bool) else False
            self.state.status_bar.power_save = bool(ps_val) if isinstance(ps_val, bool) else False
            self.state.status_bar.battery_level = (
                int(batt_val) if isinstance(batt_val, int) else 100
            )
            return True

        elif packet_type == UIPacketType.SIGNAL_BAR:
            strength_val = data.get("strength", 0)
            self.state.signal_strength = int(strength_val) if isinstance(strength_val, int) else 0
            return True

        elif packet_type == UIPacketType.CLEAR_LINES:
            self.state.text_elements = []
            return True

        return False
