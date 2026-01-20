"""Tests for BK4819 frequency control functions.

This test module validates the frequency conversion, band selection, and register
calculation functions used for direct BK4819 frequency control.
"""

import pytest

from quanshnoop.radio.frequency import (
    FREQ_MAX_HZ,
    FREQ_MIN_HZ,
    Band,
    FrequencySettings,
    calculate_frequency_settings,
    freq_to_band,
    freq_to_register_value,
    register_value_to_freq,
)


class TestFreqToRegisterValue:
    """Tests for frequency to register value conversion."""

    def test_conversion_formula(self):
        """Test the basic conversion formula: freq_word = (freq_hz * 8) / 10."""
        # 100 MHz should convert to 80,000,000
        assert freq_to_register_value(100_000_000) == 80_000_000

        # 146.52 MHz (2m calling frequency)
        assert freq_to_register_value(146_520_000) == 117_216_000

        # 1 GHz
        assert freq_to_register_value(1_000_000_000) == 800_000_000

    def test_known_frequencies(self):
        """Test conversion of well-known radio frequencies."""
        # 2-meter amateur band calling frequency (146.52 MHz)
        freq_word = freq_to_register_value(146_520_000)
        assert freq_word == 117_216_000
        assert freq_word == 0x6FC9300

        # 70-cm amateur band calling frequency (446.0 MHz)
        freq_word = freq_to_register_value(446_000_000)
        assert freq_word == 356_800_000
        assert freq_word == 0x15445600

        # FM broadcast band (100 MHz)
        freq_word = freq_to_register_value(100_000_000)
        assert freq_word == 80_000_000
        assert freq_word == 0x4C4B400

    def test_minimum_frequency(self):
        """Test conversion at minimum supported frequency (18 MHz)."""
        freq_word = freq_to_register_value(FREQ_MIN_HZ)
        assert freq_word == 14_400_000

    def test_maximum_frequency(self):
        """Test conversion at maximum supported frequency (1300 MHz)."""
        freq_word = freq_to_register_value(FREQ_MAX_HZ)
        assert freq_word == 1_040_000_000

    def test_frequency_step_precision(self):
        """Test that 1.25 Hz steps are correctly calculated."""
        # The formula should give us 1.25 Hz frequency steps
        # Large frequency differences should be preserved proportionally
        freq_diff = 100_000_000  # 100 MHz difference
        freq_large1 = 100_000_000
        freq_large2 = 200_000_000

        word_large1 = freq_to_register_value(freq_large1)
        word_large2 = freq_to_register_value(freq_large2)

        # Difference should be proportional according to formula
        assert word_large2 - word_large1 == freq_diff * 8 // 10


class TestRegisterValueToFreq:
    """Tests for register value to frequency conversion."""

    def test_inverse_conversion(self):
        """Test that register_value_to_freq is the inverse of freq_to_register_value."""
        test_frequencies = [
            18_000_000,  # Minimum
            100_000_000,  # FM broadcast
            146_520_000,  # 2m calling
            446_000_000,  # 70cm calling
            1_000_000_000,  # 1 GHz
            1_300_000_000,  # Maximum
        ]

        for freq in test_frequencies:
            freq_word = freq_to_register_value(freq)
            freq_back = register_value_to_freq(freq_word)
            assert freq_back == freq, f"Round-trip failed for {freq} Hz"

    def test_known_register_values(self):
        """Test conversion of known register values back to frequencies."""
        # 146.52 MHz word
        assert register_value_to_freq(117_216_000) == 146_520_000

        # 100 MHz word
        assert register_value_to_freq(80_000_000) == 100_000_000

        # 446 MHz word
        assert register_value_to_freq(356_800_000) == 446_000_000


