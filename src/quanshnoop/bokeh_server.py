#!/usr/bin/env python
"""
Standalone Bokeh server for spectrum analyzer.

Run this alongside the Pyramid web server to provide real-time
spectrum visualization.

Usage:
    python -m quanshnoop.bokeh_server [--port 5006] [--radio /dev/ttyUSB0]
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from functools import partial

from bokeh.server.server import Server
from tornado.ioloop import IOLoop

from quanshnoop.views.bokeh_app import create_spectrum_app

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(levelname)-5.5s [%(name)s:%(lineno)s] %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> int:
    """Run the Bokeh server."""
    parser = argparse.ArgumentParser(description="Quanshnoop Bokeh Spectrum Server")
    parser.add_argument(
        "--port",
        type=int,
        default=5006,
        help="Port to run Bokeh server on (default: 5006)",
    )
    parser.add_argument(
        "--radio",
        type=str,
        default="/dev/ttyUSB0",
        help="Serial port for radio connection (default: /dev/ttyUSB0)",
    )
    parser.add_argument(
        "--allow-origin",
        type=str,
        default="localhost:6543",
        help="Allowed WebSocket origin (default: localhost:6543)",
    )
    parser.add_argument(
        "--start-freq",
        type=float,
        default=88.0,
        help="Start frequency in MHz (default: 88.0)",
    )
    parser.add_argument(
        "--end-freq",
        type=float,
        default=108.0,
        help="End frequency in MHz (default: 108.0)",
    )
    parser.add_argument(
        "--database",
        type=str,
        default="sqlite:///quanshnoop.db",
        help="SQLAlchemy database URL (default: sqlite:///quanshnoop.db)",
    )
    args = parser.parse_args()

    # Create the spectrum app
    app = create_spectrum_app(
        port=args.radio,
        start_hz=int(args.start_freq * 1_000_000),
        end_hz=int(args.end_freq * 1_000_000),
        database_url=args.database,
    )

    # Configure allowed origins for WebSocket connections
    origins = [args.allow_origin, f"localhost:{args.port}", f"127.0.0.1:{args.port}"]

    # Create Bokeh server
    server = Server(
        {"/spectrum": app},
        port=args.port,
        allow_websocket_origin=origins,
    )

    server.start()

    logger.info(f"Bokeh server running on http://localhost:{args.port}/spectrum")
    logger.info(f"Radio port: {args.radio}")
    logger.info(f"Allowed origins: {origins}")
    logger.info("Press Ctrl+C to stop")

    try:
        server.io_loop.start()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        server.stop()

    return 0


if __name__ == "__main__":
    sys.exit(main())
