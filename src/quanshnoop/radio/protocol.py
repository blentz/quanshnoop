"""
UV-K5 Radio Protocol Implementation.

This module implements the proprietary packet protocol for Quansheng UV-K5(99)
radio communication based on reverse engineering of QuanshengDock.

Packet Format:
    AB CD <len_lo> <len_hi> <encrypted_payload> <crc_lo> <crc_hi> DC BA

    Where:
        - AB CD: Start marker (2 bytes)
        - len_lo, len_hi: Little-endian uint16 length of encrypted payload
        - encrypted_payload: XOR-encrypted (command byte + data)
        - crc_lo, crc_hi: Little-endian CRC-16 XMODEM of encrypted payload
        - DC BA: End marker (2 bytes)

Encryption:
    Simple XOR cipher with 16-byte repeating key. Encryption and decryption
    are identical operations (XOR is symmetric).

CRC-16 XMODEM:
    Polynomial: 0x1021
    Initial value: 0x0000
    Final XOR: 0x0000
    Reflect input/output: False

Example:
    >>> # Build a packet with command 0x0527 and empty payload
    >>> packet = build_packet(0x0527, b'')
    >>> # Parse received packet
    >>> result = parse_packet(packet)
    >>> if result:
    ...     cmd, payload = result
    ...     print(f"Command: 0x{cmd:04x}, Payload: {payload.hex()}")
"""

import logging

logger = logging.getLogger(__name__)

# XOR encryption key (16 bytes) - from QuanshengDock reverse engineering
XOR_KEY = bytes(
    [
        0x16,
        0x6C,
        0x14,
        0xE6,
        0x2E,
        0x91,
        0x0D,
        0x40,
        0x21,
        0x35,
        0xD5,
        0x40,
        0x13,
        0x03,
        0xE9,
        0x80,
    ]
)

# Packet markers
PACKET_START = bytes([0xAB, 0xCD])
PACKET_END = bytes([0xDC, 0xBA])

# Packet structure constants
HEADER_SIZE = 4  # AB CD + len_lo + len_hi
FOOTER_SIZE = 4  # crc_lo + crc_hi + DC BA
OVERHEAD_SIZE = HEADER_SIZE + FOOTER_SIZE  # Total non-payload bytes
MIN_PACKET_SIZE = OVERHEAD_SIZE  # Smallest valid packet (empty payload)


def xor_encrypt(data: bytes) -> bytes:
    """
    Encrypt data using XOR cipher with 16-byte repeating key.

    The XOR operation is symmetric, so this function also serves as decryption.
    For empty input, returns empty output.

    Args:
        data: Raw bytes to encrypt

    Returns:
        Encrypted bytes (same length as input)

    Examples:
        >>> key_cycle = bytes([0x16, 0x6c, 0x14])
        >>> plaintext = b'ABC'
        >>> encrypted = xor_encrypt(plaintext)
        >>> # Encryption is reversible
        >>> decrypted = xor_encrypt(encrypted)
        >>> assert plaintext == decrypted
    """
    if not data:
        return b""

    result = bytearray(len(data))
    for i, byte in enumerate(data):
        result[i] = byte ^ XOR_KEY[i % len(XOR_KEY)]

    return bytes(result)


def xor_decrypt(data: bytes) -> bytes:
    """
    Decrypt data using XOR cipher with 16-byte repeating key.

    This is identical to xor_encrypt() since XOR is symmetric.
    Provided as a separate function for API clarity.

    Args:
        data: Encrypted bytes to decrypt

    Returns:
        Decrypted bytes (same length as input)

    Examples:
        >>> encrypted = bytes([0x57, 0x09, 0x57])  # Example encrypted data
        >>> decrypted = xor_decrypt(encrypted)
        >>> # Can encrypt again to get original
        >>> assert xor_encrypt(decrypted) == encrypted
    """
    return xor_encrypt(data)  # XOR is symmetric


