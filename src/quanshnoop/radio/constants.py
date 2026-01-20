"""
Common constants for radio communication and signal processing.

This module centralizes magic numbers and conversion factors used throughout
the codebase to ensure consistency and maintainability.
"""

# =============================================================================
# RSSI / Signal Strength Constants
# =============================================================================

# RSSI to dBm conversion factors
# Formula: dBm = (RSSI / RSSI_SCALE_FACTOR) - RSSI_DBM_OFFSET
# This maps RSSI 0-255 to approximately -160 dBm to -32.5 dBm
RSSI_SCALE_FACTOR = 2.0
RSSI_DBM_OFFSET = 160.0

# RSSI value range
RSSI_MIN = 0
RSSI_MAX = 255


def rssi_to_dbm(rssi: int) -> float:
    """
    Convert RSSI value (0-255) to approximate dBm.

    This conversion is an approximation based on typical receiver
    characteristics. The actual conversion may vary by radio hardware
    and firmware version.

    Args:
        rssi: Raw RSSI value (0-255)

    Returns:
        Approximate signal strength in dBm

    Examples:
        >>> rssi_to_dbm(0)
        -160.0
        >>> rssi_to_dbm(255)
        -32.5
    """
    return (rssi / RSSI_SCALE_FACTOR) - RSSI_DBM_OFFSET


def dbm_to_rssi(dbm: float) -> int:
    """
    Convert dBm to RSSI value (0-255).

    Args:
        dbm: Signal strength in dBm

    Returns:
        RSSI value clamped to 0-255

    Examples:
        >>> dbm_to_rssi(-160.0)
        0
        >>> dbm_to_rssi(-32.5)
        255
    """
    rssi = int((dbm + RSSI_DBM_OFFSET) * RSSI_SCALE_FACTOR)
    return max(RSSI_MIN, min(RSSI_MAX, rssi))


# =============================================================================
# Frequency Unit Constants
# =============================================================================

# Protocol frequency unit (the radio protocol uses 10Hz units)
FREQ_UNIT_HZ = 10  # 1 protocol unit = 10 Hz

# Common frequency conversion helpers
HZ_PER_KHZ = 1_000
HZ_PER_MHZ = 1_000_000


def hz_to_protocol_units(freq_hz: int) -> int:
    """Convert Hz to protocol frequency units (10Hz)."""
    return freq_hz // FREQ_UNIT_HZ


def protocol_units_to_hz(units: int) -> int:
    """Convert protocol frequency units (10Hz) to Hz."""
    return units * FREQ_UNIT_HZ


def hz_to_mhz(freq_hz: int) -> float:
    """Convert Hz to MHz."""
    return freq_hz / HZ_PER_MHZ


def mhz_to_hz(freq_mhz: float) -> int:
    """Convert MHz to Hz."""
    return int(freq_mhz * HZ_PER_MHZ)


# =============================================================================
# Key Codes (consolidated from commands.py and channels.py)
# =============================================================================

# Numeric keys
KEY_0 = 0
KEY_1 = 1
KEY_2 = 2
KEY_3 = 3
KEY_4 = 4
KEY_5 = 5
KEY_6 = 6
KEY_7 = 7
KEY_8 = 8
KEY_9 = 9

# Function keys
KEY_STAR = 10  # *
KEY_HASH = 11  # #
KEY_F = 12  # F key
KEY_MENU = 13
KEY_UP = 14
KEY_DOWN = 15

# PTT keys
KEY_PTT_PRESS = 16
KEY_PTT_RELEASE = 19  # Same as EXIT

# Navigation
KEY_EXIT = 19


# =============================================================================
# Frequency Limits
# =============================================================================

FREQ_MIN_HZ = 18_000_000  # 18 MHz
FREQ_MAX_HZ = 1_300_000_000  # 1300 MHz
