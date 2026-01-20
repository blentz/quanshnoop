"""Tests for DTMF tone generation and detection."""

import pytest

from quanshnoop.radio.dtmf import (
    DTMF_COL_FREQS,
    DTMF_DIGIT_MAP,
    DTMF_DIGITS,
    DTMF_ROW_FREQS,
    DTMFSequence,
    DTMFTone,
    digit_to_frequencies,
    is_valid_dtmf,
    validate_dtmf_string,
)


class TestDTMFConstants:
    """Test DTMF frequency constants."""

    def test_row_frequencies_count(self) -> None:
        """Test that there are 4 row frequencies."""
        assert len(DTMF_ROW_FREQS) == 4

    def test_row_frequencies_values(self) -> None:
        """Test that row frequencies have correct values."""
        assert DTMF_ROW_FREQS == [697, 770, 852, 941]

    def test_col_frequencies_count(self) -> None:
        """Test that there are 4 column frequencies."""
        assert len(DTMF_COL_FREQS) == 4

    def test_col_frequencies_values(self) -> None:
        """Test that column frequencies have correct values."""
        assert DTMF_COL_FREQS == [1209, 1336, 1477, 1633]

    def test_digit_map_count(self) -> None:
        """Test that digit map has 16 entries."""
        assert len(DTMF_DIGIT_MAP) == 16

    def test_digit_map_all_digits_present(self) -> None:
        """Test that all standard DTMF digits are in map."""
        expected_digits = set("0123456789ABCD*#")
        actual_digits = set(DTMF_DIGIT_MAP.keys())
        assert actual_digits == expected_digits

    def test_dtmf_digits_constant(self) -> None:
        """Test DTMF_DIGITS constant contains all valid digits."""
        assert DTMF_DIGITS == "0123456789ABCD*#"

    def test_digit_map_row_column_ranges(self) -> None:
        """Test that all row/column indices are in valid range."""
        for row, col in DTMF_DIGIT_MAP.values():
            assert 0 <= row < 4
            assert 0 <= col < 4