def crc16_xmodem(data: bytes) -> int:
    """
    Calculate CRC-16 XMODEM checksum.

    This implementation uses the standard XMODEM/ZMODEM/ACORN polynomial 0x1021
    without reflection or final XOR.

    Polynomial: 0x1021 (x^16 + x^12 + x^5 + 1)
    Initial value: 0x0000
    Final XOR: 0x0000
    Reflect input: False
    Reflect output: False

    Args:
        data: Bytes to calculate CRC over

    Returns:
        16-bit CRC value (0x0000 - 0xFFFF)

    Examples:
        >>> # Known test vector: ASCII "123456789"
        >>> crc16_xmodem(b'123456789')
        12739
        >>> # Verify hex representation
        >>> hex(crc16_xmodem(b'123456789'))
        '0x31c3'
        >>> # Empty data has CRC of 0
        >>> crc16_xmodem(b'')
        0
    """
    crc = 0x0000
    polynomial = 0x1021

    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:  # noqa: SIM108 - if/else is clearer for bit operations
                crc = (crc << 1) ^ polynomial
            else:
                crc = crc << 1
            crc &= 0xFFFF  # Keep as 16-bit value

    return crc


def build_packet(command: int, payload: bytes) -> bytes:
    """
    Build a complete UV-K5 protocol packet (QuanshengDock format).

    Constructs a packet with the following structure:
        AB CD <len_lo> <len_hi> <encrypted[cmd(2) + prmLen(2) + params...]> <encrypted_crc> DC BA

    The packet format follows QuanshengDock:
    - Command ID (2 bytes, little-endian)
    - Parameter length (2 bytes, little-endian) - length of payload only
    - Payload bytes
    - CRC-16 calculated over unencrypted cmd+prmLen+payload, then XOR encrypted
    - All data from cmd onwards is XOR encrypted

    Args:
        command: 16-bit command code (e.g., 0x0808 for spectrum scan)
        payload: Raw payload bytes (will be encrypted)

    Returns:
        Complete packet ready for transmission

    Raises:
        ValueError: If command is not a valid 16-bit value (0x0000-0xFFFF)
        ValueError: If combined payload exceeds maximum size (65535 bytes)

    Examples:
        >>> # Build packet with command and empty payload
        >>> packet = build_packet(0x0808, b'')
        >>> packet[:2]  # Start marker
        b'\\xab\\xcd'
        >>> packet[-2:]  # End marker
        b'\\xdc\\xba'

        >>> # Build packet with data payload
        >>> packet = build_packet(0x051B, b'\\x00\\x00\\x00\\x10')
        >>> len(packet) >= 8  # At minimum: header + footer
        True
    """
    # Validate command
    if not 0 <= command <= 0xFFFF:
        raise ValueError(f"Command must be 16-bit value (0x0000-0xFFFF), got 0x{command:x}")

    # Validate payload length (must fit in uint16)
    if len(payload) > 0xFFFF:
        raise ValueError(f"Payload too large: {len(payload)} bytes (max 65535)")

    # Build plaintext: cmd(2) + prmLen(2) + payload
    # This matches QuanshengDock SendCommand2 format
    prm_len = len(payload)
    plaintext = bytearray()
    plaintext.extend(command.to_bytes(2, byteorder="little"))
    plaintext.extend(prm_len.to_bytes(2, byteorder="little"))
    plaintext.extend(payload)

    # Calculate CRC over unencrypted data (before XOR)
    crc = crc16_xmodem(bytes(plaintext))

    # Encrypt the plaintext
    encrypted = bytearray()
    for i, byte in enumerate(plaintext):
        encrypted.append(byte ^ XOR_KEY[i % len(XOR_KEY)])

    # Encrypt the CRC bytes too
    xor_offset = len(plaintext)
    crc_lo = (crc & 0xFF) ^ XOR_KEY[xor_offset % len(XOR_KEY)]
    crc_hi = ((crc >> 8) & 0xFF) ^ XOR_KEY[(xor_offset + 1) % len(XOR_KEY)]

    # Build packet structure
    # Length field = encrypted data length (cmd + prmLen + payload, not including CRC)
    packet = bytearray()
    packet.extend(PACKET_START)  # AB CD
    packet.extend(len(encrypted).to_bytes(2, byteorder="little"))  # len_lo, len_hi
    packet.extend(encrypted)  # encrypted payload
    packet.append(crc_lo)  # encrypted crc_lo
    packet.append(crc_hi)  # encrypted crc_hi
    packet.extend(PACKET_END)  # DC BA

    return bytes(packet)


