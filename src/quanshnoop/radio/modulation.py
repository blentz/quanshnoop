"""Modulation mode control for BK4819 radio chip.

This module implements modulation mode switching based on the QuanshengDock
firmware protocol. Modulation is set via CMD_SET_MODULATION (0x0872), NOT
by writing to register 0x7E directly.

Protocol (from QuanshengDock BK4819.cs):
    SendCommand(0x872, (ushort)1, vfom);
    SendCommand(Packet.WriteRegisters, (ushort)1, (ushort)0x50, ...);

Where vfom values are:
    0 = FM (Frequency Modulation)
    1 = AM (Amplitude Modulation)
    2 = USB (Upper Sideband)
    3 = LSB (Lower Sideband) - may not be supported
    4 = BYP (Bypass)

Special modes (not currently supported):
    100 = CW (Continuous Wave)
    101 = CW with sidetone
    102 = DTMF mode
"""

from enum import IntEnum


class ModulationMode(IntEnum):
    """
    BK4819 modulation modes used with CMD_SET_MODULATION (0x0872).

    These values are sent as the mode parameter to the firmware's
    modulation command handler.
    """

    FM = 0  # Frequency Modulation (narrow FM)
    AM = 1  # Amplitude Modulation
    USB = 2  # Upper Sideband (SSB)
    LSB = 3  # Lower Sideband (SSB) - may not be supported by all firmware
    BYP = 4  # Bypass (raw/direct audio)

    @classmethod
    def from_name(cls, name: str) -> "ModulationMode":
        """Get mode by name (case-insensitive)."""
        return cls[name.upper()]


# Register 0x50 values for audio path configuration
# From QuanshengDock BK4819.cs:
#   (ushort)(vfoMode.Value >= 100 ? 0xbb20 : 0x3b20)
REG50_NORMAL_MODE = 0x3B20  # FM/AM/USB/LSB
REG50_CW_MODE = 0xBB20  # CW modes (100, 101, 102)
