"""
Tests for GPIO control functionality.

This test suite provides comprehensive coverage of GPIO control:
- GPIO port and action enum values
- GPIO pin constant definitions
- build_write_gpio command building and validation
- build_read_gpio command building
- Convenience functions (flashlight, audio path)
- Edge cases and error handling
"""

import struct

import pytest

from quanshnoop.radio.commands import CMD_READ_GPIO, CMD_WRITE_GPIO
from quanshnoop.radio.gpio import (
    GPIOAction,
    GPIOPin,
    GPIOPort,
    build_read_gpio,
    build_write_gpio,
    disable_audio_path,
    enable_audio_path,
    flashlight_off,
    flashlight_on,
)


class TestGPIOPortEnum:
    """Test GPIO port enumeration values."""

    def test_gpio_port_values(self) -> None:
        """Test GPIO port enum has correct values."""
        assert GPIOPort.PORT_A == 0
        assert GPIOPort.PORT_B == 1
        assert GPIOPort.PORT_C == 2

    def test_gpio_port_unique(self) -> None:
        """Test all GPIO port values are unique."""
        ports = [GPIOPort.PORT_A, GPIOPort.PORT_B, GPIOPort.PORT_C]
        assert len(ports) == len(set(ports))

    def test_gpio_port_int_conversion(self) -> None:
        """Test GPIO ports can be converted to int."""
        assert int(GPIOPort.PORT_A) == 0
        assert int(GPIOPort.PORT_B) == 1
        assert int(GPIOPort.PORT_C) == 2


class TestGPIOActionEnum:
    """Test GPIO action enumeration values."""

    def test_gpio_action_set_values(self) -> None:
        """Test SET action values correspond to ports."""
        assert GPIOAction.SET_A == 0
        assert GPIOAction.SET_B == 1
        assert GPIOAction.SET_C == 2

    def test_gpio_action_clear_values(self) -> None:
        """Test CLEAR action values are offset by 3."""
        assert GPIOAction.CLEAR_A == 3
        assert GPIOAction.CLEAR_B == 4
        assert GPIOAction.CLEAR_C == 5

    def test_gpio_action_unique(self) -> None:
        """Test all GPIO action values are unique."""
        actions = [
            GPIOAction.SET_A,
            GPIOAction.SET_B,
            GPIOAction.SET_C,
            GPIOAction.CLEAR_A,
            GPIOAction.CLEAR_B,
            GPIOAction.CLEAR_C,
        ]
        assert len(actions) == len(set(actions))

    def test_gpio_action_int_conversion(self) -> None:
        """Test GPIO actions can be converted to int."""
        assert int(GPIOAction.SET_A) == 0
        assert int(GPIOAction.CLEAR_C) == 5


class TestGPIOPinDefinitions:
    """Test GPIO pin constant definitions."""

    def test_backlight_pin(self) -> None:
        """Test backlight pin is Port B, Pin 6."""
        assert GPIOPin.BACKLIGHT == (GPIOPort.PORT_B, 6)

    def test_flashlight_pin(self) -> None:
        """Test flashlight pin is Port C, Pin 3."""
        assert GPIOPin.FLASHLIGHT == (GPIOPort.PORT_C, 3)

    def test_audio_path_pin(self) -> None:
        """Test audio path pin is Port C, Pin 4."""
        assert GPIOPin.AUDIO_PATH == (GPIOPort.PORT_C, 4)

    def test_ptt_pin(self) -> None:
        """Test PTT button pin is Port C, Pin 5."""
        assert GPIOPin.PTT == (GPIOPort.PORT_C, 5)

    def test_all_pins_valid_range(self) -> None:
        """Test all pin numbers are in valid range (0-15)."""
        pins = [
            GPIOPin.BACKLIGHT,
            GPIOPin.FLASHLIGHT,
            GPIOPin.AUDIO_PATH,
            GPIOPin.PTT,
        ]
        for _port, pin in pins:
            assert 0 <= pin <= 15


