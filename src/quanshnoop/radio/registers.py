"""
BK4819 Radio Transceiver Chip Register Definitions.

This module defines the register addresses for the BK4819 radio transceiver
chip used in the Quansheng UV-K5 radio. These registers control various
radio functions including frequency synthesis, modulation, power control,
and audio processing.

Register Access:
    Use commands.build_read_registers() and commands.build_write_registers()
    to access these registers via the radio protocol.

Example:
    >>> from quanshnoop.radio.registers import BK4819Registers
    >>> from quanshnoop.radio.commands import build_read_registers
    >>> # Read the RSSI register
    >>> cmd_id, payload = build_read_registers(BK4819Registers.RSSI)
"""


class BK4819Registers:
    """
    BK4819 chip register definitions.

    All register addresses are 7-bit (0x00-0x7F) and store 16-bit values.
    Register definitions are based on reverse engineering and publicly
    available documentation.

    Register Categories:
        - Frequency control: FREQ_LOW, FREQ_HIGH, BAND_SELECT
        - Modulation: MODULATION, BANDWIDTH
        - TX control: TX_POWER, TX_ENABLE
        - Audio: MIC_GAIN, AF_CONTROL
        - AGC: AGC_0, AGC_1, AGC_2, AGC_3
        - RSSI: RSSI

    Note:
        Register values and behavior may vary across firmware versions.
        Always test register changes in a safe environment before deploying
        to production use.
    """

    # Frequency control registers
    FREQ_LOW = 0x38  # Frequency synthesizer low word
    FREQ_HIGH = 0x39  # Frequency synthesizer high word
    BAND_SELECT = 0x33  # Band selection control

    # Modulation control registers
    MODULATION = 0x7E  # Modulation mode (FM/AM/USB)
    BANDWIDTH = 0x43  # Channel bandwidth (wide/narrow)

    # TX control registers
    TX_POWER = 0x36  # TX power level control
    TX_ENABLE = 0x30  # TX enable/disable

    # Audio control registers
    MIC_GAIN = 0x7D  # Microphone gain control
    AF_CONTROL = 0x50  # Audio frequency control

    # AGC (Automatic Gain Control) registers
    AGC_0 = 0x10  # AGC configuration 0
    AGC_1 = 0x11  # AGC configuration 1
    AGC_2 = 0x12  # AGC configuration 2
    AGC_3 = 0x13  # AGC configuration 3

    # RSSI (Received Signal Strength Indicator)
    RSSI = 0x67  # Current RSSI value (read-only)
