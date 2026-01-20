"""
Tests for spectrum view helpers.

Tests cover radio connection checking and configuration parsing
with various input scenarios.
"""

import os
import tempfile
from typing import Any
from unittest.mock import patch

import pytest

from quanshnoop.views.spectrum import check_radio_connection, get_spectrum_config


class TestCheckRadioConnection:
    """Tests for check_radio_connection function."""

    def test_connection_with_existing_device(self, tmp_path: Any) -> None:
        """Test connection check with existing device file."""
        # Create a temporary file to simulate a device
        device_file = tmp_path / "ttyUSB0"
        device_file.touch()

        result = check_radio_connection(str(device_file))

        assert result is True

    def test_connection_with_nonexistent_device(self) -> None:
        """Test connection check with non-existent device."""
        result = check_radio_connection("/dev/nonexistent_device_xyz123")

        assert result is False

    def test_connection_with_empty_port(self) -> None:
        """Test connection check with empty port string."""
        result = check_radio_connection("")

        assert result is False

    def test_connection_with_none_like_path(self) -> None:
        """Test connection check with path that doesn't exist."""
        result = check_radio_connection("/this/path/does/not/exist")

        assert result is False

    def test_connection_with_permission_error(self, tmp_path: Any) -> None:
        """Test connection check handles permission errors gracefully."""
        device_file = tmp_path / "ttyUSB0"
        device_file.touch()

        # Mock os.path.exists to raise PermissionError
        with patch("os.path.exists", side_effect=PermissionError("Permission denied")):
            result = check_radio_connection(str(device_file))

        assert result is False

    def test_connection_with_oserror(self, tmp_path: Any) -> None:
        """Test connection check handles OSError gracefully."""
        with patch("os.path.exists", side_effect=OSError("I/O error")):
            result = check_radio_connection("/dev/ttyUSB0")

        assert result is False

    def test_connection_with_real_tty_path(self) -> None:
        """Test with /dev/null which always exists on Unix."""
        # /dev/null always exists on Unix systems
        result = check_radio_connection("/dev/null")

        assert result is True

    def test_connection_logs_warning_on_error(self, tmp_path: Any, caplog: Any) -> None:
        """Test that permission errors are logged as warnings."""
        import logging

        with patch("os.path.exists", side_effect=PermissionError("denied")):
            with caplog.at_level(logging.WARNING):
                check_radio_connection("/dev/ttyUSB0")

        assert "Error checking radio port" in caplog.text


class TestGetSpectrumConfig:
    """Tests for get_spectrum_config function."""

    def test_default_values(self) -> None:
        """Test that defaults are returned when no settings provided."""
        settings: dict[str, Any] = {}

        config = get_spectrum_config(settings)

        assert config["start_hz"] == 88_000_000
        assert config["end_hz"] == 108_000_000
        assert config["step_hz"] == 25_000
        assert config["scan_delay"] == 10

    def test_custom_start_frequency(self) -> None:
        """Test custom start frequency from settings."""
        settings = {"spectrum.min_frequency": "144000000"}

        config = get_spectrum_config(settings)

        assert config["start_hz"] == 144_000_000

    def test_custom_end_frequency(self) -> None:
        """Test custom end frequency from settings."""
        settings = {"spectrum.max_frequency": "148000000"}

        config = get_spectrum_config(settings)

        assert config["end_hz"] == 148_000_000

    def test_custom_step_size(self) -> None:
        """Test custom step size from settings."""
        settings = {"spectrum.step_size": "12500"}

        config = get_spectrum_config(settings)

        assert config["step_hz"] == 12_500

    def test_custom_scan_delay(self) -> None:
        """Test custom scan delay from settings."""
        settings = {"spectrum.scan_delay": "20"}

        config = get_spectrum_config(settings)

        assert config["scan_delay"] == 20

    def test_all_custom_values(self) -> None:
        """Test all custom values together."""
        settings = {
            "spectrum.min_frequency": "430000000",
            "spectrum.max_frequency": "440000000",
            "spectrum.step_size": "6250",
            "spectrum.scan_delay": "5",
        }

        config = get_spectrum_config(settings)

        assert config["start_hz"] == 430_000_000
        assert config["end_hz"] == 440_000_000
        assert config["step_hz"] == 6_250
        assert config["scan_delay"] == 5

    def test_invalid_start_frequency_uses_default(self) -> None:
        """Test invalid start frequency falls back to default."""
        settings = {"spectrum.min_frequency": "not_a_number"}

        config = get_spectrum_config(settings)

        assert config["start_hz"] == 88_000_000

    def test_invalid_end_frequency_uses_default(self) -> None:
        """Test invalid end frequency falls back to default."""
        settings = {"spectrum.max_frequency": "invalid"}

        config = get_spectrum_config(settings)

        assert config["end_hz"] == 108_000_000

    def test_invalid_step_size_uses_default(self) -> None:
        """Test invalid step size falls back to default."""
        settings = {"spectrum.step_size": "bad_value"}

        config = get_spectrum_config(settings)

        assert config["step_hz"] == 25_000

    def test_invalid_scan_delay_uses_default(self) -> None:
        """Test invalid scan delay falls back to default."""
        settings = {"spectrum.scan_delay": "xyz"}

        config = get_spectrum_config(settings)

        assert config["scan_delay"] == 10

    def test_none_values_use_defaults(self) -> None:
        """Test None values fall back to defaults."""
        settings = {
            "spectrum.min_frequency": None,
            "spectrum.max_frequency": None,
        }

        config = get_spectrum_config(settings)

        assert config["start_hz"] == 88_000_000
        assert config["end_hz"] == 108_000_000

    def test_integer_values_in_settings(self) -> None:
        """Test that integer values work (not just strings)."""
        settings = {
            "spectrum.min_frequency": 146000000,
            "spectrum.max_frequency": 148000000,
        }

        config = get_spectrum_config(settings)

        assert config["start_hz"] == 146_000_000
        assert config["end_hz"] == 148_000_000

    def test_float_string_values_use_default(self) -> None:
        """Test that float strings fall back to default (int() can't parse them)."""
        settings = {"spectrum.min_frequency": "144000000.5"}

        config = get_spectrum_config(settings)

        # int("144000000.5") raises ValueError, so falls back to default
        assert config["start_hz"] == 88_000_000

    def test_empty_string_uses_default(self) -> None:
        """Test empty string falls back to default."""
        settings = {"spectrum.min_frequency": ""}

        config = get_spectrum_config(settings)

        assert config["start_hz"] == 88_000_000

    def test_whitespace_string_uses_default(self) -> None:
        """Test whitespace string falls back to default."""
        settings = {"spectrum.min_frequency": "  "}

        config = get_spectrum_config(settings)

        assert config["start_hz"] == 88_000_000

    def test_negative_values_accepted(self) -> None:
        """Test negative values are accepted (validation elsewhere)."""
        settings = {"spectrum.scan_delay": "-5"}

        config = get_spectrum_config(settings)

        # Negative values are allowed by this function
        # Validation happens in the scanner
        assert config["scan_delay"] == -5
