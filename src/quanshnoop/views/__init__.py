"""
Pyramid views for the Quanshnoop web interface.

This module contains view handlers for:
    - home: Application landing page
    - spectrum: Real-time spectrum analyzer visualization
    - history: Historical activity log browsing
"""

from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING, Any

from bokeh.embed import server_document
from pyramid.view import view_config

if TYPE_CHECKING:
    from pyramid.request import Request

from quanshnoop.views.history import (
    DEFAULT_ORDER,
    DEFAULT_SORT,
    SORT_COLUMNS,
    get_survey_signals_page,
)
from quanshnoop.views.spectrum import (
    check_radio_connection,
    get_spectrum_config,
)

logger = logging.getLogger(__name__)


@view_config(route_name="home", renderer="home.jinja2")
def home_view(request: Request) -> dict[str, Any]:
    """
    Home page view.

    Renders the landing page with feature cards linking to spectrum
    analyzer and activity history.

    Args:
        request: Pyramid request object

    Returns:
        Template context dict
    """
    return {}


@view_config(route_name="spectrum", renderer="spectrum.jinja2")
def spectrum_view(request: Request) -> dict[str, Any]:
    """
    Spectrum analyzer view.

    Displays real-time spectrum visualization when radio is connected,
    or an error message when disconnected.

    Uses Bokeh's server_document embedding to inject the Bokeh app
    directly into the page (no iframe needed).

    Args:
        request: Pyramid request object

    Returns:
        Template context dict with radio status and spectrum config
    """
    settings = request.registry.settings

    # Get radio configuration
    radio_port = settings.get("radio.port", "/dev/ttyUSB0")

    # Check radio connection
    radio_connected = check_radio_connection(radio_port)

    # Get spectrum configuration
    config = get_spectrum_config(settings)

    # Get Bokeh server URL
    bokeh_port = settings.get("bokeh.port", "5006")
    bokeh_server_url = f"http://localhost:{bokeh_port}/spectrum"

    # Generate the Bokeh embedding script using server_document
    # This connects to the running Bokeh server via WebSocket
    bokeh_script = None
    if radio_connected:
        try:
            bokeh_script = server_document(bokeh_server_url)
        except Exception as e:
            logger.warning(f"Failed to connect to Bokeh server: {e}")
            bokeh_script = None

    return {
        "radio_connected": radio_connected,
        "radio_port": radio_port,
        "start_mhz": config["start_hz"] / 1_000_000,
        "end_mhz": config["end_hz"] / 1_000_000,
        "step_khz": config["step_hz"] / 1_000,
        "bokeh_server_url": bokeh_server_url,
        "bokeh_script": bokeh_script,
    }


@view_config(route_name="history", renderer="history.jinja2")
def history_view(request: Request) -> dict[str, Any]:
    """
    Survey signal history view.

    Displays paginated survey signal records with filtering and sorting.

    Args:
        request: Pyramid request object

    Returns:
        Template context dict with signals and pagination info
    """
    settings = request.registry.settings

    # Get pagination parameters
    try:
        page = int(request.params.get("page", 1))
        page = max(page, 1)
    except (ValueError, TypeError):
        page = 1

    per_page = 50

    # Get filter parameters
    filters = {
        "freq_min": request.params.get("freq_min"),
        "freq_max": request.params.get("freq_max"),
        "signal_min": request.params.get("signal_min"),
        "date_from": request.params.get("date_from"),
        "date_to": request.params.get("date_to"),
        "session_id": request.params.get("session_id"),
    }

    # Get sort parameters
    sort_by = request.params.get("sort_by", DEFAULT_SORT)
    sort_order = request.params.get("sort_order", DEFAULT_ORDER)
    if sort_by not in SORT_COLUMNS:
        sort_by = DEFAULT_SORT
    if sort_order not in ("asc", "desc"):
        sort_order = DEFAULT_ORDER

    # Get survey signal records
    db_url = settings.get("sqlalchemy.url", "sqlite:///quanshnoop.db")
    result = get_survey_signals_page(db_url, page, per_page, filters, sort_by, sort_order)

    return {
        "signals": result["signals"],
        "sessions": result["sessions"],
        "total_records": result["total"],
        "current_page": page,
        "total_pages": result["total_pages"],
        "per_page": per_page,
        "filter_freq_min": filters["freq_min"],
        "filter_freq_max": filters["freq_max"],
        "filter_signal_min": filters["signal_min"],
        "filter_date_from": filters["date_from"],
        "filter_date_to": filters["date_to"],
        "filter_session_id": filters["session_id"],
        "sort_by": result["sort_by"],
        "sort_order": result["sort_order"],
        "bokeh_script": None,  # DataTable integration deferred
        "bokeh_div": None,
    }


__all__ = ["home_view", "spectrum_view", "history_view"]
