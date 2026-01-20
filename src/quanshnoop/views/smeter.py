"""S-Meter display component for Bokeh UI."""

from dataclasses import dataclass

# S-meter scale based on ITU convention
# S9 = -73 dBm (for HF), adjustments for VHF/UHF
S_METER_SCALE = {
    "S0": -127,
    "S1": -121,
    "S2": -115,
    "S3": -109,
    "S4": -103,
    "S5": -97,
    "S6": -91,
    "S7": -85,
    "S8": -79,
    "S9": -73,
    "S9+10": -63,
    "S9+20": -53,
    "S9+30": -43,
    "S9+40": -33,
    "S9+50": -23,
    "S9+60": -13,
}


def dbm_to_s_units(dbm: float) -> str:  # noqa: PLR0911, PLR0912
    """Convert dBm to S-meter reading."""
    if dbm <= -127:
        return "S0"
    if dbm <= -121:
        return "S1"
    if dbm <= -115:
        return "S2"
    if dbm <= -109:
        return "S3"
    if dbm <= -103:
        return "S4"
    if dbm <= -97:
        return "S5"
    if dbm <= -91:
        return "S6"
    if dbm <= -85:
        return "S7"
    if dbm <= -79:
        return "S8"
    if dbm <= -73:
        return "S9"
    if dbm <= -63:
        return "S9+10"
    if dbm <= -53:
        return "S9+20"
    if dbm <= -43:
        return "S9+30"
    if dbm <= -33:
        return "S9+40"
    if dbm <= -23:
        return "S9+50"
    return "S9+60"


def dbm_to_s_value(dbm: float) -> float:
    """Convert dBm to numeric S value (0-15, where 9 = S9)."""
    if dbm <= -127:
        return 0.0
    elif dbm >= -13:
        return 15.0
    elif dbm <= -73:
        # S0-S9 range: -127 to -73 dBm
        return (dbm + 127) / 6.0
    else:
        # S9+ range: -73 to -13 dBm
        return 9.0 + (dbm + 73) / 10.0


@dataclass
class SMeterState:
    """Current S-meter state."""

    dbm: float = -127.0
    s_reading: str = "S0"
    s_value: float = 0.0
    peak_dbm: float = -127.0
    peak_hold_ms: int = 1000

    def update(self, dbm: float) -> None:
        """Update meter with new dBm reading."""
        self.dbm = dbm
        self.s_reading = dbm_to_s_units(dbm)
        self.s_value = dbm_to_s_value(dbm)
        self.peak_dbm = max(self.peak_dbm, dbm)

    def reset_peak(self) -> None:
        """Reset peak hold value."""
        self.peak_dbm = self.dbm


def rssi_to_dbm(rssi: int) -> float:
    """Convert RSSI (0-255) to approximate dBm."""
    return (rssi / 2.0) - 160.0
