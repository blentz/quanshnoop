"""
Tests for LCD display parsing and rendering.

This test suite provides comprehensive coverage of the LCD display module including:
- UIPacketType enum values
- parse_ui_packet for each packet type
- LCDDisplay.process_packet state updates
- LCDState dataclass functionality
- Error handling for malformed packets
"""

from quanshnoop.views.lcd_display import (
    LCDDisplay,
    LCDState,
    StatusBar,
    TextElement,
    UIPacketType,
    parse_ui_packet,
)


class TestUIPacketType:
    """Test UIPacketType enum."""

    def test_packet_type_values(self) -> None:
        """Test that packet types have correct integer values."""
        assert UIPacketType.DRAW_TEXT == 0
        assert UIPacketType.DRAW_TEXT_VAR == 1
        assert UIPacketType.DRAW_TEXT_INV == 2
        assert UIPacketType.DRAW_TEXT_DBL == 3
        assert UIPacketType.CLEAR_LINES == 5
        assert UIPacketType.STATUS_BAR == 6
        assert UIPacketType.CHANNEL_ARROW == 7
        assert UIPacketType.SIGNAL_BAR == 8
        assert UIPacketType.FSK_DATA == 9
        assert UIPacketType.DTMF_DIGIT == 10

    def test_packet_type_enum_members(self) -> None:
        """Test that all expected packet type members exist."""
        expected_members = {
            "DRAW_TEXT",
            "DRAW_TEXT_VAR",
            "DRAW_TEXT_INV",
            "DRAW_TEXT_DBL",
            "CLEAR_LINES",
            "STATUS_BAR",
            "CHANNEL_ARROW",
            "SIGNAL_BAR",
            "FSK_DATA",
            "DTMF_DIGIT",
        }
        actual_members = {member.name for member in UIPacketType}
        assert actual_members == expected_members

    def test_packet_type_is_int_enum(self) -> None:
        """Test that UIPacketType values can be used as integers."""
        for packet_type in UIPacketType:
            assert isinstance(int(packet_type), int)
            assert 0 <= int(packet_type) <= 10


class TestTextElement:
    """Test TextElement dataclass."""

    def test_text_element_creation(self) -> None:
        """Test creating a TextElement with all fields."""
        elem = TextElement(x=10, y=20, text="Hello", size=2, inverted=True)
        assert elem.x == 10
        assert elem.y == 20
        assert elem.text == "Hello"
        assert elem.size == 2
        assert elem.inverted is True

    def test_text_element_defaults(self) -> None:
        """Test TextElement default values."""
        elem = TextElement(x=5, y=10, text="Test")
        assert elem.size == 1
        assert elem.inverted is False

    def test_text_element_empty_text(self) -> None:
        """Test TextElement with empty text."""
        elem = TextElement(x=0, y=0, text="")
        assert elem.text == ""

    def test_text_element_coordinates(self) -> None:
        """Test TextElement with various coordinate values."""
        # Top-left corner
        elem = TextElement(x=0, y=0, text="TL")
        assert elem.x == 0 and elem.y == 0

        # Bottom-right corner (typical LCD is 128x64)
        elem = TextElement(x=127, y=63, text="BR")
        assert elem.x == 127 and elem.y == 63


class TestStatusBar:
    """Test StatusBar dataclass."""

    def test_status_bar_creation(self) -> None:
        """Test creating a StatusBar with all fields."""
        status = StatusBar(
            tx_active=True,
            rx_active=False,
            power_save=True,
            battery_level=75,
            battery_charging=True,
            dual_watch=True,
            cross_band=False,
            vox_enabled=True,
            keylock=True,
        )
        assert status.tx_active is True
        assert status.rx_active is False
        assert status.power_save is True
        assert status.battery_level == 75
        assert status.battery_charging is True
        assert status.dual_watch is True
        assert status.cross_band is False
        assert status.vox_enabled is True
        assert status.keylock is True

    def test_status_bar_defaults(self) -> None:
        """Test StatusBar default values."""
        status = StatusBar()
        assert status.tx_active is False
        assert status.rx_active is False
        assert status.power_save is False
        assert status.battery_level == 100
        assert status.battery_charging is False
        assert status.dual_watch is False
        assert status.cross_band is False
        assert status.vox_enabled is False
        assert status.keylock is False

    def test_status_bar_battery_range(self) -> None:
        """Test StatusBar with battery level edge cases."""
        # Empty battery
        status = StatusBar(battery_level=0)
        assert status.battery_level == 0

        # Full battery
        status = StatusBar(battery_level=100)
        assert status.battery_level == 100

        # Mid-range
        status = StatusBar(battery_level=50)
        assert status.battery_level == 50