class TestDTMFTone:
    """Test DTMFTone dataclass."""

    def test_from_digit_number_1(self) -> None:
        """Test creating tone for digit '1'."""
        tone = DTMFTone.from_digit("1")
        assert tone.digit == "1"
        assert tone.low_freq_hz == 697
        assert tone.high_freq_hz == 1209

    def test_from_digit_number_0(self) -> None:
        """Test creating tone for digit '0'."""
        tone = DTMFTone.from_digit("0")
        assert tone.digit == "0"
        assert tone.low_freq_hz == 941
        assert tone.high_freq_hz == 1336

    def test_from_digit_star(self) -> None:
        """Test creating tone for '*' digit."""
        tone = DTMFTone.from_digit("*")
        assert tone.digit == "*"
        assert tone.low_freq_hz == 941
        assert tone.high_freq_hz == 1209

    def test_from_digit_hash(self) -> None:
        """Test creating tone for '#' digit."""
        tone = DTMFTone.from_digit("#")
        assert tone.digit == "#"
        assert tone.low_freq_hz == 941
        assert tone.high_freq_hz == 1477

    def test_from_digit_letter_a(self) -> None:
        """Test creating tone for letter 'A'."""
        tone = DTMFTone.from_digit("A")
        assert tone.digit == "A"
        assert tone.low_freq_hz == 697
        assert tone.high_freq_hz == 1633

    def test_from_digit_letter_d(self) -> None:
        """Test creating tone for letter 'D'."""
        tone = DTMFTone.from_digit("D")
        assert tone.digit == "D"
        assert tone.low_freq_hz == 941
        assert tone.high_freq_hz == 1633

    def test_from_digit_lowercase_converts_to_upper(self) -> None:
        """Test that lowercase letters are converted to uppercase."""
        tone = DTMFTone.from_digit("a")
        assert tone.digit == "A"
        assert tone.low_freq_hz == 697
        assert tone.high_freq_hz == 1633

    def test_from_digit_all_16_digits(self) -> None:
        """Test creating tones for all 16 DTMF digits."""
        for digit in DTMF_DIGITS:
            tone = DTMFTone.from_digit(digit)
            assert tone.digit == digit.upper()
            assert tone.low_freq_hz in DTMF_ROW_FREQS
            assert tone.high_freq_hz in DTMF_COL_FREQS

    def test_from_digit_invalid_raises(self) -> None:
        """Test that invalid digit raises ValueError."""
        with pytest.raises(ValueError, match="Invalid DTMF digit: X"):
            DTMFTone.from_digit("X")

    def test_from_digit_invalid_character_raises(self) -> None:
        """Test that invalid characters raise ValueError."""
        with pytest.raises(ValueError, match="Invalid DTMF digit"):
            DTMFTone.from_digit("E")

        with pytest.raises(ValueError, match="Invalid DTMF digit"):
            DTMFTone.from_digit("!")

    def test_frequencies_property(self) -> None:
        """Test frequencies property returns tuple."""
        tone = DTMFTone.from_digit("5")
        freqs = tone.frequencies
        assert isinstance(freqs, tuple)
        assert len(freqs) == 2
        assert freqs == (770, 1336)

    def test_frequencies_property_all_digits(self) -> None:
        """Test frequencies property for all digits."""
        for digit in DTMF_DIGITS:
            tone = DTMFTone.from_digit(digit)
            low, high = tone.frequencies
            assert low == tone.low_freq_hz
            assert high == tone.high_freq_hz

    def test_dataclass_equality(self) -> None:
        """Test that DTMFTone supports equality comparison."""
        tone1 = DTMFTone.from_digit("5")
        tone2 = DTMFTone.from_digit("5")
        tone3 = DTMFTone.from_digit("6")

        assert tone1 == tone2
        assert tone1 != tone3

    def test_known_frequencies_digit_1(self) -> None:
        """Test known frequency values for digit 1 (row 0, col 0)."""
        tone = DTMFTone.from_digit("1")
        assert tone.frequencies == (697, 1209)

    def test_known_frequencies_digit_9(self) -> None:
        """Test known frequency values for digit 9 (row 2, col 2)."""
        tone = DTMFTone.from_digit("9")
        assert tone.frequencies == (852, 1477)


class TestDigitToFrequencies:
    """Test digit_to_frequencies function."""

    def test_digit_to_frequencies_number_1(self) -> None:
        """Test frequency conversion for digit '1'."""
        assert digit_to_frequencies("1") == (697, 1209)

    def test_digit_to_frequencies_number_5(self) -> None:
        """Test frequency conversion for digit '5'."""
        assert digit_to_frequencies("5") == (770, 1336)

    def test_digit_to_frequencies_star(self) -> None:
        """Test frequency conversion for '*'."""
        assert digit_to_frequencies("*") == (941, 1209)

    def test_digit_to_frequencies_hash(self) -> None:
        """Test frequency conversion for '#'."""
        assert digit_to_frequencies("#") == (941, 1477)

    def test_digit_to_frequencies_letter_a(self) -> None:
        """Test frequency conversion for 'A'."""
        assert digit_to_frequencies("A") == (697, 1633)

    def test_digit_to_frequencies_lowercase(self) -> None:
        """Test that lowercase letters are handled."""
        assert digit_to_frequencies("b") == (770, 1633)

    def test_digit_to_frequencies_all_digits(self) -> None:
        """Test frequency conversion for all 16 DTMF digits."""
        for digit in DTMF_DIGITS:
            freqs = digit_to_frequencies(digit)
            assert isinstance(freqs, tuple)
            assert len(freqs) == 2
            assert freqs[0] in DTMF_ROW_FREQS
            assert freqs[1] in DTMF_COL_FREQS

    def test_digit_to_frequencies_invalid_raises(self) -> None:
        """Test that invalid digit raises ValueError."""
        with pytest.raises(ValueError, match="Invalid DTMF digit: X"):
            digit_to_frequencies("X")

    def test_digit_to_frequencies_matches_dtmftone(self) -> None:
        """Test that results match DTMFTone.from_digit."""
        for digit in DTMF_DIGITS:
            tone = DTMFTone.from_digit(digit)
            freqs = digit_to_frequencies(digit)
            assert freqs == tone.frequencies


