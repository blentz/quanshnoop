"""
Quanshnoop UI mode system.

This package provides a three-mode tabbed interface for the spectrum analyzer:
- Monitor: Real-time spectrum monitoring
- Survey: Spectrum surveying and analysis
- Memories: Memory channel management
"""

from quanshnoop.ui.modes import BaseModePanel, UIMode
from quanshnoop.ui.state import SharedState

__all__ = ["BaseModePanel", "SharedState", "UIMode"]
