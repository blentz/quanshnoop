"""DTMF tone generation and detection for UV-K5 radio."""

from dataclasses import dataclass

# DTMF frequency table (Hz)
# Row frequencies (low group)
DTMF_ROW_FREQS = [697, 770, 852, 941]
# Column frequencies (high group)
DTMF_COL_FREQS = [1209, 1336, 1477, 1633]

# DTMF digit to row/column mapping
DTMF_DIGIT_MAP = {
    "1": (0, 0),
    "2": (0, 1),
    "3": (0, 2),
    "A": (0, 3),
    "4": (1, 0),
    "5": (1, 1),
    "6": (1, 2),
    "B": (1, 3),
    "7": (2, 0),
    "8": (2, 1),
    "9": (2, 2),
    "C": (2, 3),
    "*": (3, 0),
    "0": (3, 1),
    "#": (3, 2),
    "D": (3, 3),
}

# All valid DTMF digits
DTMF_DIGITS = "0123456789ABCD*#"


@dataclass
class DTMFTone:
    """A single DTMF tone."""

    digit: str
    low_freq_hz: int
    high_freq_hz: int

    @classmethod
    def from_digit(cls, digit: str) -> "DTMFTone":
        """Create DTMF tone from digit character."""
        digit = digit.upper()
        if digit not in DTMF_DIGIT_MAP:
            raise ValueError(f"Invalid DTMF digit: {digit}")

        row, col = DTMF_DIGIT_MAP[digit]
        return cls(
            digit=digit,
            low_freq_hz=DTMF_ROW_FREQS[row],
            high_freq_hz=DTMF_COL_FREQS[col],
        )

    @property
    def frequencies(self) -> tuple[int, int]:
        """Return (low_freq, high_freq) tuple."""
        return (self.low_freq_hz, self.high_freq_hz)


def digit_to_frequencies(digit: str) -> tuple[int, int]:
    """Get DTMF frequencies for a digit."""
    digit = digit.upper()
    if digit not in DTMF_DIGIT_MAP:
        raise ValueError(f"Invalid DTMF digit: {digit}")
    row, col = DTMF_DIGIT_MAP[digit]
    return (DTMF_ROW_FREQS[row], DTMF_COL_FREQS[col])


def is_valid_dtmf(digit: str) -> bool:
    """Check if character is a valid DTMF digit."""
    return digit.upper() in DTMF_DIGIT_MAP


def validate_dtmf_string(s: str) -> bool:
    """Check if string contains only valid DTMF digits."""
    return all(is_valid_dtmf(c) for c in s)


@dataclass
class DTMFSequence:
    """A sequence of DTMF tones."""

    digits: str
    tone_duration_ms: int = 100
    gap_duration_ms: int = 50

    def __post_init__(self) -> None:
        if not validate_dtmf_string(self.digits):
            raise ValueError(f"Invalid DTMF sequence: {self.digits}")
        self.digits = self.digits.upper()

    @property
    def total_duration_ms(self) -> int:
        """Calculate total sequence duration."""
        n = len(self.digits)
        if n == 0:
            return 0
        return n * self.tone_duration_ms + (n - 1) * self.gap_duration_ms

    def get_tones(self) -> list[DTMFTone]:
        """Get list of DTMFTone objects for sequence."""
        return [DTMFTone.from_digit(d) for d in self.digits]
