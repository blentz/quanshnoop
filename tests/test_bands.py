"""Tests for radio band detection utilities."""

import pytest

from quanshnoop.radio.bands import (
    BANDS,
    DEFAULT_SPAN_HZ,
    BandDefinition,
    detect_band,
    get_scan_range,
    get_span_for_frequency,
)


class TestBandDefinition:
    """Tests for BandDefinition dataclass."""

    def test_contains_inside_band(self):
        """Test that contains() returns True for frequency inside band."""
        band = BandDefinition("Test Band", 100_000_000, 200_000_000, 1_000_000)
        assert band.contains(150_000_000) is True
        assert band.contains(100_000_000) is True  # Start boundary (inclusive)

    def test_contains_outside_band(self):
        """Test that contains() returns False for frequency outside band."""
        band = BandDefinition("Test Band", 100_000_000, 200_000_000, 1_000_000)
        assert band.contains(99_999_999) is False  # Below start
        assert band.contains(200_000_000) is False  # At end boundary (exclusive)
        assert band.contains(200_000_001) is False  # Above end

    def test_center_hz_property(self):
        """Test that center_hz property returns correct center frequency."""
        band = BandDefinition("Test Band", 100_000_000, 200_000_000, 1_000_000)
        assert band.center_hz == 150_000_000

    def test_center_hz_property_odd_range(self):
        """Test center_hz with odd range (integer division)."""
        band = BandDefinition("Test Band", 100_000_000, 200_000_001, 1_000_000)
        assert band.center_hz == 150_000_000  # Integer division

    def test_immutable(self):
        """Test that BandDefinition is immutable (frozen)."""
        band = BandDefinition("Test Band", 100_000_000, 200_000_000, 1_000_000)
        with pytest.raises((AttributeError, TypeError)):  # FrozenInstanceError
            band.name = "Modified"  # type: ignore


class TestDetectBand:
    """Tests for detect_band() function."""

    def test_detect_vhf_low(self):
        """Test detection of VHF Low band."""
        band = detect_band(50_000_000)  # 50 MHz
        assert band is not None
        assert band.name == "VHF Low"
        assert band.start_hz == 30_000_000
        assert band.end_hz == 88_000_000

    def test_detect_fm_broadcast(self):
        """Test detection of FM Broadcast band."""
        band = detect_band(100_000_000)  # 100 MHz
        assert band is not None
        assert band.name == "FM Broadcast"
        assert band.start_hz == 88_000_000
        assert band.end_hz == 108_000_000

    def test_detect_airband(self):
        """Test detection of Airband."""
        band = detect_band(120_000_000)  # 120 MHz
        assert band is not None
        assert band.name == "Airband"
        assert band.start_hz == 108_000_000
        assert band.end_hz == 137_000_000

    def test_detect_vhf_high(self):
        """Test detection of VHF High band."""
        band = detect_band(150_000_000)  # 150 MHz
        assert band is not None
        assert band.name == "VHF High"
        assert band.start_hz == 137_000_000
        assert band.end_hz == 174_000_000

    def test_detect_uhf(self):
        """Test detection of UHF band."""
        band = detect_band(450_000_000)  # 450 MHz
        assert band is not None
        assert band.name == "UHF"
        assert band.start_hz == 400_000_000
        assert band.end_hz == 520_000_000

    def test_detect_band_returns_none_for_unknown_frequency(self):
        """Test that detect_band returns None for frequency outside all bands."""
        # Test frequency in gap between VHF High and UHF
        band = detect_band(300_000_000)  # 300 MHz
        assert band is None

    def test_detect_band_returns_none_below_all_bands(self):
        """Test that detect_band returns None for frequency below all bands."""
        band = detect_band(10_000_000)  # 10 MHz
        assert band is None

    def test_detect_band_returns_none_above_all_bands(self):
        """Test that detect_band returns None for frequency above all bands."""
        band = detect_band(1_000_000_000)  # 1000 MHz
        assert band is None

    def test_detect_band_at_start_boundary(self):
        """Test band detection at exact start boundary (inclusive)."""
        band = detect_band(88_000_000)  # Exact start of FM Broadcast
        assert band is not None
        assert band.name == "FM Broadcast"

    def test_detect_band_at_end_boundary(self):
        """Test band detection at exact end boundary (exclusive)."""
        # 88 MHz is the end of VHF Low (exclusive) and start of FM Broadcast
        band = detect_band(88_000_000)
        assert band is not None
        assert band.name == "FM Broadcast"  # Should be FM, not VHF Low


class TestGetSpanForFrequency:
    """Tests for get_span_for_frequency() function."""

    def test_vhf_low_span(self):
        """Test span for VHF Low band (±1 MHz = 2 MHz total)."""
        span = get_span_for_frequency(50_000_000)
        assert span == 2_000_000

    def test_fm_broadcast_span(self):
        """Test span for FM Broadcast band (±2 MHz = 4 MHz total)."""
        span = get_span_for_frequency(100_000_000)
        assert span == 4_000_000

    def test_airband_span(self):
        """Test span for Airband (±1 MHz = 2 MHz total)."""
        span = get_span_for_frequency(120_000_000)
        assert span == 2_000_000

    def test_vhf_high_span(self):
        """Test span for VHF High band (±500 kHz = 1 MHz total)."""
        span = get_span_for_frequency(150_000_000)
        assert span == 1_000_000

    def test_uhf_span(self):
        """Test span for UHF band (±500 kHz = 1 MHz total)."""
        span = get_span_for_frequency(450_000_000)
        assert span == 1_000_000

    def test_default_span_for_unknown_band(self):
        """Test that default span is returned for unknown band."""
        span = get_span_for_frequency(300_000_000)  # Gap between bands
        assert span == DEFAULT_SPAN_HZ
        assert span == 1_000_000