class TestBuildWriteGPIO:
    """Test GPIO write command building."""

    def test_build_write_gpio_set_port_a(self) -> None:
        """Test setting pin high on Port A."""
        cmd_id, payload = build_write_gpio(GPIOPort.PORT_A, 5, high=True)

        assert cmd_id == CMD_WRITE_GPIO
        assert len(payload) == 3

        count, action, pin = struct.unpack("<BBB", payload)
        assert count == 1
        assert action == GPIOAction.SET_A  # 0
        assert pin == 5

    def test_build_write_gpio_set_port_b(self) -> None:
        """Test setting pin high on Port B."""
        cmd_id, payload = build_write_gpio(GPIOPort.PORT_B, 6, high=True)

        assert cmd_id == CMD_WRITE_GPIO
        assert len(payload) == 3

        count, action, pin = struct.unpack("<BBB", payload)
        assert count == 1
        assert action == GPIOAction.SET_B  # 1
        assert pin == 6

    def test_build_write_gpio_set_port_c(self) -> None:
        """Test setting pin high on Port C."""
        cmd_id, payload = build_write_gpio(GPIOPort.PORT_C, 3, high=True)

        assert cmd_id == CMD_WRITE_GPIO
        assert len(payload) == 3

        count, action, pin = struct.unpack("<BBB", payload)
        assert count == 1
        assert action == GPIOAction.SET_C  # 2
        assert pin == 3

    def test_build_write_gpio_clear_port_a(self) -> None:
        """Test setting pin low on Port A."""
        cmd_id, payload = build_write_gpio(GPIOPort.PORT_A, 10, high=False)

        assert cmd_id == CMD_WRITE_GPIO
        assert len(payload) == 3

        count, action, pin = struct.unpack("<BBB", payload)
        assert count == 1
        assert action == GPIOAction.CLEAR_A  # 3
        assert pin == 10

    def test_build_write_gpio_clear_port_b(self) -> None:
        """Test setting pin low on Port B."""
        cmd_id, payload = build_write_gpio(GPIOPort.PORT_B, 6, high=False)

        assert cmd_id == CMD_WRITE_GPIO
        assert len(payload) == 3

        count, action, pin = struct.unpack("<BBB", payload)
        assert count == 1
        assert action == GPIOAction.CLEAR_B  # 4
        assert pin == 6

    def test_build_write_gpio_clear_port_c(self) -> None:
        """Test setting pin low on Port C."""
        cmd_id, payload = build_write_gpio(GPIOPort.PORT_C, 4, high=False)

        assert cmd_id == CMD_WRITE_GPIO
        assert len(payload) == 3

        count, action, pin = struct.unpack("<BBB", payload)
        assert count == 1
        assert action == GPIOAction.CLEAR_C  # 5
        assert pin == 4

    def test_build_write_gpio_pin_zero(self) -> None:
        """Test writing to pin 0."""
        cmd_id, payload = build_write_gpio(GPIOPort.PORT_C, 0, high=True)

        assert cmd_id == CMD_WRITE_GPIO
        count, action, pin = struct.unpack("<BBB", payload)
        assert pin == 0

    def test_build_write_gpio_pin_fifteen(self) -> None:
        """Test writing to pin 15."""
        cmd_id, payload = build_write_gpio(GPIOPort.PORT_B, 15, high=True)

        assert cmd_id == CMD_WRITE_GPIO
        count, action, pin = struct.unpack("<BBB", payload)
        assert pin == 15

    def test_build_write_gpio_all_pins(self) -> None:
        """Test writing to all valid pin numbers (0-15)."""
        for pin_num in range(16):
            cmd_id, payload = build_write_gpio(GPIOPort.PORT_C, pin_num, high=True)
            assert cmd_id == CMD_WRITE_GPIO
            count, action, pin = struct.unpack("<BBB", payload)
            assert pin == pin_num

    def test_build_write_gpio_all_ports(self) -> None:
        """Test writing to all GPIO ports."""
        ports = [GPIOPort.PORT_A, GPIOPort.PORT_B, GPIOPort.PORT_C]
        expected_set_actions = [GPIOAction.SET_A, GPIOAction.SET_B, GPIOAction.SET_C]
        expected_clear_actions = [GPIOAction.CLEAR_A, GPIOAction.CLEAR_B, GPIOAction.CLEAR_C]

        for port, expected_set, expected_clear in zip(
            ports, expected_set_actions, expected_clear_actions, strict=True
        ):
            # Test SET
            cmd_id, payload = build_write_gpio(port, 5, high=True)
            count, action, pin = struct.unpack("<BBB", payload)
            assert action == expected_set

            # Test CLEAR
            cmd_id, payload = build_write_gpio(port, 5, high=False)
            count, action, pin = struct.unpack("<BBB", payload)
            assert action == expected_clear

    def test_build_write_gpio_invalid_pin_negative(self) -> None:
        """Test negative pin number raises ValueError."""
        with pytest.raises(ValueError, match="Pin must be 0-15"):
            build_write_gpio(GPIOPort.PORT_C, -1, high=True)

    def test_build_write_gpio_invalid_pin_too_high(self) -> None:
        """Test pin number > 15 raises ValueError."""
        with pytest.raises(ValueError, match="Pin must be 0-15"):
            build_write_gpio(GPIOPort.PORT_C, 16, high=True)

    def test_build_write_gpio_invalid_pin_way_too_high(self) -> None:
        """Test very large pin number raises ValueError."""
        with pytest.raises(ValueError, match="Pin must be 0-15"):
            build_write_gpio(GPIOPort.PORT_C, 100, high=True)

    def test_build_write_gpio_payload_structure(self) -> None:
        """Test payload structure is correct."""
        cmd_id, payload = build_write_gpio(GPIOPort.PORT_C, 3, high=True)

        # Should be 3 bytes total
        assert len(payload) == 3

        # All fields should be uint8
        count, action, pin = struct.unpack("<BBB", payload)
        assert 0 <= count <= 255
        assert 0 <= action <= 255
        assert 0 <= pin <= 255


