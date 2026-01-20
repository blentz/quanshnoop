"""Tests for modulation mode control.

Based on QuanshengDock protocol where modulation is set via CMD_SET_MODULATION
(0x0872), not via register writes.
"""

import struct

import pytest

from quanshnoop.radio.commands import CMD_SET_MODULATION, build_set_modulation
from quanshnoop.radio.modulation import (
    ModulationMode,
    REG50_CW_MODE,
    REG50_NORMAL_MODE,
)


class TestModulationMode:
    """Test ModulationMode enum."""

    def test_modulation_mode_values(self) -> None:
        """Test that modulation modes have correct integer values."""
        assert ModulationMode.FM == 0
        assert ModulationMode.AM == 1
        assert ModulationMode.USB == 2
        assert ModulationMode.LSB == 3
        assert ModulationMode.BYP == 4

    def test_from_name_uppercase(self) -> None:
        """Test from_name with uppercase strings."""
        assert ModulationMode.from_name("FM") == ModulationMode.FM
        assert ModulationMode.from_name("AM") == ModulationMode.AM
        assert ModulationMode.from_name("USB") == ModulationMode.USB
        assert ModulationMode.from_name("LSB") == ModulationMode.LSB
        assert ModulationMode.from_name("BYP") == ModulationMode.BYP

    def test_from_name_lowercase(self) -> None:
        """Test from_name with lowercase strings (case-insensitive)."""
        assert ModulationMode.from_name("fm") == ModulationMode.FM
        assert ModulationMode.from_name("am") == ModulationMode.AM
        assert ModulationMode.from_name("usb") == ModulationMode.USB
        assert ModulationMode.from_name("lsb") == ModulationMode.LSB
        assert ModulationMode.from_name("byp") == ModulationMode.BYP

    def test_from_name_mixed_case(self) -> None:
        """Test from_name with mixed case strings."""
        assert ModulationMode.from_name("Fm") == ModulationMode.FM
        assert ModulationMode.from_name("Am") == ModulationMode.AM
        assert ModulationMode.from_name("Usb") == ModulationMode.USB
        assert ModulationMode.from_name("Lsb") == ModulationMode.LSB

    def test_from_name_invalid(self) -> None:
        """Test from_name with invalid name raises KeyError."""
        with pytest.raises(KeyError):
            ModulationMode.from_name("INVALID")

        with pytest.raises(KeyError):
            ModulationMode.from_name("DSB")

        with pytest.raises(KeyError):
            ModulationMode.from_name("")


class TestBuildSetModulation:
    """Test build_set_modulation command function."""

    def test_build_fm_mode(self) -> None:
        """Test building CMD_SET_MODULATION for FM mode."""
        cmd_id, payload = build_set_modulation(ModulationMode.FM)
        assert cmd_id == CMD_SET_MODULATION
        count, mode_val = struct.unpack("<HH", payload)
        assert count == 1
        assert mode_val == 0  # FM

    def test_build_am_mode(self) -> None:
        """Test building CMD_SET_MODULATION for AM mode."""
        cmd_id, payload = build_set_modulation(ModulationMode.AM)
        assert cmd_id == CMD_SET_MODULATION
        count, mode_val = struct.unpack("<HH", payload)
        assert count == 1
        assert mode_val == 1  # AM

    def test_build_usb_mode(self) -> None:
        """Test building CMD_SET_MODULATION for USB mode."""
        cmd_id, payload = build_set_modulation(ModulationMode.USB)
        assert cmd_id == CMD_SET_MODULATION
        count, mode_val = struct.unpack("<HH", payload)
        assert count == 1
        assert mode_val == 2  # USB

    def test_build_lsb_mode(self) -> None:
        """Test building CMD_SET_MODULATION for LSB mode."""
        cmd_id, payload = build_set_modulation(ModulationMode.LSB)
        assert cmd_id == CMD_SET_MODULATION
        count, mode_val = struct.unpack("<HH", payload)
        assert count == 1
        assert mode_val == 3  # LSB

    def test_build_byp_mode(self) -> None:
        """Test building CMD_SET_MODULATION for BYP mode."""
        cmd_id, payload = build_set_modulation(ModulationMode.BYP)
        assert cmd_id == CMD_SET_MODULATION
        count, mode_val = struct.unpack("<HH", payload)
        assert count == 1
        assert mode_val == 4  # BYP

    def test_build_all_modes(self) -> None:
        """Test building CMD_SET_MODULATION for all modes."""
        for mode in ModulationMode:
            cmd_id, payload = build_set_modulation(int(mode))
            assert cmd_id == CMD_SET_MODULATION
            assert len(payload) == 4
            count, mode_val = struct.unpack("<HH", payload)
            assert count == 1
            assert mode_val == int(mode)

    def test_payload_format(self) -> None:
        """Test payload is correctly packed as little-endian uint16 pair."""
        cmd_id, payload = build_set_modulation(2)
        assert cmd_id == 0x0872
        assert len(payload) == 4
        # Payload should be: count(u16 LE) + mode(u16 LE)
        # count = 1 = 0x0001 -> bytes: 01 00
        # mode = 2 = 0x0002 -> bytes: 02 00
        assert payload == b"\x01\x00\x02\x00"


class TestReg50Constants:
    """Test register 0x50 value constants."""

    def test_normal_mode_value(self) -> None:
        """Test REG50_NORMAL_MODE constant matches QuanshengDock."""
        assert REG50_NORMAL_MODE == 0x3B20

    def test_cw_mode_value(self) -> None:
        """Test REG50_CW_MODE constant matches QuanshengDock."""
        assert REG50_CW_MODE == 0xBB20
