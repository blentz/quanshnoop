"""
Radio communication module for Quansheng UV-K5.

This module handles serial communication with the Quansheng UV-K5(99) radio
via USB programming cable. It implements the proprietary protocol including
packet framing, XOR encryption, and CRC-16 validation.

Protocol Overview:
    - Serial: 38400 baud, 8N1
    - Packet format: AB CD <len_lo> <len_hi> <encrypted_payload> DC BA
    - Encryption: XOR cipher with 16-byte repeating key
    - Checksum: CRC-16 XMODEM (polynomial 0x1021)

Key Commands:
    - 0x0527: Spectrum scan request
    - 0x051B: Read EEPROM
    - 0x051D: Write EEPROM
    - 0x0801: Key press simulation (including PTT)
"""

__all__ = ["protocol", "commands", "connection", "transmit", "presets", "constants"]