class TestBuildReadGPIO:
    """Test GPIO read command building."""

    def test_build_read_gpio_port_a(self) -> None:
        """Test reading Port A state."""
        cmd_id, payload = build_read_gpio(GPIOPort.PORT_A)

        assert cmd_id == CMD_READ_GPIO
        assert len(payload) == 1

        port = struct.unpack("<B", payload)[0]
        assert port == GPIOPort.PORT_A

    def test_build_read_gpio_port_b(self) -> None:
        """Test reading Port B state."""
        cmd_id, payload = build_read_gpio(GPIOPort.PORT_B)

        assert cmd_id == CMD_READ_GPIO
        assert len(payload) == 1

        port = struct.unpack("<B", payload)[0]
        assert port == GPIOPort.PORT_B

    def test_build_read_gpio_port_c(self) -> None:
        """Test reading Port C state."""
        cmd_id, payload = build_read_gpio(GPIOPort.PORT_C)

        assert cmd_id == CMD_READ_GPIO
        assert len(payload) == 1

        port = struct.unpack("<B", payload)[0]
        assert port == GPIOPort.PORT_C

    def test_build_read_gpio_all_ports(self) -> None:
        """Test reading all GPIO ports."""
        ports = [GPIOPort.PORT_A, GPIOPort.PORT_B, GPIOPort.PORT_C]

        for port_enum in ports:
            cmd_id, payload = build_read_gpio(port_enum)
            assert cmd_id == CMD_READ_GPIO
            assert len(payload) == 1
            port_value = struct.unpack("<B", payload)[0]
            assert port_value == int(port_enum)