class TestFreqToBand:
    """Tests for frequency to band conversion."""

    def test_band_50mhz(self):
        """Test frequencies in the 18-108 MHz band."""
        # Lower boundary
        assert freq_to_band(18_000_000) == Band.BAND_50MHZ

        # Middle of band
        assert freq_to_band(50_000_000) == Band.BAND_50MHZ
        assert freq_to_band(100_000_000) == Band.BAND_50MHZ  # FM broadcast

        # Upper boundary (exclusive)
        assert freq_to_band(107_999_999) == Band.BAND_50MHZ

    def test_band_108mhz(self):
        """Test frequencies in the 108-137 MHz band (aircraft)."""
        # Lower boundary
        assert freq_to_band(108_000_000) == Band.BAND_108MHZ

        # Middle of band
        assert freq_to_band(120_000_000) == Band.BAND_108MHZ

        # Upper boundary (exclusive)
        assert freq_to_band(136_999_999) == Band.BAND_108MHZ

    def test_band_137mhz(self):
        """Test frequencies in the 137-174 MHz band (VHF high, 2m ham)."""
        # Lower boundary
        assert freq_to_band(137_000_000) == Band.BAND_137MHZ

        # 2-meter amateur band
        assert freq_to_band(144_000_000) == Band.BAND_137MHZ
        assert freq_to_band(146_520_000) == Band.BAND_137MHZ  # Calling freq
        assert freq_to_band(148_000_000) == Band.BAND_137MHZ

        # Upper boundary (exclusive)
        assert freq_to_band(173_999_999) == Band.BAND_137MHZ

    def test_band_174mhz(self):
        """Test frequencies in the 174-350 MHz band."""
        # Lower boundary
        assert freq_to_band(174_000_000) == Band.BAND_174MHZ

        # Middle of band
        assert freq_to_band(200_000_000) == Band.BAND_174MHZ
        assert freq_to_band(300_000_000) == Band.BAND_174MHZ

        # Upper boundary (exclusive)
        assert freq_to_band(349_999_999) == Band.BAND_174MHZ

    def test_band_350mhz(self):
        """Test frequencies in the 350-400 MHz band."""
        # Lower boundary
        assert freq_to_band(350_000_000) == Band.BAND_350MHZ

        # Middle of band
        assert freq_to_band(375_000_000) == Band.BAND_350MHZ

        # Upper boundary (exclusive)
        assert freq_to_band(399_999_999) == Band.BAND_350MHZ

    def test_band_400mhz(self):
        """Test frequencies in the 400-470 MHz band (UHF, 70cm ham)."""
        # Lower boundary
        assert freq_to_band(400_000_000) == Band.BAND_400MHZ

        # 70-cm amateur band
        assert freq_to_band(430_000_000) == Band.BAND_400MHZ
        assert freq_to_band(446_000_000) == Band.BAND_400MHZ  # Calling freq
        assert freq_to_band(450_000_000) == Band.BAND_400MHZ

        # Upper boundary (exclusive)
        assert freq_to_band(469_999_999) == Band.BAND_400MHZ

    def test_band_470mhz(self):
        """Test frequencies in the 470-1300 MHz band (UHF high)."""
        # Lower boundary
        assert freq_to_band(470_000_000) == Band.BAND_470MHZ

        # Middle of band
        assert freq_to_band(500_000_000) == Band.BAND_470MHZ
        assert freq_to_band(800_000_000) == Band.BAND_470MHZ
        assert freq_to_band(1_000_000_000) == Band.BAND_470MHZ

        # Upper boundary (inclusive)
        assert freq_to_band(1_300_000_000) == Band.BAND_470MHZ

    def test_out_of_range_frequencies(self):
        """Test that out-of-range frequencies raise ValueError."""
        # Below minimum
        with pytest.raises(ValueError, match="Frequency must be"):
            freq_to_band(17_999_999)

        with pytest.raises(ValueError, match="Frequency must be"):
            freq_to_band(10_000_000)

        # Above maximum
        with pytest.raises(ValueError, match="Frequency must be"):
            freq_to_band(1_300_000_001)

        with pytest.raises(ValueError, match="Frequency must be"):
            freq_to_band(2_000_000_000)

    def test_band_boundaries_exact(self):
        """Test exact band boundary transitions."""
        # Transition from BAND_50MHZ to BAND_108MHZ at 108 MHz
        assert freq_to_band(107_999_999) == Band.BAND_50MHZ
        assert freq_to_band(108_000_000) == Band.BAND_108MHZ

        # Transition from BAND_108MHZ to BAND_137MHZ at 137 MHz
        assert freq_to_band(136_999_999) == Band.BAND_108MHZ
        assert freq_to_band(137_000_000) == Band.BAND_137MHZ

        # Transition from BAND_137MHZ to BAND_174MHZ at 174 MHz
        assert freq_to_band(173_999_999) == Band.BAND_137MHZ
        assert freq_to_band(174_000_000) == Band.BAND_174MHZ


