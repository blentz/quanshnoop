"""
Survey signal history view helpers.

This module provides helper functions for the history view,
including database queries for survey signals with pagination and filtering.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime
from typing import Any

from sqlalchemy import and_, asc, create_engine, desc, func, select
from sqlalchemy.orm import Session

from quanshnoop.models import Base, SurveySignal

logger = logging.getLogger(__name__)

# Valid sort columns mapping: URL param -> model attribute
SORT_COLUMNS = {
    "last_seen": "last_seen",
    "frequency": "frequency_bucket_hz",
    "peak_rssi": "peak_rssi_dbm",
    "hits": "hit_count",
    "snr": "snr_db",
    "session": "survey_session_id",
}
DEFAULT_SORT = "last_seen"
DEFAULT_ORDER = "desc"


def get_survey_signals_page(
    db_url: str,
    page: int = 1,
    per_page: int = 50,
    filters: dict[str, Any] | None = None,
    sort_by: str = DEFAULT_SORT,
    sort_order: str = DEFAULT_ORDER,
) -> dict[str, Any]:
    """
    Get paginated survey signal records from database.

    Retrieves SurveySignal records with optional filtering and sorting.

    Args:
        db_url: SQLAlchemy database URL
        page: Page number (1-indexed)
        per_page: Records per page
        filters: Optional filter dict with keys:
            - freq_min: Minimum frequency in MHz (string)
            - freq_max: Maximum frequency in MHz (string)
            - signal_min: Minimum peak RSSI in dBm (string)
            - date_from: Start date (YYYY-MM-DD string)
            - date_to: End date (YYYY-MM-DD string)
            - session_id: Survey session ID (string)
        sort_by: Column to sort by (last_seen, frequency, peak_rssi, hits, snr, session)
        sort_order: Sort direction ('asc' or 'desc')

    Returns:
        Dict with:
            - signals: List of SurveySignal records
            - total: Total record count
            - total_pages: Total number of pages
            - page: Current page number
            - sessions: List of unique session IDs for dropdown
            - sort_by: Active sort column
            - sort_order: Active sort direction

    Example:
        >>> result = get_survey_signals_page("sqlite:///test.db", page=1, per_page=10)
        >>> result["total"]
        42
        >>> len(result["signals"]) <= 10
        True
    """
    page = max(page, 1)
    if per_page < 1:
        per_page = 50

    # Validate sort parameters
    if sort_by not in SORT_COLUMNS:
        sort_by = DEFAULT_SORT
    if sort_order not in ("asc", "desc"):
        sort_order = DEFAULT_ORDER

    filters = filters or {}

    engine = create_engine(db_url)
    Base.metadata.create_all(engine)

    try:
        with Session(engine) as session:
            # Build base query
            query = select(SurveySignal)
            count_query = select(func.count(SurveySignal.id))

            # Apply filters
            conditions = []

            # Frequency range filter (uses frequency_bucket_hz)
            if filters.get("freq_min"):
                try:
                    freq_min_hz = int(float(filters["freq_min"]) * 1_000_000)
                    conditions.append(SurveySignal.frequency_bucket_hz >= freq_min_hz)
                except (ValueError, TypeError):
                    pass

            if filters.get("freq_max"):
                try:
                    freq_max_hz = int(float(filters["freq_max"]) * 1_000_000)
                    conditions.append(SurveySignal.frequency_bucket_hz <= freq_max_hz)
                except (ValueError, TypeError):
                    pass

            # Signal strength filter (uses peak_rssi_dbm)
            if filters.get("signal_min"):
                try:
                    signal_min = float(filters["signal_min"])
                    conditions.append(SurveySignal.peak_rssi_dbm >= signal_min)
                except (ValueError, TypeError):
                    pass

            # Date range filter (uses last_seen)
            if filters.get("date_from"):
                try:
                    date_from = datetime.strptime(filters["date_from"], "%Y-%m-%d")
                    conditions.append(SurveySignal.last_seen >= date_from)
                except (ValueError, TypeError):
                    pass

            if filters.get("date_to"):
                try:
                    date_to = datetime.strptime(filters["date_to"], "%Y-%m-%d")
                    # Include entire day
                    date_to = date_to.replace(hour=23, minute=59, second=59)
                    conditions.append(SurveySignal.last_seen <= date_to)
                except (ValueError, TypeError):
                    pass

            # Session ID filter
            if filters.get("session_id"):
                conditions.append(SurveySignal.survey_session_id == filters["session_id"])

            # Apply conditions
            if conditions:
                query = query.where(and_(*conditions))
                count_query = count_query.where(and_(*conditions))

            # Get total count
            total = session.execute(count_query).scalar_one()

            # Calculate pagination
            total_pages = max(1, math.ceil(total / per_page))
            page = min(page, total_pages)

            offset = (page - 1) * per_page

            # Build sort clause
            sort_column = getattr(SurveySignal, SORT_COLUMNS[sort_by])
            order_func = desc if sort_order == "desc" else asc

            # Execute paginated query
            query = query.order_by(order_func(sort_column)).offset(offset).limit(per_page)
            result = session.execute(query)
            signals = list(result.scalars().all())

            # Get list of unique session IDs for filter dropdown
            session_query = (
                select(SurveySignal.survey_session_id)
                .where(SurveySignal.survey_session_id.isnot(None))
                .distinct()
                .order_by(desc(SurveySignal.survey_session_id))
            )
            session_result = session.execute(session_query)
            sessions = [row[0] for row in session_result.all()]
    finally:
        engine.dispose()

    return {
        "signals": signals,
        "total": total,
        "total_pages": total_pages,
        "page": page,
        "sessions": sessions,
        "sort_by": sort_by,
        "sort_order": sort_order,
    }


# Keep old function name as alias for backward compatibility during transition
get_activity_page = get_survey_signals_page


__all__ = [
    "get_survey_signals_page",
    "get_activity_page",
    "SORT_COLUMNS",
    "DEFAULT_SORT",
    "DEFAULT_ORDER",
]