def parse_packet(  # noqa: PLR0911 - early returns for validation are clearer
    data: bytes,
    validate_crc: bool = True,
) -> tuple[int, bytes] | None:
    """
    Parse a UV-K5 protocol packet from raw bytes (QuanshengDock format).

    Validates packet structure, optionally verifies CRC, decrypts payload,
    and extracts the command and data fields.

    Note: The QuanshengDock firmware may send packets with placeholder CRC
    values (e.g., 0xffff) for performance reasons on high-frequency spectrum
    data. Set validate_crc=False when parsing radio responses.

    Packet structure:
        AB CD <len_lo> <len_hi> <encrypted[cmd(2) + prmLen(2) + params]> <encrypted_crc> DC BA

    Args:
        data: Raw packet bytes to parse
        validate_crc: If True, verify CRC matches. If False, skip CRC check.
            Defaults to True for backward compatibility with tests.

    Returns:
        Tuple of (command: int, payload: bytes) if valid packet
        None if packet is invalid (bad markers, CRC mismatch, too short, etc.)

    Examples:
        >>> # Build and parse a packet (round-trip)
        >>> original_cmd = 0x0808
        >>> original_payload = b'\\x01\\x02\\x03'
        >>> packet = build_packet(original_cmd, original_payload)
        >>> result = parse_packet(packet)
        >>> result is not None
        True
        >>> cmd, payload = result
        >>> cmd == original_cmd
        True
        >>> payload == original_payload
        True

        >>> # Invalid packet returns None
        >>> parse_packet(b'garbage data')
        >>> # Truncated packet returns None
        >>> parse_packet(b'\\xab\\xcd\\x00')
    """
    # Check minimum packet size
    if len(data) < MIN_PACKET_SIZE:
        return None

    # Verify start marker
    if data[:2] != PACKET_START:
        return None

    # Verify end marker
    if data[-2:] != PACKET_END:
        return None

    # Extract length field (bytes 2-3, little-endian)
    payload_length = int.from_bytes(data[2:4], byteorder="little")

    # Verify packet size matches declared length
    expected_size = HEADER_SIZE + payload_length + FOOTER_SIZE
    if len(data) != expected_size:
        return None

    # Extract encrypted data (not including CRC)
    encrypted_end = HEADER_SIZE + payload_length
    encrypted_data = data[HEADER_SIZE:encrypted_end]

    # Extract encrypted CRC bytes
    encrypted_crc_lo = data[encrypted_end]
    encrypted_crc_hi = data[encrypted_end + 1]

    # Decrypt the data
    decrypted = bytearray()
    for i, byte in enumerate(encrypted_data):
        decrypted.append(byte ^ XOR_KEY[i % len(XOR_KEY)])

    # Decrypt the CRC
    xor_offset = len(encrypted_data)
    crc_lo = encrypted_crc_lo ^ XOR_KEY[xor_offset % len(XOR_KEY)]
    crc_hi = encrypted_crc_hi ^ XOR_KEY[(xor_offset + 1) % len(XOR_KEY)]
    received_crc = crc_lo | (crc_hi << 8)

    # Calculate expected CRC over decrypted data
    calculated_crc = crc16_xmodem(bytes(decrypted))

    if validate_crc and received_crc != calculated_crc:
        return None

    # Extract command and payload
    # Format: cmd(2) + prmLen(2) + params
    if len(decrypted) < 4:
        return None

    command = int.from_bytes(decrypted[:2], byteorder="little")
    prm_len = int.from_bytes(decrypted[2:4], byteorder="little")

    # Validate prmLen matches remaining data
    if len(decrypted) - 4 != prm_len:
        return None

    payload = bytes(decrypted[4:])

    return (command, payload)


