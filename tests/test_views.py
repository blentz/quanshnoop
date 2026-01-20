"""
Tests for Pyramid views.

Tests cover home, spectrum, and history view functions.
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from pyramid import testing
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from quanshnoop.models import Base
from quanshnoop.models.survey import SurveySignal
from quanshnoop.views import history_view, home_view, spectrum_view


@pytest.fixture
def mock_request() -> testing.DummyRequest:
    """Create a mock Pyramid request with settings."""
    request = testing.DummyRequest()
    request.registry = MagicMock()
    request.registry.settings = {
        "radio.port": "/dev/ttyUSB0",
        "spectrum.min_frequency": "88000000",
        "spectrum.max_frequency": "108000000",
        "spectrum.step_size": "25000",
        "sqlalchemy.url": "sqlite:///:memory:",
    }
    request.params = {}
    return request


@pytest.fixture
def populated_db_url(tmp_path: Any) -> str:
    """Create a populated database and return its URL."""
    db_path = tmp_path / "test_views.db"
    db_url = f"sqlite:///{db_path}"

    engine = create_engine(db_url)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        base_time = datetime(2026, 1, 15, 12, 0, 0, tzinfo=UTC)
        for i in range(25):
            signal = SurveySignal(
                survey_session_id="test-session",
                frequency_bucket_hz=146_520_000 + i * 25_000,
                bucket_size_hz=25_000,
                peak_frequency_hz=146_520_000 + i * 25_000,
                peak_rssi_dbm=-85.0 - i,
                last_rssi_dbm=-85.0 - i,
                noise_floor_dbm=-120.0,
                snr_db=35.0,
                hit_count=1,
                first_seen=base_time - timedelta(hours=i),
                last_seen=base_time - timedelta(hours=i),
            )
            session.add(signal)
        session.commit()

    engine.dispose()
    return db_url


class TestHomeView:
    """Tests for home_view function."""

    def test_home_view_returns_dict(self, mock_request: testing.DummyRequest) -> None:
        """Test home view returns empty dict."""
        result = home_view(mock_request)

        assert isinstance(result, dict)
        assert result == {}

    def test_home_view_no_side_effects(self, mock_request: testing.DummyRequest) -> None:
        """Test home view has no side effects."""
        # Call multiple times
        result1 = home_view(mock_request)
        result2 = home_view(mock_request)

        assert result1 == result2


class TestSpectrumView:
    """Tests for spectrum_view function."""

    def test_spectrum_view_radio_disconnected(self, mock_request: testing.DummyRequest) -> None:
        """Test spectrum view when radio is disconnected."""
        with patch("quanshnoop.views.check_radio_connection", return_value=False):
            result = spectrum_view(mock_request)

        assert result["radio_connected"] is False
        assert result["radio_port"] == "/dev/ttyUSB0"
        assert result["start_mhz"] == 88.0
        assert result["end_mhz"] == 108.0

    def test_spectrum_view_radio_connected(self, mock_request: testing.DummyRequest) -> None:
        """Test spectrum view when radio is connected."""
        with patch("quanshnoop.views.check_radio_connection", return_value=True):
            result = spectrum_view(mock_request)

        assert result["radio_connected"] is True

    def test_spectrum_view_custom_frequency_range(self, mock_request: testing.DummyRequest) -> None:
        """Test spectrum view with custom frequency range."""
        mock_request.registry.settings["spectrum.min_frequency"] = "144000000"
        mock_request.registry.settings["spectrum.max_frequency"] = "148000000"

        with patch("quanshnoop.views.check_radio_connection", return_value=False):
            result = spectrum_view(mock_request)

        assert result["start_mhz"] == 144.0
        assert result["end_mhz"] == 148.0

    def test_spectrum_view_step_khz(self, mock_request: testing.DummyRequest) -> None:
        """Test spectrum view includes step size in kHz."""
        mock_request.registry.settings["spectrum.step_size"] = "12500"

        with patch("quanshnoop.views.check_radio_connection", return_value=False):
            result = spectrum_view(mock_request)

        assert result["step_khz"] == 12.5

    def test_spectrum_view_bokeh_server_url(self, mock_request: testing.DummyRequest) -> None:
        """Test spectrum view includes bokeh server URL."""
        with patch("quanshnoop.views.check_radio_connection", return_value=True):
            result = spectrum_view(mock_request)

        assert "bokeh_server_url" in result
        assert "localhost" in result["bokeh_server_url"]
        assert "5006" in result["bokeh_server_url"]

    def test_spectrum_view_default_port(self, mock_request: testing.DummyRequest) -> None:
        """Test spectrum view uses default port when not configured."""
        del mock_request.registry.settings["radio.port"]

        with patch("quanshnoop.views.check_radio_connection", return_value=False):
            result = spectrum_view(mock_request)

        assert result["radio_port"] == "/dev/ttyUSB0"


class TestHistoryView:
    """Tests for history_view function."""

    def test_history_view_empty_database(self, mock_request: testing.DummyRequest) -> None:
        """Test history view with empty database."""
        result = history_view(mock_request)

        assert result["signals"] == []
        assert result["total_records"] == 0
        assert result["current_page"] == 1
        assert result["total_pages"] == 1

    def test_history_view_with_data(
        self, mock_request: testing.DummyRequest, populated_db_url: str
    ) -> None:
        """Test history view with populated database."""
        mock_request.registry.settings["sqlalchemy.url"] = populated_db_url

        result = history_view(mock_request)

        assert result["total_records"] == 25
        assert len(result["signals"]) == 25  # Default per_page is 50

    def test_history_view_pagination(
        self, mock_request: testing.DummyRequest, populated_db_url: str
    ) -> None:
        """Test history view pagination."""
        mock_request.registry.settings["sqlalchemy.url"] = populated_db_url
        mock_request.params["page"] = "2"

        result = history_view(mock_request)

        assert result["current_page"] == 2

    def test_history_view_invalid_page(self, mock_request: testing.DummyRequest) -> None:
        """Test history view with invalid page parameter."""
        mock_request.params["page"] = "not_a_number"

        result = history_view(mock_request)

        assert result["current_page"] == 1

    def test_history_view_negative_page(self, mock_request: testing.DummyRequest) -> None:
        """Test history view with negative page parameter."""
        mock_request.params["page"] = "-5"

        result = history_view(mock_request)

        assert result["current_page"] == 1

    def test_history_view_zero_page(self, mock_request: testing.DummyRequest) -> None:
        """Test history view with zero page parameter."""
        mock_request.params["page"] = "0"

        result = history_view(mock_request)

        assert result["current_page"] == 1

    def test_history_view_filters_in_context(self, mock_request: testing.DummyRequest) -> None:
        """Test history view includes filter values in context."""
        mock_request.params["freq_min"] = "144"
        mock_request.params["freq_max"] = "148"
        mock_request.params["signal_min"] = "-90"
        mock_request.params["date_from"] = "2026-01-01"
        mock_request.params["date_to"] = "2026-01-31"

        result = history_view(mock_request)

        assert result["filter_freq_min"] == "144"
        assert result["filter_freq_max"] == "148"
        assert result["filter_signal_min"] == "-90"
        assert result["filter_date_from"] == "2026-01-01"
        assert result["filter_date_to"] == "2026-01-31"

    def test_history_view_per_page(self, mock_request: testing.DummyRequest) -> None:
        """Test history view includes per_page in context."""
        result = history_view(mock_request)

        assert result["per_page"] == 50

    def test_history_view_bokeh_placeholders(self, mock_request: testing.DummyRequest) -> None:
        """Test history view includes bokeh placeholders."""
        result = history_view(mock_request)

        assert "bokeh_script" in result
        assert "bokeh_div" in result

    def test_history_view_default_db_url(self, mock_request: testing.DummyRequest) -> None:
        """Test history view uses default db URL when not configured."""
        del mock_request.registry.settings["sqlalchemy.url"]

        # This will create a file-based db, but we just verify it doesn't crash
        result = history_view(mock_request)

        assert "signals" in result

    def test_history_view_filters_applied(
        self, mock_request: testing.DummyRequest, populated_db_url: str
    ) -> None:
        """Test history view applies filters correctly."""
        mock_request.registry.settings["sqlalchemy.url"] = populated_db_url
        mock_request.params["freq_min"] = "146.5"  # Only includes exact frequency

        result = history_view(mock_request)

        # Should include all 25 signals (all >= 146.5 MHz)
        assert result["total_records"] == 25

    def test_history_view_invalid_sort_by(self, mock_request: testing.DummyRequest) -> None:
        """Test history view with invalid sort_by falls back to default."""
        mock_request.params["sort_by"] = "invalid_column"

        result = history_view(mock_request)

        # Should fallback to default sort (last_seen)
        assert result["sort_by"] == "last_seen"

    def test_history_view_invalid_sort_order(self, mock_request: testing.DummyRequest) -> None:
        """Test history view with invalid sort_order falls back to default."""
        mock_request.params["sort_order"] = "invalid_order"

        result = history_view(mock_request)

        # Should fallback to default order (desc)
        assert result["sort_order"] == "desc"


class TestSpectrumViewBokehConnection:
    """Tests for Bokeh server connection handling in spectrum_view."""

    def test_spectrum_view_bokeh_connection_error(self, mock_request: testing.DummyRequest) -> None:
        """Test spectrum view when Bokeh server connection fails."""
        with (
            patch("quanshnoop.views.check_radio_connection", return_value=True),
            patch(
                "quanshnoop.views.server_document",
                side_effect=Exception("Connection refused"),
            ),
        ):
            result = spectrum_view(mock_request)

        # Should have radio connected but bokeh script should be None
        assert result["radio_connected"] is True
        assert result["bokeh_script"] is None