class TestIsValidDTMF:
    """Test is_valid_dtmf function."""

    def test_is_valid_dtmf_numbers(self) -> None:
        """Test that numbers 0-9 are valid."""
        for digit in "0123456789":
            assert is_valid_dtmf(digit)

    def test_is_valid_dtmf_letters(self) -> None:
        """Test that letters A-D are valid."""
        for digit in "ABCD":
            assert is_valid_dtmf(digit)

    def test_is_valid_dtmf_special(self) -> None:
        """Test that * and # are valid."""
        assert is_valid_dtmf("*")
        assert is_valid_dtmf("#")

    def test_is_valid_dtmf_lowercase(self) -> None:
        """Test that lowercase letters are valid."""
        for digit in "abcd":
            assert is_valid_dtmf(digit)

    def test_is_valid_dtmf_invalid_letters(self) -> None:
        """Test that other letters are invalid."""
        for digit in "EFGHIJKLMNOPQRSTUVWXYZ":
            assert not is_valid_dtmf(digit)

    def test_is_valid_dtmf_invalid_special(self) -> None:
        """Test that other special characters are invalid."""
        for char in "!@$%^&()":
            assert not is_valid_dtmf(char)


class TestValidateDTMFString:
    """Test validate_dtmf_string function."""

    def test_validate_dtmf_string_empty(self) -> None:
        """Test that empty string is valid."""
        assert validate_dtmf_string("")

    def test_validate_dtmf_string_single_digit(self) -> None:
        """Test validation of single digit."""
        assert validate_dtmf_string("5")

    def test_validate_dtmf_string_numbers(self) -> None:
        """Test validation of number sequence."""
        assert validate_dtmf_string("1234567890")

    def test_validate_dtmf_string_with_letters(self) -> None:
        """Test validation of sequence with letters."""
        assert validate_dtmf_string("123ABCD")

    def test_validate_dtmf_string_with_special(self) -> None:
        """Test validation of sequence with special characters."""
        assert validate_dtmf_string("123*456#")

    def test_validate_dtmf_string_all_chars(self) -> None:
        """Test validation of all valid DTMF characters."""
        assert validate_dtmf_string("0123456789ABCD*#")

    def test_validate_dtmf_string_lowercase(self) -> None:
        """Test validation of lowercase letters."""
        assert validate_dtmf_string("123abcd")

    def test_validate_dtmf_string_invalid_letter(self) -> None:
        """Test that string with invalid letter is invalid."""
        assert not validate_dtmf_string("123E")

    def test_validate_dtmf_string_invalid_special(self) -> None:
        """Test that string with invalid special char is invalid."""
        assert not validate_dtmf_string("123!")

    def test_validate_dtmf_string_mixed_invalid(self) -> None:
        """Test that string with any invalid character is invalid."""
        assert not validate_dtmf_string("123X456")


