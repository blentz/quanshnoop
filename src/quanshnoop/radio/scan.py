"""Scan command builders for UV-K5 radio.

This module provides helper functions for building scan-related packets,
centralizing the protocol details and avoiding code duplication.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import TYPE_CHECKING

from quanshnoop.radio.commands import CMD_SCAN, CMD_SCAN_ADJUST
from quanshnoop.radio.protocol import build_packet

if TYPE_CHECKING:
    import serial

# Radio hardware constraints
MIN_STEP_HZ = 6_250  # 6.25 kHz minimum step size
MAX_STEPS = 81  # Maximum steps per scan
DEFAULT_STEP_HZ = 25_000  # 25 kHz default step


@dataclass
class ScanParams:
    """Parameters for a spectrum scan command."""

    center_hz: int
    step_hz: int
    steps: int

    @property
    def start_hz(self) -> int:
        """Calculate start frequency from center."""
        return self.center_hz - (self.step_hz * self.steps // 2)

    @property
    def end_hz(self) -> int:
        """Calculate end frequency from center."""
        return self.center_hz + (self.step_hz * self.steps // 2)

    @property
    def span_hz(self) -> int:
        """Total frequency span."""
        return self.end_hz - self.start_hz


def calculate_scan_params(
    center_hz: int,
    span_hz: int | None = None,
    start_hz: int | None = None,
    end_hz: int | None = None,
    step_hz: int | None = None,
) -> ScanParams:
    """
    Calculate scan parameters from various input combinations.

    Supports multiple ways to specify the scan range:
    - center_hz + span_hz
    - center_hz + start_hz + end_hz (uses these for span)
    - All defaults (uses DEFAULT_STEP_HZ and MAX_STEPS)

    Args:
        center_hz: Center frequency in Hz
        span_hz: Total span in Hz (optional)
        start_hz: Start frequency in Hz (optional, used to calculate span)
        end_hz: End frequency in Hz (optional, used to calculate span)
        step_hz: Step size in Hz (optional, calculated from span if not provided)

    Returns:
        ScanParams with validated parameters
    """
    # Determine span from inputs
    if span_hz is None:
        if start_hz is not None and end_hz is not None:
            span_hz = end_hz - start_hz
        else:
            # Default span: 81 steps * 25 kHz = 2.025 MHz
            span_hz = MAX_STEPS * DEFAULT_STEP_HZ

    # Calculate step size to fit span in MAX_STEPS
    if step_hz is None:
        step_hz = span_hz // MAX_STEPS
        # Enforce minimum step size
        step_hz = max(step_hz, MIN_STEP_HZ)

    # Calculate number of steps
    steps = span_hz // step_hz
    # Ensure odd number for symmetric spectrum around center
    if steps % 2 == 0:
        steps += 1
    # Cap at maximum
    steps = min(steps, MAX_STEPS)

    return ScanParams(center_hz=center_hz, step_hz=step_hz, steps=steps)


def build_scan_packet(params: ScanParams) -> bytes:
    """
    Build a CMD_SCAN packet from scan parameters.

    Args:
        params: Scan parameters

    Returns:
        Complete packet bytes ready to send
    """
    # QuanshengDock uses 10Hz units for both frequency AND step
    # See SpectrumAnalyzer.cs line 50:
    #   mid = (uint)Math.Round(midVM.Value * 100000.0)  // MHz * 100000 = 10Hz units
    #   step = (uint)Math.Round(stepVM.Value * 100.0)   // kHz * 100 = 10Hz units
    freq_10hz = params.center_hz // 10
    step_10hz = params.step_hz // 10
    payload = struct.pack("<IIH", freq_10hz, step_10hz, params.steps)
    return build_packet(CMD_SCAN, payload)


def build_scan_adjust_packet(params: ScanParams) -> bytes:
    """
    Build a CMD_SCAN_ADJUST packet from scan parameters.

    Used to adjust an existing scan without fully restarting.

    Args:
        params: Scan parameters

    Returns:
        Complete packet bytes ready to send
    """
    # QuanshengDock uses 10Hz units for both frequency AND step
    freq_10hz = params.center_hz // 10
    step_10hz = params.step_hz // 10
    payload = struct.pack("<IIH", freq_10hz, step_10hz, params.steps)
    return build_packet(CMD_SCAN_ADJUST, payload)


def send_scan_command(
    ser: "serial.Serial",
    params: ScanParams,
    *,
    use_adjust: bool = False,
) -> None:
    """
    Send a scan command to the radio.

    Resets the input buffer before sending to clear stale data.

    Args:
        ser: Open serial connection
        params: Scan parameters
        use_adjust: If True, use CMD_SCAN_ADJUST instead of CMD_SCAN
    """
    if use_adjust:
        packet = build_scan_adjust_packet(params)
    else:
        packet = build_scan_packet(params)

    ser.reset_input_buffer()
    ser.write(packet)
    ser.flush()