class TestCalculateFrequencySettings:
    """Tests for complete frequency settings calculation."""

    def test_basic_calculation(self):
        """Test basic frequency settings calculation."""
        settings = calculate_frequency_settings(146_520_000)

        assert settings.freq_hz == 146_520_000
        assert settings.band == Band.BAND_137MHZ

        # Frequency word should be 117,216,000 (0x06FC9300)
        assert settings.freq_word == 117_216_000
        assert settings.freq_low == 0x9300
        assert settings.freq_high == 0x06FC

    def test_register_split(self):
        """Test that 32-bit frequency word is correctly split into 16-bit registers."""
        # Test with 100 MHz (freq_word = 80,000,000 = 0x04C4B400)
        settings = calculate_frequency_settings(100_000_000)

        assert settings.freq_low == 0xB400  # Low 16 bits
        assert settings.freq_high == 0x04C4  # High 16 bits

        # Reconstruct and verify
        reconstructed = (settings.freq_high << 16) | settings.freq_low
        assert reconstructed == 80_000_000
        assert reconstructed == settings.freq_word

    def test_known_frequencies(self):
        """Test calculation for well-known frequencies."""
        # 2-meter calling frequency
        settings = calculate_frequency_settings(146_520_000)
        assert settings.freq_hz == 146_520_000
        assert settings.band == Band.BAND_137MHZ
        assert settings.freq_word == 117_216_000

        # 70-cm calling frequency
        settings = calculate_frequency_settings(446_000_000)
        assert settings.freq_hz == 446_000_000
        assert settings.band == Band.BAND_400MHZ
        assert settings.freq_word == 356_800_000

        # FM broadcast
        settings = calculate_frequency_settings(100_000_000)
        assert settings.freq_hz == 100_000_000
        assert settings.band == Band.BAND_50MHZ
        assert settings.freq_word == 80_000_000

    def test_minimum_frequency(self):
        """Test calculation at minimum supported frequency."""
        settings = calculate_frequency_settings(FREQ_MIN_HZ)
        assert settings.freq_hz == FREQ_MIN_HZ
        assert settings.band == Band.BAND_50MHZ

    def test_maximum_frequency(self):
        """Test calculation at maximum supported frequency."""
        settings = calculate_frequency_settings(FREQ_MAX_HZ)
        assert settings.freq_hz == FREQ_MAX_HZ
        assert settings.band == Band.BAND_470MHZ

    def test_out_of_range_frequencies(self):
        """Test that out-of-range frequencies raise ValueError."""
        # Below minimum
        with pytest.raises(ValueError, match="Frequency must be"):
            calculate_frequency_settings(17_999_999)

        # Above maximum
        with pytest.raises(ValueError, match="Frequency must be"):
            calculate_frequency_settings(1_300_000_001)

        # Way out of range
        with pytest.raises(ValueError, match="Frequency must be"):
            calculate_frequency_settings(10_000_000)

        with pytest.raises(ValueError, match="Frequency must be"):
            calculate_frequency_settings(5_000_000_000)

    def test_all_bands_covered(self):
        """Test that all bands are correctly assigned for representative frequencies."""
        test_cases = [
            (50_000_000, Band.BAND_50MHZ),
            (120_000_000, Band.BAND_108MHZ),
            (146_520_000, Band.BAND_137MHZ),
            (200_000_000, Band.BAND_174MHZ),
            (375_000_000, Band.BAND_350MHZ),
            (446_000_000, Band.BAND_400MHZ),
            (800_000_000, Band.BAND_470MHZ),
        ]

        for freq, expected_band in test_cases:
            settings = calculate_frequency_settings(freq)
            assert settings.band == expected_band, (
                f"Frequency {freq} Hz should be in {expected_band}"
            )