class TestLCDState:
    """Test LCDState dataclass."""

    def test_lcd_state_creation(self) -> None:
        """Test creating an LCDState."""
        state = LCDState()
        assert len(state.lines) == 7
        assert all(line == "" for line in state.lines)
        assert len(state.text_elements) == 0
        assert isinstance(state.status_bar, StatusBar)
        assert state.signal_strength == 0
        assert state.channel_selected == 0

    def test_lcd_state_with_elements(self) -> None:
        """Test LCDState with text elements."""
        elem1 = TextElement(x=0, y=0, text="Line1")
        elem2 = TextElement(x=0, y=10, text="Line2")
        state = LCDState(text_elements=[elem1, elem2])
        assert len(state.text_elements) == 2
        assert state.text_elements[0].text == "Line1"
        assert state.text_elements[1].text == "Line2"

    def test_lcd_state_clear(self) -> None:
        """Test clearing LCD state."""
        state = LCDState()
        # Add some elements
        state.text_elements.append(TextElement(x=0, y=0, text="Test"))
        state.lines[0] = "Line 0"
        state.lines[1] = "Line 1"

        # Clear
        state.clear()

        # Verify cleared
        assert len(state.lines) == 7
        assert all(line == "" for line in state.lines)
        assert len(state.text_elements) == 0

    def test_lcd_state_clear_preserves_other_state(self) -> None:
        """Test that clear() preserves status bar and other state."""
        state = LCDState()
        state.status_bar.tx_active = True
        state.signal_strength = 5
        state.channel_selected = 1

        state.clear()

        # These should be preserved
        assert state.status_bar.tx_active is True
        assert state.signal_strength == 5
        assert state.channel_selected == 1

    def test_lcd_state_signal_strength_range(self) -> None:
        """Test LCDState with signal strength values."""
        state = LCDState(signal_strength=9)
        assert state.signal_strength == 9

        state = LCDState(signal_strength=0)
        assert state.signal_strength == 0

    def test_lcd_state_channel_selection(self) -> None:
        """Test LCDState channel selection."""
        # Channel A
        state = LCDState(channel_selected=0)
        assert state.channel_selected == 0

        # Channel B
        state = LCDState(channel_selected=1)
        assert state.channel_selected == 1