class PacketParser:
    """
    Stateful packet parser for streaming data from serial port.

    This parser handles partial packets and maintains internal buffer state,
    making it suitable for parsing data as it arrives from a serial connection.

    The parser scans for start markers (AB CD), validates packet structure,
    and extracts complete packets from the stream. Garbage data before valid
    packets is discarded.

    Attributes:
        buffer: Internal buffer holding incomplete packet data

    Examples:
        >>> parser = PacketParser()
        >>> # Feed partial data
        >>> packets = parser.feed(b'\\xab\\xcd\\x02\\x00')
        >>> len(packets)
        0
        >>> # Feed rest of packet
        >>> packet_data = build_packet(0x0527, b'')
        >>> packets = parser.feed(packet_data)
        >>> len(packets)
        1
        >>> cmd, payload = packets[0]
        >>> hex(cmd)
        '0x527'

        >>> # Parser handles multiple packets in one feed
        >>> parser.reset()
        >>> p1 = build_packet(0x0001, b'A')
        >>> p2 = build_packet(0x0002, b'B')
        >>> packets = parser.feed(p1 + p2)
        >>> len(packets)
        2

        >>> # Parser discards garbage data
        >>> parser.reset()
        >>> garbage = b'\\xff\\xff\\xff\\xff'
        >>> valid = build_packet(0x0003, b'C')
        >>> packets = parser.feed(garbage + valid)
        >>> len(packets)
        1
    """

    def __init__(self, validate_crc: bool = True) -> None:
        """
        Initialize parser with empty buffer.

        Args:
            validate_crc: If True, verify CRC on parsed packets. If False,
                skip CRC validation (useful for radio responses which may
                use placeholder CRC values). Defaults to True.
        """
        self.buffer = bytearray()
        self.validate_crc = validate_crc

    def reset(self) -> None:
        """
        Clear the internal buffer.

        Useful when restarting communication or recovering from errors.
        """
        self.buffer.clear()

    def feed(self, data: bytes) -> list[tuple[int, bytes]]:
        """
        Feed new data to the parser and extract complete packets.

        Data is appended to the internal buffer, then the buffer is scanned
        for complete, valid packets. Each valid packet found is removed from
        the buffer and returned.

        Partial packets remain in the buffer for completion by subsequent
        feed() calls. Garbage data before valid packets is discarded.

        Args:
            data: New bytes received from serial port

        Returns:
            List of parsed packets as (command, payload) tuples.
            Empty list if no complete packets found.

        Examples:
            >>> parser = PacketParser()
            >>> packet = build_packet(0x0527, b'test')
            >>> # Feed complete packet
            >>> packets = parser.feed(packet)
            >>> len(packets)
            1

            >>> # Feed partial packet in chunks
            >>> parser.reset()
            >>> packets = parser.feed(packet[:5])
            >>> len(packets)
            0
            >>> packets = parser.feed(packet[5:])
            >>> len(packets)
            1
        """
        self.buffer.extend(data)
        packets: list[tuple[int, bytes]] = []

        logger.debug(
            "Parser feed: received %d bytes, buffer now %d bytes, first 40: %s",
            len(data),
            len(self.buffer),
            self.buffer[:40].hex() if self.buffer else "(empty)",
        )

        while True:
            # Look for start marker
            try:
                start_idx = self.buffer.index(PACKET_START[0])
            except ValueError:
                # No start marker found, can clear most of buffer
                # Keep last byte in case it's the first byte of a start marker
                if len(self.buffer) > 1:
                    logger.debug(
                        "No 0xAB marker found in %d bytes, discarding. First 20: %s",
                        len(self.buffer),
                        self.buffer[:20].hex(),
                    )
                    self.buffer = self.buffer[-1:]
                break

            # Discard garbage before start marker
            if start_idx > 0:
                logger.debug("Discarding %d bytes before 0xAB marker", start_idx)
                self.buffer = self.buffer[start_idx:]

            # Check if we have at least the header
            if len(self.buffer) < HEADER_SIZE:
                break

            # Verify start marker (might have false positive on single byte)
            if self.buffer[:2] != PACKET_START:
                # False alarm, skip this byte and continue
                logger.debug("False 0xAB (next byte is 0x%02X, not 0xCD)", self.buffer[1])
                self.buffer = self.buffer[1:]
                continue

            # Extract payload length
            payload_length = int.from_bytes(self.buffer[2:4], byteorder="little")

            # Calculate expected total packet size
            expected_size = HEADER_SIZE + payload_length + FOOTER_SIZE

            # Check if we have the complete packet
            if len(self.buffer) < expected_size:
                logger.debug(
                    "Incomplete packet: have %d bytes, need %d (payload_len=%d)",
                    len(self.buffer),
                    expected_size,
                    payload_length,
                )
                break

            # Extract potential packet
            packet_data = bytes(self.buffer[:expected_size])

            # Try to parse it (use instance's CRC validation setting)
            result = parse_packet(packet_data, validate_crc=self.validate_crc)

            if result is not None:
                # Valid packet found
                cmd, _ = result
                logger.debug("Valid packet: cmd=0x%04X, size=%d", cmd, expected_size)
                packets.append(result)
                self.buffer = self.buffer[expected_size:]
            else:
                # Invalid packet, skip start marker and continue scanning
                logger.debug(
                    "Invalid packet (CRC fail?), skipping marker. Header: %s",
                    packet_data[:8].hex(),
                )
                self.buffer = self.buffer[2:]

        return packets

    def __repr__(self) -> str:
        """Return string representation of parser state."""
        return f"PacketParser(buffer_size={len(self.buffer)})"
