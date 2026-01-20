"""
Quanshnoop - Web-based spectrum analyzer for Quansheng UV-K5(99) radio.

This package provides a Pyramid web application with Bokeh visualization
for real-time spectrum analysis and activity logging.
"""

from __future__ import annotations

import atexit
import logging
import subprocess
import sys
import time
from typing import TYPE_CHECKING, Any

from pyramid.config import Configurator

if TYPE_CHECKING:
    from wsgiref.types import WSGIApplication

logger = logging.getLogger(__name__)

# Global reference to Bokeh server process
_bokeh_process: "subprocess.Popen[Any] | None" = None


def _start_bokeh_server(  # pragma: no cover
    settings: dict[str, Any],
) -> "subprocess.Popen[Any] | None":
    """
    Start the Bokeh server as a subprocess.

    The Bokeh server's stdout/stderr is inherited from the parent process,
    so log output is visible in the terminal.

    Args:
        settings: Application settings dict

    Returns:
        Popen object for the Bokeh server process, or None if failed
    """
    global _bokeh_process

    if _bokeh_process is not None and _bokeh_process.poll() is None:
        logger.info("Bokeh server already running (PID %d)", _bokeh_process.pid)
        return _bokeh_process

    # Get configuration
    bokeh_port = settings.get("bokeh.port", "5006")
    radio_port = settings.get("radio.port", "/dev/ttyUSB0")
    pyramid_port = settings.get("pyramid.port", "6543")
    start_freq = float(settings.get("spectrum.min_frequency", 88_000_000)) / 1_000_000
    end_freq = float(settings.get("spectrum.max_frequency", 108_000_000)) / 1_000_000

    # Build command
    cmd = [
        sys.executable,
        "-m",
        "quanshnoop.bokeh_server",
        "--port",
        str(bokeh_port),
        "--radio",
        radio_port,
        "--allow-origin",
        f"localhost:{pyramid_port}",
        "--start-freq",
        str(start_freq),
        "--end-freq",
        str(end_freq),
    ]

    logger.info("Starting Bokeh server on port %s", bokeh_port)
    logger.debug("Bokeh command: %s", " ".join(cmd))

    try:
        # Inherit stdout/stderr so Bokeh logs are visible
        _bokeh_process = subprocess.Popen(cmd)

        # Give it a moment to start
        time.sleep(0.5)

        if _bokeh_process.poll() is not None:
            # Process exited immediately - something went wrong
            logger.error(
                "Bokeh server failed to start (exit code %d)",
                _bokeh_process.returncode,
            )
            _bokeh_process = None
            return None

        logger.info(
            "Bokeh server started (PID %d) - spectrum at http://localhost:%s/spectrum",
            _bokeh_process.pid,
            bokeh_port,
        )
        return _bokeh_process

    except Exception as e:
        logger.exception("Failed to start Bokeh server: %s", e)
        return None


def _stop_bokeh_server() -> None:  # pragma: no cover
    """Stop the Bokeh server subprocess."""
    global _bokeh_process

    if _bokeh_process is None:
        return

    if _bokeh_process.poll() is None:
        logger.info("Stopping Bokeh server (PID %d)", _bokeh_process.pid)
        _bokeh_process.terminate()
        try:
            _bokeh_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            logger.warning("Bokeh server did not terminate, killing...")
            _bokeh_process.kill()
            _bokeh_process.wait()

    # Close stdout pipe to avoid ResourceWarning
    if _bokeh_process.stdout is not None:
        _bokeh_process.stdout.close()

    _bokeh_process = None


def main(global_config: dict[str, Any], **settings: Any) -> "WSGIApplication":
    """
    Create and configure the Pyramid WSGI application.

    This is the main entry point for the Pyramid application, called by
    PasteDeploy (pserve) to create the WSGI application.

    Also starts the Bokeh server as a subprocess for real-time spectrum
    visualization.

    Args:
        global_config: Global configuration dict from PasteDeploy
        settings: Application-specific settings from the config file

    Returns:
        Configured Pyramid WSGI application
    """
    config = Configurator(settings=settings)

    # Include Jinja2 templating
    config.include("pyramid_jinja2")

    # Configure Jinja2 template search path
    config.add_jinja2_search_path("quanshnoop:templates")

    # Add static view for CSS/JS/images
    config.add_static_view("static", "quanshnoop:static", cache_max_age=3600)

    # Add routes
    config.add_route("home", "/")
    config.add_route("spectrum", "/spectrum")
    config.add_route("history", "/history")

    # Scan for @view_config decorators in views module
    config.scan("quanshnoop.views")

    # Start Bokeh server
    _start_bokeh_server(settings)

    # Register cleanup handler
    atexit.register(_stop_bokeh_server)

    return config.make_wsgi_app()
