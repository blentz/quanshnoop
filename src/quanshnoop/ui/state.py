"""
Shared state management for UI modes.

This module provides centralized state management and event publishing/subscription
for communication between UI modes and components.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import serial as serial_module
from bokeh.models import ColumnDataSource

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from bokeh.document import Document

__all__ = ["SharedState"]


@dataclass
class SharedState:
    """Shared state across all UI modes."""

    # Document reference for UI updates
    doc: "Document | None" = None

    # Connection state
    serial: serial_module.Serial | None = None
    port: str = "/dev/ttyUSB0"
    is_connected: bool = False
    is_reading: bool = False

    # Spectrum data sources (shared across modes)
    spectrum_source: ColumnDataSource | None = None
    waterfall_source: ColumnDataSource | None = None

    # Event subscribers
    _subscribers: dict[str, list[Callable[..., Any]]] = field(default_factory=dict)

    def subscribe(self, event: str, callback: Callable[..., Any]) -> None:
        """
        Subscribe to an event.

        Args:
            event: Event name to subscribe to
            callback: Function to call when event is published
        """
        if event not in self._subscribers:
            self._subscribers[event] = []
        self._subscribers[event].append(callback)

    def publish(self, event: str, **kwargs: Any) -> None:
        """
        Publish an event to all subscribers.

        Args:
            event: Event name to publish
            **kwargs: Event data to pass to subscribers
        """
        subscribers = self._subscribers.get(event, [])
        logger.info(
            "SharedState.publish('%s') - %d subscribers, kwargs=%s", event, len(subscribers), kwargs
        )
        for callback in subscribers:
            try:
                callback(**kwargs)
                logger.info(
                    "SharedState.publish('%s') - callback %s completed", event, callback.__name__
                )
            except Exception:
                logger.exception(
                    "SharedState.publish('%s') - callback %s raised exception",
                    event,
                    callback.__name__,
                )
