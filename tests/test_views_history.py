"""
Tests for history view helpers.

Tests cover survey signal pagination, filtering, and sorting with various input scenarios.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from quanshnoop.models import Base, SurveySignal
from quanshnoop.views.history import (
    DEFAULT_ORDER,
    DEFAULT_SORT,
    SORT_COLUMNS,
    get_survey_signals_page,
)


@pytest.fixture
def test_db_url(tmp_path: Any) -> str:
    """Create a temporary database URL for testing."""
    db_path = tmp_path / "test.db"
    return f"sqlite:///{db_path}"


@pytest.fixture
def populated_db(test_db_url: str) -> str:
    """Create a database with sample survey signal records."""
    engine = create_engine(test_db_url)
    Base.metadata.create_all(engine)

    try:
        with Session(engine) as session:
            # Create sample signals at different frequencies and times
            base_time = datetime(2026, 1, 15, 12, 0, 0, tzinfo=UTC)

            # Session 1: 10 signals at 146.52 MHz with varying hit counts
            for i in range(10):
                signal = SurveySignal.from_detection(
                    frequency_hz=146_520_000 + i * 12500,  # Spread across buckets
                    bucket_size_hz=12500,
                    rssi_dbm=-85.0 + i,  # -85 to -76 dBm
                    noise_floor_dbm=-120.0,
                    timestamp=base_time - timedelta(hours=i),
                    survey_session_id="session1",
                )
                signal.hit_count = 10 - i  # 10 down to 1 hits
                session.add(signal)

            # Session 2: 2 signals at higher frequencies
            signal1 = SurveySignal.from_detection(
                frequency_hz=446_000_000,
                bucket_size_hz=12500,
                rssi_dbm=-95.0,
                noise_floor_dbm=-125.0,
                timestamp=base_time - timedelta(hours=20),
                survey_session_id="session2",
            )
            signal1.hit_count = 5
            session.add(signal1)

            signal2 = SurveySignal.from_detection(
                frequency_hz=462_562_500,
                bucket_size_hz=12500,
                rssi_dbm=-110.0,
                noise_floor_dbm=-130.0,
                timestamp=base_time - timedelta(days=2),
                survey_session_id="session2",
            )
            signal2.hit_count = 1
            session.add(signal2)

            session.commit()
    finally:
        engine.dispose()

    return test_db_url


class TestGetSurveySignalsPage:
    """Tests for get_survey_signals_page function."""

    def test_empty_database(self, test_db_url: str) -> None:
        """Test with empty database."""
        result = get_survey_signals_page(test_db_url, page=1, per_page=10)

        assert result["signals"] == []
        assert result["total"] == 0
        assert result["total_pages"] == 1
        assert result["page"] == 1
        assert result["sessions"] == []
        assert result["sort_by"] == DEFAULT_SORT
        assert result["sort_order"] == DEFAULT_ORDER

    def test_first_page(self, populated_db: str) -> None:
        """Test retrieving first page of results."""
        result = get_survey_signals_page(populated_db, page=1, per_page=5)

        assert len(result["signals"]) == 5
        assert result["total"] == 12
        assert result["total_pages"] == 3
        assert result["page"] == 1

    def test_second_page(self, populated_db: str) -> None:
        """Test retrieving second page."""
        result = get_survey_signals_page(populated_db, page=2, per_page=5)

        assert len(result["signals"]) == 5
        assert result["page"] == 2

    def test_last_page_partial(self, populated_db: str) -> None:
        """Test last page with partial results."""
        result = get_survey_signals_page(populated_db, page=3, per_page=5)

        assert len(result["signals"]) == 2  # 12 total, 10 on first 2 pages
        assert result["page"] == 3

    def test_page_beyond_total(self, populated_db: str) -> None:
        """Test page number beyond total pages returns last page."""
        result = get_survey_signals_page(populated_db, page=100, per_page=5)

        assert result["page"] == 3  # Clamped to last page
        assert len(result["signals"]) == 2

    def test_negative_page_becomes_one(self, populated_db: str) -> None:
        """Test negative page number becomes 1."""
        result = get_survey_signals_page(populated_db, page=-5, per_page=5)

        assert result["page"] == 1

    def test_zero_page_becomes_one(self, populated_db: str) -> None:
        """Test zero page number becomes 1."""
        result = get_survey_signals_page(populated_db, page=0, per_page=5)

        assert result["page"] == 1

    def test_invalid_per_page_uses_default(self, populated_db: str) -> None:
        """Test invalid per_page uses default."""
        result = get_survey_signals_page(populated_db, page=1, per_page=0)

        assert len(result["signals"]) <= 50  # Default per_page

    def test_negative_per_page_uses_default(self, populated_db: str) -> None:
        """Test negative per_page uses default."""
        result = get_survey_signals_page(populated_db, page=1, per_page=-10)

        assert result["total_pages"] >= 1

    def test_ordering_newest_first(self, populated_db: str) -> None:
        """Test results are ordered newest first by default (last_seen desc)."""
        result = get_survey_signals_page(populated_db, page=1, per_page=10)

        signals = result["signals"]
        for i in range(len(signals) - 1):
            assert signals[i].last_seen >= signals[i + 1].last_seen

    def test_filter_by_min_frequency(self, populated_db: str) -> None:
        """Test filtering by minimum frequency."""
        filters = {"freq_min": "400"}  # 400 MHz

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        # Should only include 446 MHz and 462 MHz signals
        assert result["total"] == 2
        for signal in result["signals"]:
            assert signal.frequency_bucket_hz >= 400_000_000

    def test_filter_by_max_frequency(self, populated_db: str) -> None:
        """Test filtering by maximum frequency."""
        filters = {"freq_max": "200"}  # 200 MHz

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        # Should only include 146 MHz signals
        assert result["total"] == 10
        for signal in result["signals"]:
            assert signal.frequency_bucket_hz <= 200_000_000

    def test_filter_by_frequency_range(self, populated_db: str) -> None:
        """Test filtering by frequency range."""
        filters = {"freq_min": "440", "freq_max": "450"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        assert result["total"] == 1
        assert result["signals"][0].frequency_bucket_hz == 446_000_000

    def test_filter_by_min_signal(self, populated_db: str) -> None:
        """Test filtering by minimum signal strength (peak_rssi_dbm)."""
        filters = {"signal_min": "-90"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        # Should only include signals >= -90 dBm
        for signal in result["signals"]:
            assert signal.peak_rssi_dbm >= -90

    def test_filter_by_date_from(self, populated_db: str) -> None:
        """Test filtering by start date."""
        filters = {"date_from": "2026-01-14"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        # Should exclude the signal from 2 days ago
        assert result["total"] == 11

    def test_filter_by_date_to(self, populated_db: str) -> None:
        """Test filtering by end date."""
        filters = {"date_to": "2026-01-13"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        # Should only include the signal from 2 days ago (Jan 13)
        assert result["total"] == 1

    def test_filter_by_date_range(self, populated_db: str) -> None:
        """Test filtering by date range."""
        filters = {"date_from": "2026-01-14", "date_to": "2026-01-15"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        # Should include all Jan 14 and Jan 15 signals (11 total)
        assert result["total"] == 11

    def test_filter_by_session_id(self, populated_db: str) -> None:
        """Test filtering by session ID."""
        filters = {"session_id": "session1"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        assert result["total"] == 10
        for signal in result["signals"]:
            assert signal.survey_session_id == "session1"

    def test_filter_by_session_id_session2(self, populated_db: str) -> None:
        """Test filtering by different session ID."""
        filters = {"session_id": "session2"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        assert result["total"] == 2
        for signal in result["signals"]:
            assert signal.survey_session_id == "session2"

    def test_sessions_list_returned(self, populated_db: str) -> None:
        """Test that unique session IDs are returned."""
        result = get_survey_signals_page(populated_db, page=1, per_page=50)

        assert "sessions" in result
        assert set(result["sessions"]) == {"session1", "session2"}

    def test_invalid_freq_min_filter_ignored(self, populated_db: str) -> None:
        """Test invalid freq_min filter is ignored."""
        filters = {"freq_min": "not_a_number"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        assert result["total"] == 12  # All records

    def test_invalid_freq_max_filter_ignored(self, populated_db: str) -> None:
        """Test invalid freq_max filter is ignored."""
        filters = {"freq_max": "invalid"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        assert result["total"] == 12

    def test_invalid_signal_min_filter_ignored(self, populated_db: str) -> None:
        """Test invalid signal_min filter is ignored."""
        filters = {"signal_min": "xyz"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        assert result["total"] == 12

    def test_invalid_date_from_filter_ignored(self, populated_db: str) -> None:
        """Test invalid date_from filter is ignored."""
        filters = {"date_from": "not-a-date"}

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        assert result["total"] == 12

    def test_invalid_date_to_filter_ignored(self, populated_db: str) -> None:
        """Test invalid date_to filter is ignored."""
        filters = {"date_to": "2026/01/15"}  # Wrong format

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        assert result["total"] == 12

    def test_none_filters(self, populated_db: str) -> None:
        """Test None filters dict."""
        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=None)

        assert result["total"] == 12

    def test_empty_filters(self, populated_db: str) -> None:
        """Test empty filters dict."""
        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters={})

        assert result["total"] == 12

    def test_combined_filters(self, populated_db: str) -> None:
        """Test multiple filters combined."""
        filters = {
            "freq_min": "140",
            "freq_max": "150",
            "signal_min": "-90",
        }

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        # Only signals with freq 140-150 MHz and RSSI >= -90 dBm
        for signal in result["signals"]:
            assert 140_000_000 <= signal.frequency_bucket_hz <= 150_000_000
            assert signal.peak_rssi_dbm >= -90

    def test_filters_with_empty_strings(self, populated_db: str) -> None:
        """Test filters with empty string values are ignored."""
        filters = {
            "freq_min": "",
            "freq_max": "",
            "signal_min": "",
            "date_from": "",
            "date_to": "",
            "session_id": "",
        }

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        assert result["total"] == 12

    def test_filters_with_none_values(self, populated_db: str) -> None:
        """Test filters with None values are ignored."""
        filters = {
            "freq_min": None,
            "freq_max": None,
        }

        result = get_survey_signals_page(populated_db, page=1, per_page=50, filters=filters)

        assert result["total"] == 12

    def test_large_per_page(self, populated_db: str) -> None:
        """Test with large per_page value."""
        result = get_survey_signals_page(populated_db, page=1, per_page=1000)

        assert len(result["signals"]) == 12
        assert result["total_pages"] == 1

    def test_per_page_one(self, populated_db: str) -> None:
        """Test with per_page of 1."""
        result = get_survey_signals_page(populated_db, page=1, per_page=1)

        assert len(result["signals"]) == 1
        assert result["total_pages"] == 12


class TestSorting:
    """Tests for sorting functionality."""

    def test_sort_columns_constant(self) -> None:
        """Test SORT_COLUMNS constant has expected keys."""
        assert "last_seen" in SORT_COLUMNS
        assert "frequency" in SORT_COLUMNS
        assert "peak_rssi" in SORT_COLUMNS
        assert "hits" in SORT_COLUMNS
        assert "snr" in SORT_COLUMNS
        assert "session" in SORT_COLUMNS

    def test_default_sort(self) -> None:
        """Test default sort values."""
        assert DEFAULT_SORT == "last_seen"
        assert DEFAULT_ORDER == "desc"

    def test_sort_by_last_seen_desc(self, populated_db: str) -> None:
        """Test sorting by last_seen descending (default)."""
        result = get_survey_signals_page(populated_db, sort_by="last_seen", sort_order="desc")

        signals = result["signals"]
        for i in range(len(signals) - 1):
            assert signals[i].last_seen >= signals[i + 1].last_seen
        assert result["sort_by"] == "last_seen"
        assert result["sort_order"] == "desc"

    def test_sort_by_last_seen_asc(self, populated_db: str) -> None:
        """Test sorting by last_seen ascending."""
        result = get_survey_signals_page(populated_db, sort_by="last_seen", sort_order="asc")

        signals = result["signals"]
        for i in range(len(signals) - 1):
            assert signals[i].last_seen <= signals[i + 1].last_seen
        assert result["sort_order"] == "asc"

    def test_sort_by_frequency_asc(self, populated_db: str) -> None:
        """Test sorting by frequency ascending."""
        result = get_survey_signals_page(populated_db, sort_by="frequency", sort_order="asc")

        signals = result["signals"]
        for i in range(len(signals) - 1):
            assert signals[i].frequency_bucket_hz <= signals[i + 1].frequency_bucket_hz
        assert result["sort_by"] == "frequency"

    def test_sort_by_frequency_desc(self, populated_db: str) -> None:
        """Test sorting by frequency descending."""
        result = get_survey_signals_page(populated_db, sort_by="frequency", sort_order="desc")

        signals = result["signals"]
        for i in range(len(signals) - 1):
            assert signals[i].frequency_bucket_hz >= signals[i + 1].frequency_bucket_hz

    def test_sort_by_peak_rssi_desc(self, populated_db: str) -> None:
        """Test sorting by peak RSSI descending (strongest first)."""
        result = get_survey_signals_page(populated_db, sort_by="peak_rssi", sort_order="desc")

        signals = result["signals"]
        for i in range(len(signals) - 1):
            assert signals[i].peak_rssi_dbm >= signals[i + 1].peak_rssi_dbm
        assert result["sort_by"] == "peak_rssi"

    def test_sort_by_hits_desc(self, populated_db: str) -> None:
        """Test sorting by hit count descending."""
        result = get_survey_signals_page(populated_db, sort_by="hits", sort_order="desc")

        signals = result["signals"]
        for i in range(len(signals) - 1):
            assert signals[i].hit_count >= signals[i + 1].hit_count
        assert result["sort_by"] == "hits"

    def test_sort_by_snr_desc(self, populated_db: str) -> None:
        """Test sorting by SNR descending."""
        result = get_survey_signals_page(populated_db, sort_by="snr", sort_order="desc")

        signals = result["signals"]
        for i in range(len(signals) - 1):
            assert signals[i].snr_db >= signals[i + 1].snr_db
        assert result["sort_by"] == "snr"

    def test_invalid_sort_by_uses_default(self, populated_db: str) -> None:
        """Test invalid sort_by falls back to default."""
        result = get_survey_signals_page(populated_db, sort_by="invalid_column", sort_order="desc")

        assert result["sort_by"] == DEFAULT_SORT

    def test_invalid_sort_order_uses_default(self, populated_db: str) -> None:
        """Test invalid sort_order falls back to default."""
        result = get_survey_signals_page(populated_db, sort_by="frequency", sort_order="invalid")

        assert result["sort_order"] == DEFAULT_ORDER

    def test_sort_with_filters(self, populated_db: str) -> None:
        """Test sorting works with filters applied."""
        filters = {"session_id": "session1"}
        result = get_survey_signals_page(
            populated_db,
            filters=filters,
            sort_by="frequency",
            sort_order="asc",
        )

        assert result["total"] == 10
        signals = result["signals"]
        for i in range(len(signals) - 1):
            assert signals[i].frequency_bucket_hz <= signals[i + 1].frequency_bucket_hz

    def test_sort_with_pagination(self, populated_db: str) -> None:
        """Test sorting is consistent across pages."""
        result1 = get_survey_signals_page(
            populated_db, page=1, per_page=5, sort_by="frequency", sort_order="asc"
        )
        result2 = get_survey_signals_page(
            populated_db, page=2, per_page=5, sort_by="frequency", sort_order="asc"
        )

        # Last item of page 1 should be <= first item of page 2
        assert (
            result1["signals"][-1].frequency_bucket_hz <= result2["signals"][0].frequency_bucket_hz
        )