class TestFlashlightFunctions:
    """Test flashlight convenience functions."""

    def test_flashlight_on(self) -> None:
        """Test flashlight_on builds correct command."""
        cmd_id, payload = flashlight_on()

        assert cmd_id == CMD_WRITE_GPIO
        assert len(payload) == 3

        count, action, pin = struct.unpack("<BBB", payload)
        assert count == 1
        assert action == GPIOAction.SET_C  # Port C set high
        assert pin == 3  # Flashlight pin

    def test_flashlight_off(self) -> None:
        """Test flashlight_off builds correct command."""
        cmd_id, payload = flashlight_off()

        assert cmd_id == CMD_WRITE_GPIO
        assert len(payload) == 3

        count, action, pin = struct.unpack("<BBB", payload)
        assert count == 1
        assert action == GPIOAction.CLEAR_C  # Port C set low
        assert pin == 3  # Flashlight pin

    def test_flashlight_on_off_different(self) -> None:
        """Test on and off commands are different."""
        _, on_payload = flashlight_on()
        _, off_payload = flashlight_off()

        assert on_payload != off_payload

    def test_flashlight_toggle_sequence(self) -> None:
        """Test flashlight can be toggled on/off."""
        # Turn on
        cmd_id_on, payload_on = flashlight_on()
        assert cmd_id_on == CMD_WRITE_GPIO
        _, action_on, _ = struct.unpack("<BBB", payload_on)
        assert action_on == GPIOAction.SET_C

        # Turn off
        cmd_id_off, payload_off = flashlight_off()
        assert cmd_id_off == CMD_WRITE_GPIO
        _, action_off, _ = struct.unpack("<BBB", payload_off)
        assert action_off == GPIOAction.CLEAR_C


class TestAudioPathFunctions:
    """Test audio path convenience functions."""

    def test_enable_audio_path(self) -> None:
        """Test enable_audio_path builds correct command."""
        cmd_id, payload = enable_audio_path()

        assert cmd_id == CMD_WRITE_GPIO
        assert len(payload) == 3

        count, action, pin = struct.unpack("<BBB", payload)
        assert count == 1
        assert action == GPIOAction.SET_C  # Port C set high
        assert pin == 4  # Audio path pin

    def test_disable_audio_path(self) -> None:
        """Test disable_audio_path builds correct command."""
        cmd_id, payload = disable_audio_path()

        assert cmd_id == CMD_WRITE_GPIO
        assert len(payload) == 3

        count, action, pin = struct.unpack("<BBB", payload)
        assert count == 1
        assert action == GPIOAction.CLEAR_C  # Port C set low
        assert pin == 4  # Audio path pin

    def test_audio_path_enable_disable_different(self) -> None:
        """Test enable and disable commands are different."""
        _, enable_payload = enable_audio_path()
        _, disable_payload = disable_audio_path()

        assert enable_payload != disable_payload

    def test_audio_path_toggle_sequence(self) -> None:
        """Test audio path can be toggled enable/disable."""
        # Enable
        cmd_id_enable, payload_enable = enable_audio_path()
        assert cmd_id_enable == CMD_WRITE_GPIO
        _, action_enable, _ = struct.unpack("<BBB", payload_enable)
        assert action_enable == GPIOAction.SET_C

        # Disable
        cmd_id_disable, payload_disable = disable_audio_path()
        assert cmd_id_disable == CMD_WRITE_GPIO
        _, action_disable, _ = struct.unpack("<BBB", payload_disable)
        assert action_disable == GPIOAction.CLEAR_C


