"""
Tests for UV-K5 radio command definitions and builders.

This test suite provides comprehensive coverage of the commands layer including:
- Command building with various parameters
- Response parsing
- Frequency validation and conversion
- SpectrumData dataclass functionality
- Edge cases and error handling
"""

import time
from datetime import datetime

import pytest

from quanshnoop.radio.commands import (
    CMD_GET_SCREEN,
    CMD_HELLO,
    CMD_KEY_PRESS,
    CMD_SCAN,
    FREQ_MAX_HZ,
    FREQ_MIN_HZ,
    SpectrumData,
    build_get_screen,
    build_hello,
    build_key_press,
    build_spectrum_scan,
    parse_spectrum_response,
)


class TestBuildHello:
    """Test hello command building."""

    def test_build_hello_default(self) -> None:
        """Build hello with default timestamp (0)."""
        cmd_id, payload = build_hello()

        assert cmd_id == CMD_HELLO
        assert len(payload) == 4
        # Should be zero as little-endian uint32
        assert payload == b"\x00\x00\x00\x00"

    def test_build_hello_with_timestamp(self) -> None:
        """Build hello with specific timestamp."""
        timestamp = 1234567890
        cmd_id, payload = build_hello(timestamp)

        assert cmd_id == CMD_HELLO
        assert len(payload) == 4

        # Verify timestamp is encoded as little-endian
        import struct

        decoded = struct.unpack("<I", payload)[0]
        assert decoded == timestamp

    def test_build_hello_current_time(self) -> None:
        """Build hello with current Unix timestamp."""
        current_time = int(time.time())
        cmd_id, payload = build_hello(current_time)

        assert cmd_id == CMD_HELLO
        assert len(payload) == 4

    def test_build_hello_max_timestamp(self) -> None:
        """Build hello with maximum uint32 timestamp."""
        max_timestamp = 0xFFFFFFFF
        cmd_id, payload = build_hello(max_timestamp)

        assert cmd_id == CMD_HELLO
        assert len(payload) == 4
        assert payload == b"\xff\xff\xff\xff"