class TestParseUIPacket:
    """Test parse_ui_packet function."""

    def test_parse_empty_payload(self) -> None:
        """Empty payload should return None."""
        assert parse_ui_packet(b"") is None

    def test_parse_single_byte(self) -> None:
        """Single byte payload should return None."""
        assert parse_ui_packet(b"\xb5") is None

    def test_parse_wrong_prefix(self) -> None:
        """Packet without 0xB5 prefix should return None."""
        assert parse_ui_packet(b"\xff\x00\x10\x20") is None

    def test_parse_invalid_packet_type(self) -> None:
        """Packet type > 10 should return None."""
        assert parse_ui_packet(b"\xb5\x0f\x00") is None
        assert parse_ui_packet(b"\xb5\xff\x00") is None

    def test_parse_draw_text_minimal(self) -> None:
        """Parse minimal DRAW_TEXT packet."""
        packet = b"\xb5\x00\x10\x20"
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        assert packet_type == UIPacketType.DRAW_TEXT
        assert data["x"] == 0x10
        assert data["y"] == 0x20
        assert data["text"] == ""

    def test_parse_draw_text_with_text(self) -> None:
        """Parse DRAW_TEXT packet with text content."""
        packet = b"\xb5\x00\x0a\x14Hello World"
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        assert packet_type == UIPacketType.DRAW_TEXT
        assert data["x"] == 0x0A
        assert data["y"] == 0x14
        assert data["text"] == "Hello World"

    def test_parse_draw_text_with_null_terminator(self) -> None:
        """Parse DRAW_TEXT packet with null-terminated text."""
        packet = b"\xb5\x00\x00\x00Test\x00\x00"
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        assert packet_type == UIPacketType.DRAW_TEXT
        assert data["text"] == "Test"

    def test_parse_draw_text_non_ascii(self) -> None:
        """Parse DRAW_TEXT packet with non-ASCII bytes."""
        packet = b"\xb5\x00\x00\x00\xff\xfe"
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        # Should handle with errors='replace'
        assert isinstance(data["text"], str)

    def test_parse_draw_text_too_short(self) -> None:
        """Parse DRAW_TEXT packet that's too short."""
        packet = b"\xb5\x00\x00"  # Missing y coordinate
        result = parse_ui_packet(packet)
        assert result is not None
        # Should return empty data dict
        packet_type, data = result
        assert packet_type == UIPacketType.DRAW_TEXT
        assert "x" not in data

    def test_parse_status_bar_all_flags(self) -> None:
        """Parse STATUS_BAR packet with all flags set."""
        # status byte: 0x07 = 0b00000111 (TX|RX|PS all set)
        packet = b"\xb5\x06\x07\x00\x4b"  # battery=75
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        assert packet_type == UIPacketType.STATUS_BAR
        assert data["tx_active"] is True
        assert data["rx_active"] is True
        assert data["power_save"] is True
        assert data["battery_level"] == 0x4B

    def test_parse_status_bar_no_flags(self) -> None:
        """Parse STATUS_BAR packet with no flags set."""
        packet = b"\xb5\x06\x00\x00\x64"  # battery=100
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        assert packet_type == UIPacketType.STATUS_BAR
        assert data["tx_active"] is False
        assert data["rx_active"] is False
        assert data["power_save"] is False
        assert data["battery_level"] == 0x64

    def test_parse_status_bar_individual_flags(self) -> None:
        """Parse STATUS_BAR packet with individual flags."""
        # Only TX
        packet = b"\xb5\x06\x01\x00\x50"
        result = parse_ui_packet(packet)
        assert result is not None
        _, data = result
        assert data["tx_active"] is True
        assert data["rx_active"] is False

        # Only RX
        packet = b"\xb5\x06\x02\x00\x50"
        result = parse_ui_packet(packet)
        assert result is not None
        _, data = result
        assert data["tx_active"] is False
        assert data["rx_active"] is True

        # Only Power Save
        packet = b"\xb5\x06\x04\x00\x50"
        result = parse_ui_packet(packet)
        assert result is not None
        _, data = result
        assert data["power_save"] is True

    def test_parse_status_bar_too_short(self) -> None:
        """Parse STATUS_BAR packet that's too short."""
        packet = b"\xb5\x06\x00\x00"  # Missing battery byte
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        assert packet_type == UIPacketType.STATUS_BAR
        assert "tx_active" not in data

    def test_parse_signal_bar(self) -> None:
        """Parse SIGNAL_BAR packet."""
        # Signal strength = 5
        packet = b"\xb5\x08\x05"
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        assert packet_type == UIPacketType.SIGNAL_BAR
        assert data["strength"] == 5

    def test_parse_signal_bar_range(self) -> None:
        """Parse SIGNAL_BAR packet with various strengths."""
        # Minimum (0 bars)
        packet = b"\xb5\x08\x00"
        result = parse_ui_packet(packet)
        assert result is not None
        assert result[1]["strength"] == 0

        # Maximum (9 bars)
        packet = b"\xb5\x08\x09"
        result = parse_ui_packet(packet)
        assert result is not None
        assert result[1]["strength"] == 9

    def test_parse_signal_bar_too_short(self) -> None:
        """Parse SIGNAL_BAR packet that's too short."""
        packet = b"\xb5\x08"
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        assert packet_type == UIPacketType.SIGNAL_BAR
        assert "strength" not in data

    def test_parse_clear_lines(self) -> None:
        """Parse CLEAR_LINES packet."""
        packet = b"\xb5\x05\x00\x03"  # Clear lines 0-3
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        assert packet_type == UIPacketType.CLEAR_LINES
        assert data["start_line"] == 0
        assert data["end_line"] == 3

    def test_parse_clear_lines_range(self) -> None:
        """Parse CLEAR_LINES packet with various ranges."""
        # Clear all lines
        packet = b"\xb5\x05\x00\x06"
        result = parse_ui_packet(packet)
        assert result is not None
        assert result[1]["start_line"] == 0
        assert result[1]["end_line"] == 6

        # Clear single line
        packet = b"\xb5\x05\x02\x02"
        result = parse_ui_packet(packet)
        assert result is not None
        assert result[1]["start_line"] == 2
        assert result[1]["end_line"] == 2

    def test_parse_clear_lines_too_short(self) -> None:
        """Parse CLEAR_LINES packet that's too short."""
        packet = b"\xb5\x05\x00"
        result = parse_ui_packet(packet)
        assert result is not None
        packet_type, data = result
        assert packet_type == UIPacketType.CLEAR_LINES
        assert "start_line" not in data

    def test_parse_all_packet_types(self) -> None:
        """Verify all packet types can be parsed."""
        test_packets = [
            (b"\xb5\x00\x00\x00", UIPacketType.DRAW_TEXT),
            (b"\xb5\x01\x00\x00", UIPacketType.DRAW_TEXT_VAR),
            (b"\xb5\x02\x00\x00", UIPacketType.DRAW_TEXT_INV),
            (b"\xb5\x03\x00\x00", UIPacketType.DRAW_TEXT_DBL),
            (b"\xb5\x05\x00\x00", UIPacketType.CLEAR_LINES),
            (b"\xb5\x06\x00\x00\x00", UIPacketType.STATUS_BAR),
            (b"\xb5\x07\x00", UIPacketType.CHANNEL_ARROW),
            (b"\xb5\x08\x00", UIPacketType.SIGNAL_BAR),
            (b"\xb5\x09\x00", UIPacketType.FSK_DATA),
            (b"\xb5\x0a\x00", UIPacketType.DTMF_DIGIT),
        ]

        for packet, expected_type in test_packets:
            result = parse_ui_packet(packet)
            assert result is not None
            packet_type, _ = result
            assert packet_type == expected_type