class TestGPIOCrossFunctional:
    """Test cross-functional GPIO operations."""

    def test_flashlight_and_audio_use_different_pins(self) -> None:
        """Test flashlight and audio path use different pins."""
        _, flashlight_payload = flashlight_on()
        _, audio_payload = enable_audio_path()

        # Extract pin numbers
        _, _, flashlight_pin = struct.unpack("<BBB", flashlight_payload)
        _, _, audio_pin = struct.unpack("<BBB", audio_payload)

        assert flashlight_pin != audio_pin
        assert flashlight_pin == 3
        assert audio_pin == 4

    def test_all_convenience_functions_use_correct_command(self) -> None:
        """Test all convenience functions use CMD_WRITE_GPIO."""
        functions = [
            flashlight_on,
            flashlight_off,
            enable_audio_path,
            disable_audio_path,
        ]

        for func in functions:
            cmd_id, _ = func()
            assert cmd_id == CMD_WRITE_GPIO

    def test_convenience_functions_payload_length(self) -> None:
        """Test all convenience functions produce 3-byte payloads."""
        functions = [
            flashlight_on,
            flashlight_off,
            enable_audio_path,
            disable_audio_path,
        ]

        for func in functions:
            _, payload = func()
            assert len(payload) == 3

    def test_build_write_gpio_matches_flashlight_on(self) -> None:
        """Test build_write_gpio produces same result as flashlight_on."""
        _, manual_payload = build_write_gpio(GPIOPort.PORT_C, 3, high=True)
        _, convenience_payload = flashlight_on()

        assert manual_payload == convenience_payload

    def test_build_write_gpio_matches_audio_enable(self) -> None:
        """Test build_write_gpio produces same result as enable_audio_path."""
        _, manual_payload = build_write_gpio(GPIOPort.PORT_C, 4, high=True)
        _, convenience_payload = enable_audio_path()

        assert manual_payload == convenience_payload


class TestGPIOActionCalculation:
    """Test GPIO action calculation logic."""

    def test_set_action_calculation(self) -> None:
        """Test SET action is port value for high=True."""
        # Port A (0) -> SET_A (0)
        _, payload = build_write_gpio(GPIOPort.PORT_A, 0, high=True)
        _, action, _ = struct.unpack("<BBB", payload)
        assert action == 0

        # Port B (1) -> SET_B (1)
        _, payload = build_write_gpio(GPIOPort.PORT_B, 0, high=True)
        _, action, _ = struct.unpack("<BBB", payload)
        assert action == 1

        # Port C (2) -> SET_C (2)
        _, payload = build_write_gpio(GPIOPort.PORT_C, 0, high=True)
        _, action, _ = struct.unpack("<BBB", payload)
        assert action == 2

    def test_clear_action_calculation(self) -> None:
        """Test CLEAR action is port value + 3 for high=False."""
        # Port A (0) -> CLEAR_A (3)
        _, payload = build_write_gpio(GPIOPort.PORT_A, 0, high=False)
        _, action, _ = struct.unpack("<BBB", payload)
        assert action == 3

        # Port B (1) -> CLEAR_B (4)
        _, payload = build_write_gpio(GPIOPort.PORT_B, 0, high=False)
        _, action, _ = struct.unpack("<BBB", payload)
        assert action == 4

        # Port C (2) -> CLEAR_C (5)
        _, payload = build_write_gpio(GPIOPort.PORT_C, 0, high=False)
        _, action, _ = struct.unpack("<BBB", payload)
        assert action == 5


class TestGPIOEdgeCases:
    """Test GPIO edge cases and boundary conditions."""

    def test_multiple_writes_to_same_pin(self) -> None:
        """Test writing to same pin multiple times produces same result."""
        cmd_id_1, payload_1 = build_write_gpio(GPIOPort.PORT_C, 3, high=True)
        cmd_id_2, payload_2 = build_write_gpio(GPIOPort.PORT_C, 3, high=True)

        assert cmd_id_1 == cmd_id_2
        assert payload_1 == payload_2

    def test_write_all_pins_on_port(self) -> None:
        """Test writing to all pins on a port."""
        for pin in range(16):
            cmd_id, payload = build_write_gpio(GPIOPort.PORT_B, pin, high=True)
            assert cmd_id == CMD_WRITE_GPIO
            _, _, payload_pin = struct.unpack("<BBB", payload)
            assert payload_pin == pin

    def test_alternating_high_low(self) -> None:
        """Test alternating between high and low states."""
        for _ in range(5):
            # High
            cmd_id_high, payload_high = build_write_gpio(GPIOPort.PORT_C, 5, high=True)
            _, action_high, _ = struct.unpack("<BBB", payload_high)
            assert action_high == GPIOAction.SET_C

            # Low
            cmd_id_low, payload_low = build_write_gpio(GPIOPort.PORT_C, 5, high=False)
            _, action_low, _ = struct.unpack("<BBB", payload_low)
            assert action_low == GPIOAction.CLEAR_C