class TestBuildSpectrumScan:
    """Test spectrum scan command building."""

    def test_build_spectrum_scan_basic(self) -> None:
        """Build basic spectrum scan command."""
        cmd_id, payload = build_spectrum_scan(
            start_hz=88_000_000,
            end_hz=108_000_000,
        )

        assert cmd_id == CMD_SCAN
        # Payload: mid(4) + step(4) + steps(2) = 10 bytes
        assert len(payload) == 10

    def test_build_spectrum_scan_custom_step(self) -> None:
        """Build spectrum scan with custom step size."""
        cmd_id, payload = build_spectrum_scan(
            start_hz=144_000_000,
            end_hz=148_000_000,
            step_hz=12_500,
        )

        assert cmd_id == CMD_SCAN
        assert len(payload) == 10

        # Verify step is encoded correctly (12500 Hz = 1250 in 10Hz units)
        import struct

        mid_units, step_units, steps = struct.unpack("<IIH", payload)
        assert step_units == 1250  # 12500 Hz / 10 = 1250

    def test_build_spectrum_scan_frequency_conversion(self) -> None:
        """Verify frequency is converted correctly.

        QuanshengDock protocol uses 10Hz units for BOTH:
        - Center frequency (mid = MHz * 100000)
        - Step size (step = kHz * 100)

        See SpectrumAnalyzer.cs line 50:
            mid = (uint)Math.Round(midVM.Value * 100000.0)  // MHz to 10Hz
            step = (uint)Math.Round(stepVM.Value * 100.0)   // kHz to 10Hz
        """
        start_hz = 100_000_000  # 100 MHz
        end_hz = 200_000_000  # 200 MHz
        step_hz = 25_000  # 25 kHz

        cmd_id, payload = build_spectrum_scan(start_hz, end_hz, step_hz)

        import struct

        mid_units, step_units, steps = struct.unpack("<IIH", payload)

        # Mid frequency should be center of range in 10Hz units
        expected_mid_hz = (start_hz + end_hz) // 2
        assert mid_units == expected_mid_hz // 10  # 10Hz units
        assert step_units == step_hz // 10  # 10Hz units for step (25000/10=2500)

    def test_build_spectrum_scan_fm_broadcast(self) -> None:
        """Build scan for FM broadcast band (88-108 MHz)."""
        cmd_id, payload = build_spectrum_scan(
            start_hz=88_000_000,
            end_hz=108_000_000,
            step_hz=100_000,  # 100 kHz
        )

        assert cmd_id == CMD_SCAN
        assert len(payload) == 10

    def test_build_spectrum_scan_2m_ham(self) -> None:
        """Build scan for 2-meter ham band (144-148 MHz)."""
        cmd_id, payload = build_spectrum_scan(
            start_hz=144_000_000,
            end_hz=148_000_000,
            step_hz=25_000,
        )

        assert cmd_id == CMD_SCAN

    def test_build_spectrum_scan_start_below_min(self) -> None:
        """Start frequency below 18 MHz should raise ValueError."""
        with pytest.raises(ValueError, match="start_hz must be between"):
            build_spectrum_scan(
                start_hz=10_000_000,  # Below 18 MHz
                end_hz=100_000_000,
            )

    def test_build_spectrum_scan_start_above_max(self) -> None:
        """Start frequency above 1300 MHz should raise ValueError."""
        with pytest.raises(ValueError, match="start_hz must be between"):
            build_spectrum_scan(
                start_hz=1_400_000_000,  # Above 1300 MHz
                end_hz=1_500_000_000,
            )

    def test_build_spectrum_scan_end_below_min(self) -> None:
        """End frequency below 18 MHz should raise ValueError."""
        with pytest.raises(ValueError, match="end_hz must be between"):
            build_spectrum_scan(
                start_hz=100_000_000,
                end_hz=10_000_000,  # Below 18 MHz
            )

    def test_build_spectrum_scan_end_above_max(self) -> None:
        """End frequency above 1300 MHz should raise ValueError."""
        with pytest.raises(ValueError, match="end_hz must be between"):
            build_spectrum_scan(
                start_hz=100_000_000,
                end_hz=1_400_000_000,  # Above 1300 MHz
            )

    def test_build_spectrum_scan_start_equals_end(self) -> None:
        """Start frequency equal to end should raise ValueError."""
        with pytest.raises(ValueError, match="start_hz must be less than end_hz"):
            build_spectrum_scan(
                start_hz=100_000_000,
                end_hz=100_000_000,
            )

    def test_build_spectrum_scan_start_greater_than_end(self) -> None:
        """Start frequency greater than end should raise ValueError."""
        with pytest.raises(ValueError, match="start_hz must be less than end_hz"):
            build_spectrum_scan(
                start_hz=200_000_000,
                end_hz=100_000_000,
            )

    def test_build_spectrum_scan_zero_step(self) -> None:
        """Zero step size should raise ValueError."""
        with pytest.raises(ValueError, match="step_hz must be positive"):
            build_spectrum_scan(
                start_hz=100_000_000,
                end_hz=200_000_000,
                step_hz=0,
            )

    def test_build_spectrum_scan_negative_step(self) -> None:
        """Negative step size should raise ValueError."""
        with pytest.raises(ValueError, match="step_hz must be positive"):
            build_spectrum_scan(
                start_hz=100_000_000,
                end_hz=200_000_000,
                step_hz=-1000,
            )

    def test_build_spectrum_scan_min_frequency(self) -> None:
        """Scan at minimum frequency (18 MHz) should work."""
        cmd_id, payload = build_spectrum_scan(
            start_hz=FREQ_MIN_HZ,
            end_hz=FREQ_MIN_HZ + 10_000_000,
        )

        assert cmd_id == CMD_SCAN

    def test_build_spectrum_scan_max_frequency(self) -> None:
        """Scan at maximum frequency (1300 MHz) should work."""
        cmd_id, payload = build_spectrum_scan(
            start_hz=FREQ_MAX_HZ - 10_000_000,
            end_hz=FREQ_MAX_HZ,
        )

        assert cmd_id == CMD_SCAN

    def test_build_spectrum_scan_full_range(self) -> None:
        """Scan wide frequency range should work."""
        # With 100Hz units and uint32 for step, max step is huge (429496729500 Hz)
        # But we're limited by uint16 for steps count
        cmd_id, payload = build_spectrum_scan(
            start_hz=FREQ_MIN_HZ,
            end_hz=FREQ_MAX_HZ,
            step_hz=500_000,  # 500 kHz steps
        )

        assert cmd_id == CMD_SCAN


