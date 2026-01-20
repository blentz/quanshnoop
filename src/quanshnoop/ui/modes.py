"""
UI mode definitions for Quanshnoop spectrum analyzer.

This module defines the base architecture for the three-mode UI system:
- Monitor: Real-time spectrum monitoring and visualization
- Survey: Spectrum surveying and data collection
- Memories: Memory channel management

Each mode is implemented as a separate panel that can be activated/deactivated
to manage resources efficiently.
"""

from abc import ABC, abstractmethod
from enum import Enum, auto
from typing import TYPE_CHECKING

from bokeh.models import TabPanel

if TYPE_CHECKING:
    from quanshnoop.ui.state import SharedState

__all__ = ["UIMode", "BaseModePanel"]


class UIMode(Enum):
    """Available UI modes."""

    MONITOR = auto()
    SURVEY = auto()
    MEMORIES = auto()


class BaseModePanel(ABC):
    """Base class for mode-specific UI panels."""

    def __init__(self, shared_state: "SharedState") -> None:
        """
        Initialize the mode panel.

        Args:
            shared_state: Shared state object for cross-panel communication
        """
        self._shared = shared_state

    @property
    @abstractmethod
    def title(self) -> str:
        """Tab title for this mode."""
        pass

    @abstractmethod
    def build(self) -> TabPanel:
        """
        Build and return the Bokeh TabPanel for this mode.

        Returns:
            Configured Bokeh TabPanel ready to be added to tabs
        """
        pass

    @abstractmethod
    def on_activate(self) -> None:
        """Called when this mode's tab becomes active."""
        pass

    @abstractmethod
    def on_deactivate(self) -> None:
        """Called when switching away from this mode."""
        pass
