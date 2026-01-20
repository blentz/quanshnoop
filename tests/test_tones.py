"""Tests for CTCSS/DCS tone control."""

import pytest

from quanshnoop.radio.tones import (
    CTCSS_TONES,
    DCS_CODES,
    ToneConfig,
    ToneType,
    ctcss_hz_to_index,
    ctcss_index_to_hz,
    dcs_code_to_index,
)


class TestCTCSSTones:
    """Test CTCSS_TONES constant."""

    def test_ctcss_tones_count(self) -> None:
        """Test that CTCSS_TONES has exactly 50 entries."""
        assert len(CTCSS_TONES) == 50

    def test_ctcss_tones_range(self) -> None:
        """Test that CTCSS tones are in expected frequency range."""
        # Standard CTCSS tones range from 67.0 Hz to 254.1 Hz
        assert CTCSS_TONES[0] == 670  # 67.0 Hz
        assert CTCSS_TONES[-1] == 2541  # 254.1 Hz

    def test_ctcss_tones_ascending(self) -> None:
        """Test that CTCSS tones are in ascending order."""
        for i in range(len(CTCSS_TONES) - 1):
            assert CTCSS_TONES[i] < CTCSS_TONES[i + 1]

    def test_ctcss_tones_specific_values(self) -> None:
        """Test some well-known CTCSS tone values."""
        # Common tones
        assert 670 in CTCSS_TONES  # 67.0 Hz
        assert 1000 in CTCSS_TONES  # 100.0 Hz
        assert 1318 in CTCSS_TONES  # 131.8 Hz
        assert 1567 in CTCSS_TONES  # 156.7 Hz


class TestDCSCodes:
    """Test DCS_CODES constant."""

    def test_dcs_codes_count(self) -> None:
        """Test that DCS_CODES has exactly 104 entries."""
        assert len(DCS_CODES) == 104

    def test_dcs_codes_range(self) -> None:
        """Test that DCS codes are in expected range."""
        assert DCS_CODES[0] == 23
        assert DCS_CODES[-1] == 754

    def test_dcs_codes_ascending(self) -> None:
        """Test that DCS codes are in ascending order."""
        for i in range(len(DCS_CODES) - 1):
            assert DCS_CODES[i] < DCS_CODES[i + 1]

    def test_dcs_codes_specific_values(self) -> None:
        """Test some well-known DCS code values."""
        # Common codes
        assert 23 in DCS_CODES
        assert 125 in DCS_CODES
        assert 243 in DCS_CODES
        assert 754 in DCS_CODES

    def test_dcs_codes_no_duplicates(self) -> None:
        """Test that DCS codes have no duplicates."""
        assert len(DCS_CODES) == len(set(DCS_CODES))


class TestToneType:
    """Test ToneType enum."""

    def test_tone_type_values(self) -> None:
        """Test that tone types have correct integer values."""
        assert int(ToneType.NONE) == 0
        assert int(ToneType.CTCSS) == 1
        assert int(ToneType.DCS_NORMAL) == 2
        assert int(ToneType.DCS_INVERTED) == 3

    def test_tone_type_all_members(self) -> None:
        """Test that all ToneType members are present."""
        members = list(ToneType)
        assert len(members) == 4
        assert ToneType.NONE in members
        assert ToneType.CTCSS in members
        assert ToneType.DCS_NORMAL in members
        assert ToneType.DCS_INVERTED in members