class TestParseSpectrumResponse:
    """Test spectrum response parsing (QuanshengDock CMD_SCAN_REPLY format)."""

    def test_parse_spectrum_response_basic(self) -> None:
        """Parse basic spectrum response with proper header."""
        # Format: len (1 byte) + sync (1 byte) + RSSI data
        payload = bytes([5, 0, 10, 20, 30, 40, 50])
        rssi = parse_spectrum_response(payload)

        assert rssi == [10, 20, 30, 40, 50]

    def test_parse_spectrum_response_empty(self) -> None:
        """Parse empty response (too short)."""
        rssi = parse_spectrum_response(b"")
        assert rssi == []

    def test_parse_spectrum_response_single_value(self) -> None:
        """Parse response with single value."""
        # len=1, sync=0, 1 RSSI value
        payload = bytes([1, 0, 123])
        rssi = parse_spectrum_response(payload)

        assert rssi == [123]

    def test_parse_spectrum_response_all_zeros(self) -> None:
        """Parse response with all zero RSSI values."""
        # len=5, sync=0, 5 zero RSSI values
        payload = bytes([5, 0, 0, 0, 0, 0, 0])
        rssi = parse_spectrum_response(payload)

        assert rssi == [0, 0, 0, 0, 0]

    def test_parse_spectrum_response_all_max(self) -> None:
        """Parse response with all maximum RSSI values (255)."""
        # len=4, sync=0, 4 max RSSI values
        payload = bytes([4, 0, 255, 255, 255, 255])
        rssi = parse_spectrum_response(payload)

        assert rssi == [255, 255, 255, 255]

    def test_parse_spectrum_response_short_header(self) -> None:
        """Parse response with short header (< 2 bytes) returns empty."""
        # Less than 2 bytes = no valid header
        payload = bytes([0x00])
        rssi = parse_spectrum_response(payload)

        assert rssi == []

    def test_parse_spectrum_response_preserves_order(self) -> None:
        """Verify response preserves value order."""
        # len=6, sync=0, 6 RSSI values
        payload = bytes([6, 0, 5, 10, 15, 20, 25, 30])
        rssi = parse_spectrum_response(payload)

        assert rssi == [5, 10, 15, 20, 25, 30]


class TestBuildGetScreen:
    """Test get screen command building."""

    def test_build_get_screen_returns_correct_command_id(self) -> None:
        """Build get screen command returns CMD_GET_SCREEN."""
        cmd_id, payload = build_get_screen()

        assert cmd_id == CMD_GET_SCREEN

    def test_build_get_screen_returns_empty_payload(self) -> None:
        """Build get screen command returns empty payload."""
        cmd_id, payload = build_get_screen()

        assert payload == b""
        assert len(payload) == 0


class TestBuildKeyPress:
    """Test key press command building (QuanshengDock CMD_KEY_PRESS format)."""

    def test_build_key_press_basic(self) -> None:
        """Build basic key press command."""
        cmd_id, payload = build_key_press(5)

        assert cmd_id == CMD_KEY_PRESS
        assert len(payload) == 2  # uint16
        import struct

        assert struct.unpack("<H", payload)[0] == 5

    def test_build_key_press_zero(self) -> None:
        """Build key press with code 0."""
        cmd_id, payload = build_key_press(0)

        assert cmd_id == CMD_KEY_PRESS
        assert len(payload) == 2
        import struct

        assert struct.unpack("<H", payload)[0] == 0

    def test_build_key_press_max(self) -> None:
        """Build key press with maximum code (65535)."""
        cmd_id, payload = build_key_press(65535)

        assert cmd_id == CMD_KEY_PRESS
        import struct

        assert struct.unpack("<H", payload)[0] == 65535

    def test_build_key_press_various_codes(self) -> None:
        """Build key press with various key codes."""
        test_codes = [0, 1, 10, 50, 100, 200, 255, 1000, 65535]

        for code in test_codes:
            cmd_id, payload = build_key_press(code)
            assert cmd_id == CMD_KEY_PRESS
            import struct

            assert struct.unpack("<H", payload)[0] == code

    def test_build_key_press_negative(self) -> None:
        """Negative key code should raise ValueError."""
        with pytest.raises(ValueError, match="key_code must be 0-65535"):
            build_key_press(-1)

    def test_build_key_press_too_large(self) -> None:
        """Key code > 65535 should raise ValueError."""
        with pytest.raises(ValueError, match="key_code must be 0-65535"):
            build_key_press(65536)

    def test_build_key_press_way_too_large(self) -> None:
        """Very large key code should raise ValueError."""
        with pytest.raises(ValueError, match="key_code must be 0-65535"):
            build_key_press(100000)


