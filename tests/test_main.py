"""
Tests for main entry point.

This test suite provides coverage of:
- Argument parsing
- Error handling for missing arguments
- Error handling for invalid config files
- Scan subcommand functionality
"""

from unittest.mock import MagicMock, patch

import pytest

from quanshnoop.cli import main


class TestMainServe:
    """Test serve subcommand."""

    def test_main_missing_subcommand(self) -> None:
        """Main with no subcommand should exit with error."""
        with pytest.raises(SystemExit) as exc_info:
            main(argv=["quanshnoop"])

        # argparse exits with code 2 for missing required arguments
        assert exc_info.value.code == 2

    def test_main_serve_missing_config(self) -> None:
        """Serve with no config file should exit with error."""
        with pytest.raises(SystemExit) as exc_info:
            main(argv=["quanshnoop", "serve"])

        assert exc_info.value.code == 2

    def test_main_serve_with_config(self) -> None:
        """Serve with config file should attempt to start server."""
        with (
            patch("pyramid.paster.get_app") as mock_get_app,
            patch("waitress.serve") as mock_serve,
            patch("pyramid.paster.setup_logging"),
            patch("quanshnoop._stop_bokeh_server"),
        ):
            # Mock the app
            mock_app = MagicMock()
            mock_get_app.return_value = mock_app

            # Call main
            result = main(argv=["quanshnoop", "serve", "development.ini"])

            # Should have tried to get app
            mock_get_app.assert_called_once_with("development.ini")

            # Should have tried to serve
            mock_serve.assert_called_once_with(mock_app, host="0.0.0.0", port=6543)

            # Should return 0 for success
            assert result == 0

    def test_main_serve_config_error(self, caplog: pytest.LogCaptureFixture) -> None:
        """Serve with invalid config should handle error."""
        with (
            patch("pyramid.paster.get_app") as mock_get_app,
            patch("pyramid.paster.setup_logging"),
            patch("quanshnoop._stop_bokeh_server"),
        ):
            # Mock get_app to raise an exception
            mock_get_app.side_effect = Exception("Config file not found")

            result = main(argv=["quanshnoop", "serve", "nonexistent.ini"])

            assert result == 1
            assert "Error starting application" in caplog.text
            assert "Config file not found" in caplog.text

    def test_main_serve_error(self, caplog: pytest.LogCaptureFixture) -> None:
        """Serve with serve error should handle error."""
        with (
            patch("pyramid.paster.get_app") as mock_get_app,
            patch("waitress.serve") as mock_serve,
            patch("pyramid.paster.setup_logging"),
            patch("quanshnoop._stop_bokeh_server"),
        ):
            # Mock the app
            mock_app = MagicMock()
            mock_get_app.return_value = mock_app

            # Mock serve to raise an exception
            mock_serve.side_effect = Exception("Port already in use")

            result = main(argv=["quanshnoop", "serve", "development.ini"])

            assert result == 1
            assert "Error starting application" in caplog.text
            assert "Port already in use" in caplog.text

    def test_main_serve_with_custom_host_port(self) -> None:
        """Serve with custom host and port should use them."""
        with (
            patch("pyramid.paster.get_app") as mock_get_app,
            patch("waitress.serve") as mock_serve,
            patch("pyramid.paster.setup_logging"),
            patch("quanshnoop._stop_bokeh_server"),
        ):
            mock_app = MagicMock()
            mock_get_app.return_value = mock_app

            result = main(
                argv=[
                    "quanshnoop",
                    "serve",
                    "development.ini",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8080",
                ]
            )

            mock_serve.assert_called_once_with(mock_app, host="127.0.0.1", port=8080)
            assert result == 0

    def test_main_serve_keyboard_interrupt(self) -> None:
        """Serve should handle KeyboardInterrupt gracefully."""
        with (
            patch("pyramid.paster.get_app") as mock_get_app,
            patch("waitress.serve") as mock_serve,
            patch("pyramid.paster.setup_logging"),
            patch("quanshnoop._stop_bokeh_server"),
        ):
            mock_app = MagicMock()
            mock_get_app.return_value = mock_app
            mock_serve.side_effect = KeyboardInterrupt

            result = main(argv=["quanshnoop", "serve", "development.ini"])

            assert result == 0


class TestMainScan:
    """Test scan subcommand."""

    def test_scan_default_args(self) -> None:
        """Scan with defaults should use /dev/ttyUSB0 and 10dB threshold."""
        with patch("quanshnoop.cli._run_band_scan") as mock_scan:
            mock_scan.return_value = []

            result = main(argv=["quanshnoop", "scan"])

            mock_scan.assert_called_once_with(
                port="/dev/ttyUSB0",
                threshold_db=10.0,
                step_hz=25000,
                verbose=True,
            )
            # Returns 1 when no signals found
            assert result == 1

    def test_scan_custom_args(self) -> None:
        """Scan with custom args should pass them through."""
        with patch("quanshnoop.cli._run_band_scan") as mock_scan:
            mock_scan.return_value = []

            result = main(
                argv=[
                    "quanshnoop",
                    "scan",
                    "--port",
                    "/dev/ttyACM0",
                    "--threshold",
                    "15",
                    "--step",
                    "12500",
                    "--quiet",
                ]
            )

            mock_scan.assert_called_once_with(
                port="/dev/ttyACM0",
                threshold_db=15.0,
                step_hz=12500,
                verbose=False,
            )
            assert result == 1

    def test_scan_signals_found(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Scan should return 0 and print summary when signals found."""
        with patch("quanshnoop.cli._run_band_scan") as mock_scan:
            mock_scan.return_value = [
                ("FM Broadcast", 98_500_000, -85.0, 15.0),
                ("VHF High", 146_520_000, -90.0, 12.0),
            ]

            result = main(argv=["quanshnoop", "scan", "--quiet"])

            assert result == 0

            captured = capsys.readouterr()
            assert "Found 2 signal(s)" in captured.out
            assert "FM Broadcast" in captured.out
            assert "98.50000 MHz" in captured.out
            assert "VHF High" in captured.out
            assert "146.52000 MHz" in captured.out

    def test_scan_keyboard_interrupt(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Scan should handle KeyboardInterrupt gracefully."""
        with patch("quanshnoop.cli._run_band_scan") as mock_scan:
            mock_scan.side_effect = KeyboardInterrupt

            result = main(argv=["quanshnoop", "scan"])

            assert result == 130
            captured = capsys.readouterr()
            assert "Scan interrupted" in captured.out

    def test_scan_error(self, caplog: pytest.LogCaptureFixture) -> None:
        """Scan should handle errors gracefully."""
        with patch("quanshnoop.cli._run_band_scan") as mock_scan:
            mock_scan.side_effect = Exception("Connection failed")

            result = main(argv=["quanshnoop", "scan"])

            assert result == 1
            assert "Scan failed" in caplog.text
            assert "Connection failed" in caplog.text