class TestCTCSSIndexToHz:
    """Test ctcss_index_to_hz function."""

    def test_first_tone(self) -> None:
        """Test conversion of first CTCSS tone."""
        assert ctcss_index_to_hz(0) == 67.0

    def test_last_tone(self) -> None:
        """Test conversion of last CTCSS tone."""
        assert ctcss_index_to_hz(49) == 254.1

    def test_middle_tone(self) -> None:
        """Test conversion of a middle CTCSS tone."""
        # Index 12 is 100.0 Hz
        assert ctcss_index_to_hz(12) == 100.0

    def test_specific_tones(self) -> None:
        """Test conversion of specific CTCSS tones."""
        assert ctcss_index_to_hz(0) == 67.0
        assert ctcss_index_to_hz(9) == 91.5
        assert ctcss_index_to_hz(10) == 94.8
        assert ctcss_index_to_hz(19) == 127.3

    def test_all_tones_valid(self) -> None:
        """Test that all indices convert to valid frequencies."""
        for i in range(50):
            freq = ctcss_index_to_hz(i)
            assert 67.0 <= freq <= 254.1
            assert freq == CTCSS_TONES[i] / 10.0

    def test_index_out_of_range_negative(self) -> None:
        """Test that negative index raises ValueError."""
        with pytest.raises(ValueError, match="CTCSS index must be 0-49"):
            ctcss_index_to_hz(-1)

    def test_index_out_of_range_too_high(self) -> None:
        """Test that index >= 50 raises ValueError."""
        with pytest.raises(ValueError, match="CTCSS index must be 0-49"):
            ctcss_index_to_hz(50)

        with pytest.raises(ValueError, match="CTCSS index must be 0-49"):
            ctcss_index_to_hz(100)


class TestCTCSSHzToIndex:
    """Test ctcss_hz_to_index function."""

    def test_exact_match_first(self) -> None:
        """Test finding index for exact match of first tone."""
        assert ctcss_hz_to_index(67.0) == 0

    def test_exact_match_last(self) -> None:
        """Test finding index for exact match of last tone."""
        assert ctcss_hz_to_index(254.1) == 49

    def test_exact_match_middle(self) -> None:
        """Test finding index for exact match of middle tone."""
        assert ctcss_hz_to_index(100.0) == 12

    def test_closest_match_below(self) -> None:
        """Test finding closest tone when frequency is slightly below."""
        # 67.1 Hz should map to 67.0 (index 0) as closest
        index = ctcss_hz_to_index(67.1)
        assert index in [0, 1]  # Could be 67.0 or 69.3 depending on distance

    def test_closest_match_above(self) -> None:
        """Test finding closest tone when frequency is slightly above."""
        # 66.9 Hz should map to 67.0 (index 0) as closest
        assert ctcss_hz_to_index(66.9) == 0

    def test_all_exact_matches(self) -> None:
        """Test that all standard tones map to correct indices."""
        for i in range(50):
            freq = CTCSS_TONES[i] / 10.0
            assert ctcss_hz_to_index(freq) == i

    def test_roundtrip_conversion(self) -> None:
        """Test that converting index->hz->index returns original index."""
        for i in range(50):
            freq = ctcss_index_to_hz(i)
            assert ctcss_hz_to_index(freq) == i


class TestDCSCodeToIndex:
    """Test dcs_code_to_index function."""

    def test_first_code(self) -> None:
        """Test finding index for first DCS code."""
        assert dcs_code_to_index(23) == 0

    def test_last_code(self) -> None:
        """Test finding index for last DCS code."""
        assert dcs_code_to_index(754) == 103

    def test_middle_code(self) -> None:
        """Test finding index for a middle DCS code."""
        assert dcs_code_to_index(125) == 20

    def test_specific_codes(self) -> None:
        """Test finding indices for specific DCS codes."""
        assert dcs_code_to_index(23) == 0
        assert dcs_code_to_index(243) == 38
        assert dcs_code_to_index(754) == 103

    def test_all_valid_codes(self) -> None:
        """Test that all DCS codes map to correct indices."""
        for i, code in enumerate(DCS_CODES):
            assert dcs_code_to_index(code) == i

    def test_invalid_code_raises(self) -> None:
        """Test that invalid DCS code raises ValueError."""
        with pytest.raises(ValueError, match="Invalid DCS code: 999"):
            dcs_code_to_index(999)

        with pytest.raises(ValueError, match="Invalid DCS code: 0"):
            dcs_code_to_index(0)

        with pytest.raises(ValueError, match="Invalid DCS code: 100"):
            dcs_code_to_index(100)