class TestSpectrumData:
    """Test SpectrumData dataclass."""

    def test_spectrum_data_creation(self) -> None:
        """Create basic SpectrumData instance."""
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=200_000_000,
            step_hz=25_000,
            rssi_values=[10, 20, 30, 40, 50],
            timestamp=datetime(2026, 1, 15, 12, 0, 0),
        )

        assert data.start_hz == 100_000_000
        assert data.end_hz == 200_000_000
        assert data.step_hz == 25_000
        assert len(data.rssi_values) == 5
        assert data.timestamp.year == 2026

    def test_spectrum_data_frequencies_basic(self) -> None:
        """Test frequencies property with basic scan."""
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=100_100_000,
            step_hz=25_000,
            rssi_values=[10, 20, 30, 40, 50],
            timestamp=datetime.now(),
        )

        freqs = data.frequencies
        assert len(freqs) == 5
        assert freqs[0] == 100_000_000
        assert freqs[1] == 100_025_000
        assert freqs[2] == 100_050_000
        assert freqs[3] == 100_075_000
        assert freqs[4] == 100_100_000

    def test_spectrum_data_frequencies_single_value(self) -> None:
        """Test frequencies with single RSSI value."""
        data = SpectrumData(
            start_hz=144_000_000,
            end_hz=144_000_000,
            step_hz=25_000,
            rssi_values=[100],
            timestamp=datetime.now(),
        )

        freqs = data.frequencies
        assert len(freqs) == 1
        assert freqs[0] == 144_000_000

    def test_spectrum_data_frequencies_empty(self) -> None:
        """Test frequencies with no RSSI values."""
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=200_000_000,
            step_hz=25_000,
            rssi_values=[],
            timestamp=datetime.now(),
        )

        freqs = data.frequencies
        assert len(freqs) == 0

    def test_spectrum_data_frequencies_large_step(self) -> None:
        """Test frequencies with large step size (1 MHz)."""
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=105_000_000,
            step_hz=1_000_000,
            rssi_values=[10, 20, 30, 40, 50, 60],
            timestamp=datetime.now(),
        )

        freqs = data.frequencies
        assert len(freqs) == 6
        assert freqs[0] == 100_000_000
        assert freqs[1] == 101_000_000
        assert freqs[2] == 102_000_000
        assert freqs[5] == 105_000_000

    def test_spectrum_data_frequencies_small_step(self) -> None:
        """Test frequencies with small step size (6.25 kHz)."""
        data = SpectrumData(
            start_hz=146_000_000,
            end_hz=146_025_000,
            step_hz=6_250,
            rssi_values=[10, 20, 30, 40, 50],
            timestamp=datetime.now(),
        )

        freqs = data.frequencies
        assert len(freqs) == 5
        assert freqs[0] == 146_000_000
        assert freqs[1] == 146_006_250
        assert freqs[4] == 146_025_000

    def test_spectrum_data_to_dbm_basic(self) -> None:
        """Test RSSI to dBm conversion."""
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=100_100_000,
            step_hz=25_000,
            rssi_values=[0, 100, 200, 255],
            timestamp=datetime.now(),
        )

        dbm = data.to_dbm()
        assert len(dbm) == 4

        # RSSI 0 -> -160 dBm
        assert dbm[0] == -160.0

        # RSSI 100 -> -110 dBm
        assert dbm[1] == -110.0

        # RSSI 200 -> -60 dBm
        assert dbm[2] == -60.0

        # RSSI 255 -> -32.5 dBm
        assert dbm[3] == -32.5

    def test_spectrum_data_to_dbm_empty(self) -> None:
        """Test dBm conversion with no values."""
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=200_000_000,
            step_hz=25_000,
            rssi_values=[],
            timestamp=datetime.now(),
        )

        dbm = data.to_dbm()
        assert len(dbm) == 0

    def test_spectrum_data_to_dbm_all_zeros(self) -> None:
        """Test dBm conversion with all zero RSSI."""
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=100_100_000,
            step_hz=25_000,
            rssi_values=[0, 0, 0, 0],
            timestamp=datetime.now(),
        )

        dbm = data.to_dbm()
        assert all(val == -160.0 for val in dbm)

    def test_spectrum_data_to_dbm_all_max(self) -> None:
        """Test dBm conversion with all maximum RSSI."""
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=100_100_000,
            step_hz=25_000,
            rssi_values=[255, 255, 255],
            timestamp=datetime.now(),
        )

        dbm = data.to_dbm()
        assert all(val == -32.5 for val in dbm)

    def test_spectrum_data_to_dbm_typical_values(self) -> None:
        """Test dBm conversion with typical RSSI values."""
        # Typical weak to strong signals
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=100_100_000,
            step_hz=25_000,
            rssi_values=[50, 100, 150, 200],
            timestamp=datetime.now(),
        )

        dbm = data.to_dbm()
        assert len(dbm) == 4
        assert dbm[0] == -135.0  # Weak
        assert dbm[1] == -110.0  # Medium
        assert dbm[2] == -85.0  # Strong
        assert dbm[3] == -60.0  # Very strong

    def test_spectrum_data_frequencies_matches_rssi_count(self) -> None:
        """Verify frequencies list matches RSSI count."""
        rssi_values = [10, 20, 30, 40, 50, 60, 70, 80, 90]
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=200_000_000,
            step_hz=12_500,
            rssi_values=rssi_values,
            timestamp=datetime.now(),
        )

        freqs = data.frequencies
        dbm = data.to_dbm()

        assert len(freqs) == len(rssi_values)
        assert len(dbm) == len(rssi_values)

    def test_spectrum_data_timestamp_preserved(self) -> None:
        """Verify timestamp is preserved correctly."""
        ts = datetime(2026, 1, 15, 14, 30, 45)
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=200_000_000,
            step_hz=25_000,
            rssi_values=[10, 20, 30],
            timestamp=ts,
        )

        assert data.timestamp == ts
        assert data.timestamp.year == 2026
        assert data.timestamp.month == 1
        assert data.timestamp.day == 15
        assert data.timestamp.hour == 14
        assert data.timestamp.minute == 30
        assert data.timestamp.second == 45

    def test_spectrum_data_fm_broadcast_example(self) -> None:
        """Test with realistic FM broadcast scan."""
        # FM broadcast: 88-108 MHz in 100 kHz steps = 200 samples
        data = SpectrumData(
            start_hz=88_000_000,
            end_hz=108_000_000,
            step_hz=100_000,
            rssi_values=[50 + i for i in range(200)],  # Simulated values
            timestamp=datetime.now(),
        )

        freqs = data.frequencies
        assert len(freqs) == 200
        assert freqs[0] == 88_000_000
        assert freqs[-1] == 88_000_000 + (199 * 100_000)

    def test_spectrum_data_2m_ham_example(self) -> None:
        """Test with realistic 2-meter ham band scan."""
        # 2m band: 144-148 MHz in 25 kHz steps = 160 samples
        data = SpectrumData(
            start_hz=144_000_000,
            end_hz=148_000_000,
            step_hz=25_000,
            rssi_values=[30 + (i % 50) for i in range(160)],
            timestamp=datetime.now(),
        )

        freqs = data.frequencies
        dbm = data.to_dbm()

        assert len(freqs) == 160
        assert len(dbm) == 160
        assert freqs[0] == 144_000_000