class TestGetScanRange:
    """Tests for get_scan_range() function."""

    def test_scan_range_vhf_low(self):
        """Test scan range for VHF Low band."""
        start, end = get_scan_range(50_000_000)
        # ±1 MHz from 50 MHz
        assert start == 49_000_000
        assert end == 51_000_000

    def test_scan_range_fm_broadcast(self):
        """Test scan range for FM Broadcast band."""
        start, end = get_scan_range(100_000_000)
        # ±2 MHz from 100 MHz
        assert start == 98_000_000
        assert end == 102_000_000

    def test_scan_range_airband(self):
        """Test scan range for Airband."""
        start, end = get_scan_range(120_000_000)
        # ±1 MHz from 120 MHz
        assert start == 119_000_000
        assert end == 121_000_000

    def test_scan_range_vhf_high(self):
        """Test scan range for VHF High band."""
        start, end = get_scan_range(150_000_000)
        # ±500 kHz from 150 MHz
        assert start == 149_500_000
        assert end == 150_500_000

    def test_scan_range_uhf(self):
        """Test scan range for UHF band."""
        start, end = get_scan_range(450_000_000)
        # ±500 kHz from 450 MHz
        assert start == 449_500_000
        assert end == 450_500_000

    def test_scan_range_unknown_band(self):
        """Test scan range for frequency outside defined bands."""
        start, end = get_scan_range(300_000_000)
        # ±500 kHz from 300 MHz (default span)
        assert start == 299_500_000
        assert end == 300_500_000

    def test_scan_range_symmetry(self):
        """Test that scan range is symmetric around center frequency."""
        center = 100_000_000
        start, end = get_scan_range(center)
        assert center - start == end - center


class TestBandsDefinitions:
    """Tests for BANDS constant."""

    def test_bands_is_sequence(self):
        """Test that BANDS is a sequence."""
        assert len(BANDS) == 5

    def test_bands_coverage(self):
        """Test that all expected bands are defined."""
        band_names = [band.name for band in BANDS]
        assert "VHF Low" in band_names
        assert "FM Broadcast" in band_names
        assert "Airband" in band_names
        assert "VHF High" in band_names
        assert "UHF" in band_names

    def test_bands_no_overlap(self):
        """Test that bands don't overlap."""
        for i, band1 in enumerate(BANDS):
            for band2 in BANDS[i + 1 :]:
                # Either band1 ends before band2 starts, or band2 ends before band1 starts
                assert band1.end_hz <= band2.start_hz or band2.end_hz <= band1.start_hz, (
                    f"Bands {band1.name} and {band2.name} overlap"
                )

    def test_bands_contiguous_vhf_fm_airband(self):
        """Test that VHF Low, FM Broadcast, and Airband are contiguous."""
        vhf_low = next(b for b in BANDS if b.name == "VHF Low")
        fm_broadcast = next(b for b in BANDS if b.name == "FM Broadcast")
        airband = next(b for b in BANDS if b.name == "Airband")

        # VHF Low ends where FM Broadcast starts
        assert vhf_low.end_hz == fm_broadcast.start_hz
        # FM Broadcast ends where Airband starts
        assert fm_broadcast.end_hz == airband.start_hz


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_boundary_between_vhf_low_and_fm(self):
        """Test frequency exactly at VHF Low/FM Broadcast boundary."""
        freq = 88_000_000  # Boundary
        band = detect_band(freq)
        assert band is not None
        # Should be in FM Broadcast (start is inclusive, end is exclusive)
        assert band.name == "FM Broadcast"

    def test_boundary_between_fm_and_airband(self):
        """Test frequency exactly at FM Broadcast/Airband boundary."""
        freq = 108_000_000  # Boundary
        band = detect_band(freq)
        assert band is not None
        # Should be in Airband
        assert band.name == "Airband"

    def test_boundary_between_airband_and_vhf_high(self):
        """Test frequency exactly at Airband/VHF High boundary."""
        freq = 137_000_000  # Boundary
        band = detect_band(freq)
        assert band is not None
        # Should be in VHF High
        assert band.name == "VHF High"

    def test_one_hz_before_boundary(self):
        """Test frequency one Hz before band boundary."""
        freq = 87_999_999  # One Hz before FM Broadcast
        band = detect_band(freq)
        assert band is not None
        assert band.name == "VHF Low"

    def test_one_hz_after_band_end(self):
        """Test frequency one Hz after band end."""
        freq = 174_000_000  # One Hz at VHF High end (exclusive)
        band = detect_band(freq)
        assert band is None  # Not in VHF High, gap before UHF