class TestToneConfig:
    """Test ToneConfig dataclass."""

    def test_default_construction(self) -> None:
        """Test creating ToneConfig with default values."""
        config = ToneConfig()
        assert config.rx_type == ToneType.NONE
        assert config.rx_code == 0
        assert config.tx_type == ToneType.NONE
        assert config.tx_code == 0

    def test_custom_construction(self) -> None:
        """Test creating ToneConfig with custom values."""
        config = ToneConfig(
            rx_type=ToneType.CTCSS,
            rx_code=12,
            tx_type=ToneType.DCS_NORMAL,
            tx_code=20,
        )
        assert config.rx_type == ToneType.CTCSS
        assert config.rx_code == 12
        assert config.tx_type == ToneType.DCS_NORMAL
        assert config.tx_code == 20

    def test_rx_ctcss_hz_none_type(self) -> None:
        """Test rx_ctcss_hz returns None when rx_type is not CTCSS."""
        config = ToneConfig(rx_type=ToneType.NONE, rx_code=0)
        assert config.rx_ctcss_hz is None

        config = ToneConfig(rx_type=ToneType.DCS_NORMAL, rx_code=0)
        assert config.rx_ctcss_hz is None

    def test_rx_ctcss_hz_valid(self) -> None:
        """Test rx_ctcss_hz returns correct frequency for CTCSS."""
        config = ToneConfig(rx_type=ToneType.CTCSS, rx_code=0)
        assert config.rx_ctcss_hz == 67.0

        config = ToneConfig(rx_type=ToneType.CTCSS, rx_code=12)
        assert config.rx_ctcss_hz == 100.0

    def test_rx_ctcss_hz_invalid_code(self) -> None:
        """Test rx_ctcss_hz returns None for out-of-range code."""
        config = ToneConfig(rx_type=ToneType.CTCSS, rx_code=100)
        assert config.rx_ctcss_hz is None

        config = ToneConfig(rx_type=ToneType.CTCSS, rx_code=-1)
        assert config.rx_ctcss_hz is None

    def test_tx_ctcss_hz_none_type(self) -> None:
        """Test tx_ctcss_hz returns None when tx_type is not CTCSS."""
        config = ToneConfig(tx_type=ToneType.NONE, tx_code=0)
        assert config.tx_ctcss_hz is None

        config = ToneConfig(tx_type=ToneType.DCS_INVERTED, tx_code=0)
        assert config.tx_ctcss_hz is None

    def test_tx_ctcss_hz_valid(self) -> None:
        """Test tx_ctcss_hz returns correct frequency for CTCSS."""
        config = ToneConfig(tx_type=ToneType.CTCSS, tx_code=0)
        assert config.tx_ctcss_hz == 67.0

        config = ToneConfig(tx_type=ToneType.CTCSS, tx_code=49)
        assert config.tx_ctcss_hz == 254.1

    def test_tx_ctcss_hz_invalid_code(self) -> None:
        """Test tx_ctcss_hz returns None for out-of-range code."""
        config = ToneConfig(tx_type=ToneType.CTCSS, tx_code=50)
        assert config.tx_ctcss_hz is None

    def test_independent_rx_tx(self) -> None:
        """Test that RX and TX settings are independent."""
        config = ToneConfig(
            rx_type=ToneType.CTCSS,
            rx_code=5,
            tx_type=ToneType.DCS_NORMAL,
            tx_code=10,
        )
        assert config.rx_ctcss_hz == CTCSS_TONES[5] / 10.0
        assert config.tx_ctcss_hz is None

    def test_both_ctcss(self) -> None:
        """Test configuration with both RX and TX as CTCSS."""
        config = ToneConfig(
            rx_type=ToneType.CTCSS,
            rx_code=12,
            tx_type=ToneType.CTCSS,
            tx_code=15,
        )
        assert config.rx_ctcss_hz == 100.0
        assert config.tx_ctcss_hz == CTCSS_TONES[15] / 10.0

    def test_dataclass_equality(self) -> None:
        """Test that ToneConfig supports equality comparison."""
        config1 = ToneConfig(
            rx_type=ToneType.CTCSS,
            rx_code=10,
            tx_type=ToneType.DCS_NORMAL,
            tx_code=5,
        )
        config2 = ToneConfig(
            rx_type=ToneType.CTCSS,
            rx_code=10,
            tx_type=ToneType.DCS_NORMAL,
            tx_code=5,
        )
        config3 = ToneConfig(
            rx_type=ToneType.CTCSS,
            rx_code=11,
            tx_type=ToneType.DCS_NORMAL,
            tx_code=5,
        )

        assert config1 == config2
        assert config1 != config3