class TestDTMFSequence:
    """Test DTMFSequence dataclass."""

    def test_default_construction(self) -> None:
        """Test creating DTMFSequence with default values."""
        seq = DTMFSequence(digits="123")
        assert seq.digits == "123"
        assert seq.tone_duration_ms == 100
        assert seq.gap_duration_ms == 50

    def test_custom_timing(self) -> None:
        """Test creating DTMFSequence with custom timing."""
        seq = DTMFSequence(digits="456", tone_duration_ms=200, gap_duration_ms=100)
        assert seq.digits == "456"
        assert seq.tone_duration_ms == 200
        assert seq.gap_duration_ms == 100

    def test_lowercase_converted_to_uppercase(self) -> None:
        """Test that lowercase letters are converted to uppercase."""
        seq = DTMFSequence(digits="abc")
        assert seq.digits == "ABC"

    def test_invalid_digit_raises(self) -> None:
        """Test that invalid digit raises ValueError."""
        with pytest.raises(ValueError, match="Invalid DTMF sequence: 123X"):
            DTMFSequence(digits="123X")

    def test_invalid_special_char_raises(self) -> None:
        """Test that invalid special character raises ValueError."""
        with pytest.raises(ValueError, match="Invalid DTMF sequence"):
            DTMFSequence(digits="123!")

    def test_total_duration_empty(self) -> None:
        """Test total duration for empty sequence."""
        seq = DTMFSequence(digits="")
        assert seq.total_duration_ms == 0

    def test_total_duration_single_digit(self) -> None:
        """Test total duration for single digit."""
        seq = DTMFSequence(digits="1")
        # 1 tone, 0 gaps
        assert seq.total_duration_ms == 100

    def test_total_duration_two_digits(self) -> None:
        """Test total duration for two digits."""
        seq = DTMFSequence(digits="12")
        # 2 tones + 1 gap = 2*100 + 1*50 = 250
        assert seq.total_duration_ms == 250

    def test_total_duration_three_digits(self) -> None:
        """Test total duration for three digits."""
        seq = DTMFSequence(digits="123")
        # 3 tones + 2 gaps = 3*100 + 2*50 = 400
        assert seq.total_duration_ms == 400

    def test_total_duration_custom_timing(self) -> None:
        """Test total duration with custom timing."""
        seq = DTMFSequence(digits="123", tone_duration_ms=200, gap_duration_ms=100)
        # 3 tones + 2 gaps = 3*200 + 2*100 = 800
        assert seq.total_duration_ms == 800

    def test_get_tones_empty(self) -> None:
        """Test get_tones for empty sequence."""
        seq = DTMFSequence(digits="")
        tones = seq.get_tones()
        assert tones == []

    def test_get_tones_single_digit(self) -> None:
        """Test get_tones for single digit."""
        seq = DTMFSequence(digits="5")
        tones = seq.get_tones()
        assert len(tones) == 1
        assert tones[0].digit == "5"
        assert tones[0].low_freq_hz == 770
        assert tones[0].high_freq_hz == 1336

    def test_get_tones_multiple_digits(self) -> None:
        """Test get_tones for multiple digits."""
        seq = DTMFSequence(digits="123")
        tones = seq.get_tones()
        assert len(tones) == 3
        assert tones[0].digit == "1"
        assert tones[1].digit == "2"
        assert tones[2].digit == "3"

    def test_get_tones_all_types(self) -> None:
        """Test get_tones for sequence with all types of digits."""
        seq = DTMFSequence(digits="1A*")
        tones = seq.get_tones()
        assert len(tones) == 3
        assert tones[0].digit == "1"
        assert tones[1].digit == "A"
        assert tones[2].digit == "*"

    def test_get_tones_returns_correct_frequencies(self) -> None:
        """Test that get_tones returns correct frequencies."""
        seq = DTMFSequence(digits="159")
        tones = seq.get_tones()

        # Digit 1: row 0, col 0
        assert tones[0].frequencies == (697, 1209)
        # Digit 5: row 1, col 1
        assert tones[1].frequencies == (770, 1336)
        # Digit 9: row 2, col 2
        assert tones[2].frequencies == (852, 1477)

    def test_dataclass_equality(self) -> None:
        """Test that DTMFSequence supports equality comparison."""
        seq1 = DTMFSequence(digits="123")
        seq2 = DTMFSequence(digits="123")
        seq3 = DTMFSequence(digits="456")

        assert seq1 == seq2
        assert seq1 != seq3

    def test_complex_sequence(self) -> None:
        """Test complex DTMF sequence with all character types."""
        seq = DTMFSequence(digits="911*123#")
        assert seq.digits == "911*123#"
        assert len(seq.get_tones()) == 8
        # 8 tones + 7 gaps = 8*100 + 7*50 = 1150
        assert seq.total_duration_ms == 1150