class TestCommandConstants:
    """Test command constant values."""

    def test_command_id_values(self) -> None:
        """Verify command IDs match QuanshengDock specification."""
        assert CMD_HELLO == 0x0514
        assert CMD_SCAN == 0x0808  # QuanshengDock spectrum scan
        assert CMD_KEY_PRESS == 0x0801  # QuanshengDock key press

    def test_frequency_limits(self) -> None:
        """Verify frequency limits match specification."""
        assert FREQ_MIN_HZ == 18_000_000  # 18 MHz
        assert FREQ_MAX_HZ == 1_300_000_000  # 1300 MHz


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_spectrum_scan_at_boundaries(self) -> None:
        """Test spectrum scan at exact frequency boundaries."""
        # Minimum frequency
        cmd_id, payload = build_spectrum_scan(
            start_hz=FREQ_MIN_HZ,
            end_hz=FREQ_MIN_HZ + 1_000_000,
        )
        assert cmd_id == CMD_SCAN

        # Maximum frequency
        cmd_id, payload = build_spectrum_scan(
            start_hz=FREQ_MAX_HZ - 1_000_000,
            end_hz=FREQ_MAX_HZ,
        )
        assert cmd_id == CMD_SCAN

    def test_spectrum_data_with_current_time(self) -> None:
        """Test SpectrumData with current timestamp."""
        now = datetime.now()
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=200_000_000,
            step_hz=25_000,
            rssi_values=[10, 20, 30],
            timestamp=now,
        )

        # Timestamp should be very close to now (within 1 second)
        assert abs((data.timestamp - now).total_seconds()) < 1.0

    def test_large_scan_many_samples(self) -> None:
        """Test with very large scan (many samples)."""
        # Full range with fine steps = many samples
        data = SpectrumData(
            start_hz=100_000_000,
            end_hz=200_000_000,
            step_hz=10_000,  # 10 kHz steps
            rssi_values=[100] * 10_000,  # 10,000 samples
            timestamp=datetime.now(),
        )

        freqs = data.frequencies
        assert len(freqs) == 10_000
        assert freqs[0] == 100_000_000
        assert freqs[-1] == 100_000_000 + (9_999 * 10_000)