class TestLCDDisplay:
    """Test LCDDisplay class."""

    def test_lcd_display_initialization(self) -> None:
        """Test creating an LCDDisplay."""
        display = LCDDisplay()
        assert isinstance(display.state, LCDState)
        assert len(display.state.text_elements) == 0

    def test_process_packet_invalid(self) -> None:
        """Test processing invalid packet."""
        display = LCDDisplay()
        # Not a UI packet
        assert display.process_packet(b"\xff\xff") is False

    def test_process_packet_empty(self) -> None:
        """Test processing empty packet."""
        display = LCDDisplay()
        assert display.process_packet(b"") is False

    def test_process_draw_text(self) -> None:
        """Test processing DRAW_TEXT packet."""
        display = LCDDisplay()
        packet = b"\xb5\x00\x10\x20Hello"

        updated = display.process_packet(packet)
        assert updated is True
        assert len(display.state.text_elements) == 1

        elem = display.state.text_elements[0]
        assert elem.x == 0x10
        assert elem.y == 0x20
        assert elem.text == "Hello"

    def test_process_multiple_text_elements(self) -> None:
        """Test processing multiple DRAW_TEXT packets."""
        display = LCDDisplay()

        display.process_packet(b"\xb5\x00\x00\x00First")
        display.process_packet(b"\xb5\x00\x00\x10Second")
        display.process_packet(b"\xb5\x00\x10\x00Third")

        assert len(display.state.text_elements) == 3
        assert display.state.text_elements[0].text == "First"
        assert display.state.text_elements[1].text == "Second"
        assert display.state.text_elements[2].text == "Third"

    def test_process_status_bar(self) -> None:
        """Test processing STATUS_BAR packet."""
        display = LCDDisplay()
        # TX on, battery 75%
        packet = b"\xb5\x06\x01\x00\x4b"

        updated = display.process_packet(packet)
        assert updated is True
        assert display.state.status_bar.tx_active is True
        assert display.state.status_bar.rx_active is False
        assert display.state.status_bar.battery_level == 0x4B

    def test_process_status_bar_updates(self) -> None:
        """Test that STATUS_BAR updates overwrite previous state."""
        display = LCDDisplay()

        # Set TX on
        display.process_packet(b"\xb5\x06\x01\x00\x64")
        assert display.state.status_bar.tx_active is True

        # Turn TX off
        display.process_packet(b"\xb5\x06\x00\x00\x32")
        assert display.state.status_bar.tx_active is False
        assert display.state.status_bar.battery_level == 0x32

    def test_process_signal_bar(self) -> None:
        """Test processing SIGNAL_BAR packet."""
        display = LCDDisplay()
        packet = b"\xb5\x08\x07"  # 7 bars

        updated = display.process_packet(packet)
        assert updated is True
        assert display.state.signal_strength == 7

    def test_process_signal_bar_updates(self) -> None:
        """Test that SIGNAL_BAR updates overwrite previous state."""
        display = LCDDisplay()

        display.process_packet(b"\xb5\x08\x05")
        assert display.state.signal_strength == 5

        display.process_packet(b"\xb5\x08\x09")
        assert display.state.signal_strength == 9

    def test_process_clear_lines(self) -> None:
        """Test processing CLEAR_LINES packet."""
        display = LCDDisplay()

        # Add some text elements
        display.process_packet(b"\xb5\x00\x00\x00Text1")
        display.process_packet(b"\xb5\x00\x10\x10Text2")
        assert len(display.state.text_elements) == 2

        # Clear
        updated = display.process_packet(b"\xb5\x05\x00\x06")
        assert updated is True
        assert len(display.state.text_elements) == 0

    def test_process_unhandled_packet_types(self) -> None:
        """Test processing packet types that don't update state."""
        display = LCDDisplay()

        # These packet types are recognized but don't update state yet
        unhandled_types = [
            b"\xb5\x01\x00\x00",  # DRAW_TEXT_VAR
            b"\xb5\x02\x00\x00",  # DRAW_TEXT_INV
            b"\xb5\x03\x00\x00",  # DRAW_TEXT_DBL
            b"\xb5\x07\x00",  # CHANNEL_ARROW
            b"\xb5\x09\x00",  # FSK_DATA
            b"\xb5\x0a\x00",  # DTMF_DIGIT
        ]

        for packet in unhandled_types:
            # Should parse successfully but return False (not implemented)
            updated = display.process_packet(packet)
            assert updated is False

    def test_process_mixed_packets(self) -> None:
        """Test processing a mix of different packet types."""
        display = LCDDisplay()

        # Text
        display.process_packet(b"\xb5\x00\x00\x00Frequency")
        assert len(display.state.text_elements) == 1

        # Status
        display.process_packet(b"\xb5\x06\x02\x00\x50")
        assert display.state.status_bar.rx_active is True

        # Signal
        display.process_packet(b"\xb5\x08\x06")
        assert display.state.signal_strength == 6

        # Another text
        display.process_packet(b"\xb5\x00\x00\x10Channel")
        assert len(display.state.text_elements) == 2

        # Verify all state is preserved
        assert display.state.text_elements[0].text == "Frequency"
        assert display.state.text_elements[1].text == "Channel"
        assert display.state.status_bar.rx_active is True
        assert display.state.signal_strength == 6

    def test_process_preserves_unrelated_state(self) -> None:
        """Test that processing packets preserves unrelated state."""
        display = LCDDisplay()

        # Set up initial state
        display.state.channel_selected = 1
        display.state.signal_strength = 3
        display.state.status_bar.battery_level = 50

        # Process text packet - should not affect other state
        display.process_packet(b"\xb5\x00\x00\x00Test")

        assert display.state.channel_selected == 1
        assert display.state.signal_strength == 3
        assert display.state.status_bar.battery_level == 50


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_parse_packet_with_extra_data(self) -> None:
        """Test parsing packet with extra trailing data."""
        # Extra bytes should be included in text
        packet = b"\xb5\x00\x00\x00Hello\xff\xff"
        result = parse_ui_packet(packet)
        assert result is not None
        assert len(result[1]["text"]) > 5  # type: ignore[arg-type]

    def test_process_packet_defensive_get(self) -> None:
        """Test that process_packet handles missing data keys."""
        display = LCDDisplay()

        # Too short packet - parse succeeds but data dict is empty
        packet = b"\xb5\x00"  # DRAW_TEXT but too short
        updated = display.process_packet(packet)

        # Should handle gracefully with default values
        # May or may not add element depending on implementation
        assert isinstance(updated, bool)

    def test_text_element_special_characters(self) -> None:
        """Test text element with special characters."""
        elem = TextElement(x=0, y=0, text="!@#$%^&*()")
        assert elem.text == "!@#$%^&*()"

    def test_status_bar_boundary_values(self) -> None:
        """Test status bar with boundary battery values."""
        status = StatusBar(battery_level=0)
        assert status.battery_level == 0

        status = StatusBar(battery_level=255)
        assert status.battery_level == 255

    def test_lcd_state_many_text_elements(self) -> None:
        """Test LCD state with many text elements."""
        display = LCDDisplay()

        # Add 100 text elements
        for i in range(100):
            packet = b"\xb5\x00\x00\x00" + f"Text{i}".encode("ascii")
            display.process_packet(packet)

        assert len(display.state.text_elements) == 100

    def test_parse_ui_packet_type_boundary(self) -> None:
        """Test parsing packet with packet type at boundary."""
        # Type 10 is valid (DTMF_DIGIT)
        result = parse_ui_packet(b"\xb5\x0a\x00")
        assert result is not None
        assert result[0] == UIPacketType.DTMF_DIGIT

        # Type 11 is invalid
        result = parse_ui_packet(b"\xb5\x0b\x00")
        assert result is None
