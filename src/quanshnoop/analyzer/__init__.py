"""
Spectrum analyzer and signal detection module.

This module provides the core functionality for scanning frequency ranges,
detecting active transmissions, and analyzing signal characteristics.

Components:
    - scanner: Frequency range scanning and coordination
    - detector: Signal detection and threshold management
    - logger: Activity logging to database
    - range_scanner: Simple frequency range iteration
    - peak_detector: Peak detection with rolling noise floor for survey mode
"""

from .detector import DetectedSignal, SignalDetector
from .logger import ActivityLogger
from .peak_detector import DetectedPeak, PeakDetector, RollingNoiseFloor
from .range_scanner import RangeScanner, ScanConfig, ScanDirection, ScanRange, ScanState

__all__ = [
    "DetectedSignal",
    "SignalDetector",
    "ActivityLogger",
    "RangeScanner",
    "ScanConfig",
    "ScanDirection",
    "ScanRange",
    "ScanState",
    "DetectedPeak",
    "PeakDetector",
    "RollingNoiseFloor",
    "detector",
    "logger",
    "scanner",
    "range_scanner",
    "peak_detector",
]