class TestFrequencySettings:
    """Tests for the FrequencySettings dataclass."""

    def test_freq_word_property(self):
        """Test that freq_word property correctly reconstructs 32-bit value."""
        settings = FrequencySettings(
            freq_hz=146_520_000,
            freq_low=0x9300,
            freq_high=0x06FC,
            band=Band.BAND_137MHZ,
        )

        assert settings.freq_word == 0x06FC9300
        assert settings.freq_word == 117_216_000

    def test_manual_construction(self):
        """Test manual construction of FrequencySettings."""
        settings = FrequencySettings(
            freq_hz=100_000_000,
            freq_low=0xB400,
            freq_high=0x04C4,
            band=Band.BAND_50MHZ,
        )

        assert settings.freq_hz == 100_000_000
        assert settings.freq_low == 0xB400
        assert settings.freq_high == 0x04C4
        assert settings.band == Band.BAND_50MHZ
        assert settings.freq_word == 80_000_000


class TestBandEnum:
    """Tests for the Band enum."""

    def test_band_values(self):
        """Test that Band enum has expected values."""
        assert Band.BAND_50MHZ == 0x01
        assert Band.BAND_108MHZ == 0x02
        assert Band.BAND_137MHZ == 0x03
        assert Band.BAND_174MHZ == 0x04
        assert Band.BAND_350MHZ == 0x05
        assert Band.BAND_400MHZ == 0x06
        assert Band.BAND_470MHZ == 0x07

    def test_band_uniqueness(self):
        """Test that all Band enum values are unique."""
        values = [band.value for band in Band]
        assert len(values) == len(set(values)), "Band values must be unique"

    def test_band_ordering(self):
        """Test that Band values are in ascending order."""
        bands = list(Band)
        for i in range(len(bands) - 1):
            assert bands[i].value < bands[i + 1].value, "Band values should be ordered"


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""

    def test_zero_frequency(self):
        """Test that zero frequency is rejected."""
        with pytest.raises(ValueError, match="Frequency must be"):
            freq_to_band(0)

        with pytest.raises(ValueError, match="Frequency must be"):
            calculate_frequency_settings(0)

    def test_negative_frequency(self):
        """Test that negative frequency is rejected."""
        with pytest.raises(ValueError, match="Frequency must be"):
            freq_to_band(-100_000_000)

        with pytest.raises(ValueError, match="Frequency must be"):
            calculate_frequency_settings(-100_000_000)

    def test_register_value_overflow(self):
        """Test handling of very large register values."""
        # Maximum 32-bit value
        max_reg_value = 0xFFFFFFFF
        freq = register_value_to_freq(max_reg_value)

        # Should convert without error
        assert isinstance(freq, int)
        assert freq > 0

    def test_round_trip_precision(self):
        """Test that round-trip conversions preserve frequency."""
        test_frequencies = [
            FREQ_MIN_HZ,
            100_000_000,
            146_520_000,
            200_000_000,
            446_000_000,
            800_000_000,
            1_000_000_000,
            FREQ_MAX_HZ,
        ]

        for original_freq in test_frequencies:
            settings = calculate_frequency_settings(original_freq)
            reconstructed_freq = register_value_to_freq(settings.freq_word)
            assert reconstructed_freq == original_freq, f"Round-trip failed for {original_freq} Hz"


class TestIntegration:
    """Integration tests combining multiple functions."""

    def test_complete_workflow(self):
        """Test complete workflow from frequency to registers and back."""
        # Start with a frequency
        original_freq = 146_520_000

        # Calculate settings
        settings = calculate_frequency_settings(original_freq)

        # Verify all components
        assert settings.freq_hz == original_freq
        assert settings.band == Band.BAND_137MHZ

        # Verify we can reconstruct frequency from register values
        reconstructed_word = (settings.freq_high << 16) | settings.freq_low
        reconstructed_freq = register_value_to_freq(reconstructed_word)
        assert reconstructed_freq == original_freq

    def test_multiple_frequencies_same_band(self):
        """Test that different frequencies in same band get same band value."""
        # Multiple frequencies in 2m band (137-174 MHz)
        freq1 = 144_000_000  # 2m band start
        freq2 = 146_520_000  # 2m calling
        freq3 = 148_000_000  # 2m band end

        settings1 = calculate_frequency_settings(freq1)
        settings2 = calculate_frequency_settings(freq2)
        settings3 = calculate_frequency_settings(freq3)

        # All should be in same band
        assert settings1.band == Band.BAND_137MHZ
        assert settings2.band == Band.BAND_137MHZ
        assert settings3.band == Band.BAND_137MHZ

        # But have different register values
        assert settings1.freq_word != settings2.freq_word
        assert settings2.freq_word != settings3.freq_word
