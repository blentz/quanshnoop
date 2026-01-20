"""
Tests for Pyramid application factory.

Tests cover the main() function that creates and configures the WSGI application.
"""

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from pyramid import testing


class TestAppFactory:
    """Tests for the Pyramid application factory."""

    def test_main_returns_wsgi_app(self) -> None:
        """Test main() returns a WSGI application."""
        from quanshnoop import main

        app = main({}, **{"sqlalchemy.url": "sqlite:///:memory:"})

        # WSGI apps are callable with environ and start_response
        assert callable(app)

    def test_main_with_empty_settings(self) -> None:
        """Test main() works with empty settings."""
        from quanshnoop import main

        app = main({})

        assert callable(app)

    def test_main_with_custom_settings(self) -> None:
        """Test main() accepts custom settings."""
        from quanshnoop import main

        settings = {
            "pyramid.reload_templates": "true",
            "radio.port": "/dev/ttyACM0",
            "spectrum.min_frequency": "144000000",
        }

        app = main({}, **settings)

        assert callable(app)

    def test_routes_configured(self) -> None:
        """Test that routes are properly configured."""
        from quanshnoop import main

        # Create the app
        app = main({})

        # Use WebTest to check routes
        from webtest import TestApp

        testapp = TestApp(app)

        # Home route should work
        response = testapp.get("/", status=200)
        assert response.status_int == 200

    def test_home_route(self) -> None:
        """Test home route returns 200."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({})
        testapp = TestApp(app)

        response = testapp.get("/")

        assert response.status_int == 200

    def test_spectrum_route(self) -> None:
        """Test spectrum route returns 200."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({})
        testapp = TestApp(app)

        response = testapp.get("/spectrum")

        assert response.status_int == 200

    def test_history_route(self) -> None:
        """Test history route returns 200."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({}, **{"sqlalchemy.url": "sqlite:///:memory:"})
        testapp = TestApp(app)

        response = testapp.get("/history")

        assert response.status_int == 200

    def test_static_route(self) -> None:
        """Test static route is configured."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({})
        testapp = TestApp(app)

        # Static files should return 404 if file doesn't exist, not route error
        response = testapp.get("/static/css/style.css", status=200)
        assert response.status_int == 200

    def test_nonexistent_route_404(self) -> None:
        """Test non-existent route returns 404."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({})
        testapp = TestApp(app)

        response = testapp.get("/nonexistent", status=404)

        assert response.status_int == 404

    def test_jinja2_included(self) -> None:
        """Test Jinja2 templating is included."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({})
        testapp = TestApp(app)

        # Home view uses jinja2 template
        response = testapp.get("/")

        # Should render HTML, not raw dict
        assert "Quanshnoop" in response.text

    def test_home_page_content(self) -> None:
        """Test home page contains expected content."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({})
        testapp = TestApp(app)

        response = testapp.get("/")

        assert "Spectrum Analyzer" in response.text
        assert "Activity History" in response.text

    def test_spectrum_page_content(self) -> None:
        """Test spectrum page contains expected content."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({})
        testapp = TestApp(app)

        response = testapp.get("/spectrum")

        assert "Spectrum Analyzer" in response.text
        # Radio should be disconnected in test env
        assert "Radio Not Connected" in response.text or "Connected" in response.text

    def test_history_page_content(self) -> None:
        """Test history page contains expected content."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({}, **{"sqlalchemy.url": "sqlite:///:memory:"})
        testapp = TestApp(app)

        response = testapp.get("/history")

        assert "Survey History" in response.text
        assert "Filters" in response.text

    def test_history_pagination_params(self) -> None:
        """Test history page accepts pagination params."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({}, **{"sqlalchemy.url": "sqlite:///:memory:"})
        testapp = TestApp(app)

        response = testapp.get("/history?page=2")

        assert response.status_int == 200

    def test_history_filter_params(self) -> None:
        """Test history page accepts filter params."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({}, **{"sqlalchemy.url": "sqlite:///:memory:"})
        testapp = TestApp(app)

        response = testapp.get("/history?freq_min=144&freq_max=148&signal_min=-90")

        assert response.status_int == 200

    def test_css_loads(self) -> None:
        """Test CSS file loads correctly."""
        from quanshnoop import main
        from webtest import TestApp

        app = main({})
        testapp = TestApp(app)

        response = testapp.get("/static/css/style.css")

        assert response.status_int == 200
        assert "text/css" in response.content_type
