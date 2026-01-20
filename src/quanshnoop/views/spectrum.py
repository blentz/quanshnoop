"""
Spectrum analyzer view helpers.

This module provides helper functions for the spectrum analyzer view,
including radio connection checking and configuration parsing.
"""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)


def check_radio_connection(port: str) -> bool:
    """
    Check if radio is connected at the specified port.

    Verifies the serial port exists and is accessible. Does not attempt
    to communicate with the radio - only checks if the device file exists.

    Args:
        port: Serial port path (e.g., /dev/ttyUSB0)

    Returns:
        True if port exists and is accessible, False otherwise

    Example:
        >>> check_radio_connection("/dev/ttyUSB0")
        True  # or False depending on hardware
    """
    if not port:
        return False

    try:
        # Check if the port exists
        return os.path.exists(port)
    except (OSError, PermissionError) as e:
        logger.warning("Error checking radio port %s: %s", port, e)
        return False


def get_spectrum_config(settings: dict[str, Any]) -> dict[str, Any]:
    """
    Extract spectrum configuration from Pyramid settings.

    Parses spectrum-related settings from the application configuration,
    applying defaults where values are missing.

    Args:
        settings: Pyramid registry settings dict

    Returns:
        Dict with spectrum configuration:
            - start_hz: Starting frequency in Hz
            - end_hz: Ending frequency in Hz
            - step_hz: Step size in Hz
            - scan_delay: Scan delay parameter

    Example:
        >>> settings = {"spectrum.min_frequency": "88000000"}
        >>> config = get_spectrum_config(settings)
        >>> config["start_hz"]
        88000000
    """
    # Default values (FM broadcast band)
    defaults = {
        "start_hz": 88_000_000,
        "end_hz": 108_000_000,
        "step_hz": 25_000,
        "scan_delay": 10,
    }

    try:
        start_hz = int(settings.get("spectrum.min_frequency", defaults["start_hz"]))
    except (ValueError, TypeError):
        start_hz = defaults["start_hz"]

    try:
        end_hz = int(settings.get("spectrum.max_frequency", defaults["end_hz"]))
    except (ValueError, TypeError):
        end_hz = defaults["end_hz"]

    try:
        step_hz = int(settings.get("spectrum.step_size", defaults["step_hz"]))
    except (ValueError, TypeError):
        step_hz = defaults["step_hz"]

    try:
        scan_delay = int(settings.get("spectrum.scan_delay", defaults["scan_delay"]))
    except (ValueError, TypeError):
        scan_delay = defaults["scan_delay"]

    return {
        "start_hz": start_hz,
        "end_hz": end_hz,
        "step_hz": step_hz,
        "scan_delay": scan_delay,
    }


__all__ = ["check_radio_connection", "get_spectrum_config"]
