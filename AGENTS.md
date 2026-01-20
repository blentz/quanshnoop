# Quanshnoop Project Context

## Overview

Quanshnoop is a Python application inspired by [QuanshengDock](https://github.com/nicsure/QuanshengDock). It provides a web-based graphical interface for operating a Quansheng UV-K5(99) handheld radio connected via USB programming cable.

## Hardware

- **Radio**: Quansheng UV-K5(99) with quansheng-dock-fw v0.32.21q firmware
- **Connection**: USB programming cable (CH340 chip) at `/dev/ttyUSB0`
- **Protocol**: Serial @ 38400 baud, 8N1
- **MCU**: DP32G030 (ARM Cortex-M0)

## Technology Stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.11+ |
| Package Manager | uv |
| Web Framework | Pyramid |
| Visualization | Bokeh |
| ORM | SQLAlchemy |
| Database | SQLite |
| Testing | pytest, pytest-cov |

## Minimum Viable Product (MVP)

1. **Graphical Spectrum Analyzer**
   - Real-time spectrum display using Bokeh
   - Configurable frequency range and step size
   - Signal strength visualization

2. **Frequency Scanning**
   - Scan user-defined frequency ranges
   - Detect active transmissions
   - Configurable squelch/threshold

3. **Activity Logging**
   - Save discovered activity to SQLite database
   - Record: datetime, frequency, signal strength, duration, other metadata
   - Query/browse historical activity

## Architecture

```
quanshnoop/
├── src/
│   └── quanshnoop/
│       ├── __init__.py
│       ├── radio/              # Serial communication with UV-K5
│       │   ├── __init__.py
│       │   ├── protocol.py     # Packet framing, XOR cipher, CRC
│       │   ├── commands.py     # Command definitions
│       │   └── connection.py   # Serial port management
│       ├── analyzer/           # Spectrum analyzer logic
│       │   ├── __init__.py
│       │   ├── scanner.py      # Frequency scanning
│       │   └── detector.py     # Signal detection
│       ├── models/             # SQLAlchemy models
│       │   ├── __init__.py
│       │   └── activity.py     # Activity log model
│       ├── views/              # Pyramid views
│       │   ├── __init__.py
│       │   ├── spectrum.py     # Spectrum analyzer view
│       │   └── history.py      # Activity history view
│       └── static/             # Static assets
├── tests/
│   ├── conftest.py
│   ├── test_protocol.py
│   ├── test_commands.py
│   ├── test_scanner.py
│   └── test_models.py
├── pyproject.toml
├── README.md
└── AGENTS.md
```

## Radio Protocol Reference

Based on reverse-engineering of QuanshengDock and quansheng-dock-fw:

### Packet Format (QuanshengDock)
```
AB CD <len_lo> <len_hi> <encrypted[cmd(2) + prmLen(2) + params]> <encrypted_crc(2)> DC BA
```

Where:
- `AB CD`: Start marker
- `len`: Little-endian length of encrypted payload (not including CRC)
- `cmd`: Command ID (2 bytes, little-endian)
- `prmLen`: Parameter length (2 bytes, little-endian)
- `params`: Command parameters
- `crc`: CRC-16 calculated on PLAINTEXT data, then XOR encrypted
- `DC BA`: End marker

### XOR Cipher Key (16 bytes)
```python
XOR_KEY = [0x16, 0x6c, 0x14, 0xe6, 0x2e, 0x91, 0x0d, 0x40,
           0x21, 0x35, 0xd5, 0x40, 0x13, 0x03, 0xe9, 0x80]
```

### CRC-16 XMODEM
Polynomial 0x1021, calculated on PLAINTEXT data (before encryption).
CRC bytes are then XOR encrypted at their respective offsets.

### Key Commands (QuanshengDock)
| Command | ID | Description |
|---------|------|-------------|
| CMD_HELLO | `0x0514` | Handshake/connection |
| CMD_KEY_PRESS | `0x0801` | Key press (uint16 payload) |
| CMD_SCAN | `0x0808` | Spectrum scan request |
| CMD_SCAN_REPLY | `0x0908` | Spectrum scan response |
| CMD_READ_EEPROM | `0x051B` | Read EEPROM |
| CMD_WRITE_EEPROM | `0x051D` | Write EEPROM |

### Spectrum Scan Payload Format
Request (CMD_SCAN):
- `mid` (uint32): Center frequency in 100Hz units
- `step` (uint32): Step size in 100Hz units
- `steps` (uint16): Number of frequency steps

Response (CMD_SCAN_REPLY):
**Note**: The payload returned by `parse_packet()` has cmd+prmLen already stripped.
- Byte 0: Length of RSSI data in this packet
- Byte 1: Sync counter (0 = start of new scan sweep)
- Bytes 2+: RSSI values (0-255)

**Important**: The radio firmware sends placeholder CRC values (0xffff) on outgoing packets.
Use `parse_packet(data, validate_crc=False)` when parsing radio responses.

### CRC Validation Note
QuanshengDock does NOT validate CRC on received packets. The radio firmware uses
0xffff as a placeholder CRC for performance reasons. When parsing radio responses,
skip CRC validation by passing `validate_crc=False` to `parse_packet()` or
`PacketParser(validate_crc=False)`.

## Architectural Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Real-time updates | Bokeh Server (WebSocket) | Low latency for spectrum display |
| Threading model | async/await | Modern, pyserial-asyncio for non-blocking I/O |
| MVP scope | Spectrum only | EEPROM access deferred to post-MVP |
| Development env | Containerized | Reproducible, USB passthrough via Podman |
| Hardware testing | Available | Radio connected during development |

## Development Guidelines

### Code Quality
- Type hints required on all public functions
- Docstrings required on all modules, classes, and public functions
- Black for formatting, ruff for linting
- 90%+ test coverage required
- **No placeholders. No fake data.** All displayed data must come from real radio hardware.

### Testing
- All tests must pass with 0 errors, 0 warnings, 0 skipped
- Use pytest fixtures for radio mocking
- Integration tests should be marked and skippable without hardware

### Git Workflow
- Conventional commits
- Feature branches
- PR required for main branch

## References

- [QuanshengDock](https://github.com/nicsure/QuanshengDock) - Windows control app (C#/WPF)
- [quansheng-dock-fw](https://github.com/nicsure/quansheng-dock-fw) - Required firmware
- [k5prog](https://github.com/sq5bpf/k5prog) - Flash programmer
- [uv-k5-firmware-custom](https://github.com/egzumer/uv-k5-firmware-custom) - Firmware base
