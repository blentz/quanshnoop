"""
Entry point for the Quanshnoop application.

This module provides the main() function that is called when running
the application via the command-line script.

Usage:
    quanshnoop serve development.ini
    quanshnoop serve production.ini --port 8080
    quanshnoop scan --threshold 10 --port /dev/ttyUSB0

The `serve` command starts both:
    - Pyramid web server (Waitress)
    - Bokeh server for real-time spectrum visualization

The `scan` command performs a headless frequency sweep across all bands,
reporting signals above the specified threshold.

Both servers are managed together and shut down gracefully on Ctrl+C.
"""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from typing import TYPE_CHECKING

import serial

from quanshnoop.analyzer.peak_detector import PeakDetector
from quanshnoop.radio.bands import BANDS
from quanshnoop.radio.commands import CMD_SCAN_REPLY, parse_spectrum_response
from quanshnoop.radio.constants import rssi_to_dbm
from quanshnoop.radio.protocol import PacketParser
from quanshnoop.radio.scan import calculate_scan_params, send_scan_command

if TYPE_CHECKING:
    from types import FrameType

# Configure logging before importing our modules
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-5.5s [%(name)s:%(lineno)s] %(message)s",
)
logger = logging.getLogger(__name__)

# Flag to track if we're shutting down
_shutting_down = False


def _signal_handler(signum: int, frame: FrameType | None) -> None:
    """Handle SIGINT/SIGTERM for graceful shutdown."""
    global _shutting_down

    if _shutting_down:
        # Second signal - force exit
        logger.warning("Forced shutdown requested")
        sys.exit(1)

    _shutting_down = True
    sig_name = signal.Signals(signum).name
    logger.info("Received %s, shutting down...", sig_name)

    # Import here to avoid circular imports
    from quanshnoop import _stop_bokeh_server

    _stop_bokeh_server()

    # Raise KeyboardInterrupt to stop Waitress
    raise KeyboardInterrupt


def _cmd_serve(args: argparse.Namespace) -> int:
    """
    Run the serve subcommand - start web UI.

    Args:
        args: Parsed command-line arguments

    Returns:
        Exit code (0 for success, non-zero for error)
    """
    from pyramid.paster import get_app, setup_logging
    from waitress import serve

    # Set up logging from config file
    try:
        setup_logging(args.config_uri)
    except Exception:
        # Config might not have logging section, use defaults
        pass

    # Install signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    try:
        logger.info("=" * 60)
        logger.info("Starting Quanshnoop")
        logger.info("=" * 60)

        # Load Pyramid application (this also starts Bokeh server)
        logger.info("Loading configuration from %s", args.config_uri)

        # Temporarily disable Bokeh autostart if --no-bokeh
        if args.no_bokeh:
            import quanshnoop

            # Monkey-patch to disable Bokeh startup
            quanshnoop._start_bokeh_server = lambda s: None  # type: ignore

        app = get_app(args.config_uri)

        logger.info("Pyramid server starting on http://%s:%d", args.host, args.port)
        logger.info("Press Ctrl+C to stop")
        logger.info("-" * 60)

        # Start Waitress (blocking)
        serve(app, host=args.host, port=args.port)

        return 0

    except KeyboardInterrupt:
        logger.info("Shutdown complete")
        return 0

    except Exception as e:
        logger.exception("Error starting application: %s", e)
        return 1

    finally:
        # Ensure Bokeh server is stopped
        from quanshnoop import _stop_bokeh_server

        _stop_bokeh_server()


def _run_band_scan(
    port: str,
    threshold_db: float,
    step_hz: int,
    verbose: bool,
) -> list[tuple[str, int, float, float]]:
    """
    Scan all bands and find signals above threshold.

    Uses synchronous serial communication with the streaming protocol.
    The radio sends multiple CMD_SCAN_REPLY packets per sweep, where
    sync=0 indicates the start of a new sweep.

    Args:
        port: Serial port device path
        threshold_db: dB above noise floor to consider a signal
        step_hz: Frequency step size in Hz
        verbose: Print progress messages

    Returns:
        List of (band_name, frequency_hz, rssi_dbm, snr_db) tuples
    """
    signals_found: list[tuple[str, int, float, float]] = []
    detector = PeakDetector(threshold_db=threshold_db)

    # Open serial port
    try:
        ser = serial.Serial(port, baudrate=38400, timeout=0.1)
    except serial.SerialException as e:
        logger.error("Failed to open serial port %s: %s", port, e)
        raise

    # Skip CRC validation - radio firmware sends placeholder CRC
    parser = PacketParser(validate_crc=False)

    try:
        for band in BANDS:
            if verbose:
                print(
                    f"Scanning {band.name} "
                    f"({band.start_hz / 1e6:.3f} - {band.end_hz / 1e6:.3f} MHz)..."
                )

            # Calculate how many scans needed to cover the band
            # Radio can do ~2 MHz per scan (81 steps * 25kHz)
            band_width_hz = band.end_hz - band.start_hz
            scan_width_hz = 81 * step_hz
            num_scans = max(1, (band_width_hz + scan_width_hz - 1) // scan_width_hz)

            for scan_idx in range(num_scans):
                # Calculate scan range for this chunk
                chunk_start = band.start_hz + scan_idx * scan_width_hz
                chunk_end = min(chunk_start + scan_width_hz, band.end_hz)

                # Calculate scan parameters and send command
                params = calculate_scan_params(
                    center_hz=(chunk_start + chunk_end) // 2,
                    span_hz=chunk_end - chunk_start,
                    step_hz=step_hz,
                )
                send_scan_command(ser, params)

                # Collect RSSI data from streaming packets
                # The radio sends CMD_SCAN_REPLY packets with:
                #   - sync=0: Start of new sweep (complete if all steps fit in one packet)
                #   - sync>0: Continuation of current sweep
                # For our scan width (81 steps), we typically get everything in one packet
                rssi_buffer: list[int] = []
                start_time = time.monotonic()
                timeout_seconds = 2.0

                while time.monotonic() - start_time < timeout_seconds:
                    # Read available data
                    data = ser.read(1024)
                    if not data:
                        continue

                    # Parse packets
                    packets = parser.feed(data)
                    for cmd, payload in packets:
                        if cmd != CMD_SCAN_REPLY:
                            continue

                        rssi_values = parse_spectrum_response(payload)
                        if not rssi_values:
                            continue

                        # Get sync counter (byte 1)
                        sync = payload[1] if len(payload) >= 2 else 0

                        if sync == 0:
                            # Start of sweep - use these values
                            # For 81-step scans, this is typically all the data
                            rssi_buffer = rssi_values[:]
                            # Got a complete sweep, move to next scan
                            break
                        else:
                            # Continuation packet - extend buffer
                            rssi_buffer.extend(rssi_values)
                    else:
                        # Inner loop didn't break, continue outer loop
                        continue
                    # Inner loop broke, break outer loop too
                    break

                if not rssi_buffer:
                    logger.warning(
                        "Scan timeout at %.3f MHz, no data received",
                        (chunk_start + chunk_end) / 2e6,
                    )
                    continue

                # Convert RSSI to dBm using centralized conversion
                dbm_values = [rssi_to_dbm(r) for r in rssi_buffer]

                # Generate frequency axis
                # Use linspace-style calculation to properly map RSSI values to frequencies
                num_points = len(rssi_buffer)
                if num_points <= 1:
                    # Edge case: single point maps to the center of the range
                    frequencies = [(chunk_start + chunk_end) // 2] if num_points == 1 else []
                else:
                    # Map indices 0..n-1 to chunk_start..chunk_end inclusive
                    frequencies = [
                        chunk_start + i * (chunk_end - chunk_start) // (num_points - 1)
                        for i in range(num_points)
                    ]

                # Detect peaks
                peaks = detector.detect(frequencies, dbm_values)

                for peak in peaks:
                    signals_found.append(
                        (
                            band.name,
                            peak.frequency_hz,
                            peak.rssi_dbm,
                            peak.snr_db,
                        )
                    )

                    if verbose:
                        freq_mhz = peak.frequency_hz / 1e6
                        print(
                            f"  SIGNAL: {freq_mhz:.5f} MHz | "
                            f"RSSI: {peak.rssi_dbm:.1f} dBm | "
                            f"SNR: {peak.snr_db:.1f} dB"
                        )

    finally:
        ser.close()

    return signals_found


def _cmd_scan(args: argparse.Namespace) -> int:
    """
    Run the scan subcommand - headless frequency sweep.

    Args:
        args: Parsed command-line arguments

    Returns:
        Exit code (0 for success, non-zero for error)
    """
    print("=" * 60)
    print("Quanshnoop Band Scanner")
    print("=" * 60)
    print(f"Serial port: {args.serial_port}")
    print(f"Threshold: {args.threshold} dB above noise floor")
    print(f"Step size: {args.step / 1000:.2f} kHz")
    print("-" * 60)

    try:
        signals = _run_band_scan(
            port=args.serial_port,
            threshold_db=args.threshold,
            step_hz=args.step,
            verbose=not args.quiet,
        )

        print("-" * 60)
        print(f"Scan complete. Found {len(signals)} signal(s) above {args.threshold} dB threshold.")

        if signals:
            print("\nSummary:")
            print("-" * 60)
            for band_name, freq_hz, rssi_dbm, snr_db in signals:
                freq_mhz = freq_hz / 1e6
                print(
                    f"  [{band_name:12s}] {freq_mhz:10.5f} MHz | {rssi_dbm:6.1f} dBm | SNR {snr_db:5.1f} dB"
                )

        return 0 if signals else 1  # Return 1 if no signals found (useful for scripting)

    except KeyboardInterrupt:
        print("\nScan interrupted by user")
        return 130

    except Exception as e:
        logger.exception("Scan failed: %s", e)
        return 1


def main(argv: list[str] | None = None) -> int:
    """
    Main entry point for the quanshnoop command.

    Args:
        argv: Command-line arguments (default: sys.argv)

    Returns:
        Exit code (0 for success, non-zero for error)
    """
    if argv is None:
        argv = sys.argv

    parser = argparse.ArgumentParser(
        description="Quanshnoop - UV-K5 Spectrum Analyzer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    subparsers = parser.add_subparsers(
        title="commands",
        description="Available commands",
        dest="command",
        required=True,
    )

    # --- serve subcommand ---
    serve_parser = subparsers.add_parser(
        "serve",
        help="Start the web UI server",
        description="Start Pyramid and Bokeh servers for web-based spectrum analysis.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    quanshnoop serve development.ini
    quanshnoop serve development.ini --host 0.0.0.0 --port 8080
        """,
    )
    serve_parser.add_argument(
        "config_uri",
        help="Path to configuration file (e.g., development.ini)",
    )
    serve_parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Host to bind to (default: 0.0.0.0)",
    )
    serve_parser.add_argument(
        "--port",
        type=int,
        default=6543,
        help="Port to listen on (default: 6543)",
    )
    serve_parser.add_argument(
        "--no-bokeh",
        action="store_true",
        help="Don't start the Bokeh server (for development)",
    )
    serve_parser.set_defaults(func=_cmd_serve)

    # --- scan subcommand ---
    scan_parser = subparsers.add_parser(
        "scan",
        help="Scan all bands for active signals",
        description="Perform a headless frequency sweep across all bands and report signals.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    quanshnoop scan
    quanshnoop scan --threshold 15 --port /dev/ttyUSB1
    quanshnoop scan --step 12500 --quiet
        """,
    )
    scan_parser.add_argument(
        "-p",
        "--port",
        dest="serial_port",
        default="/dev/ttyUSB0",
        help="Serial port device path (default: /dev/ttyUSB0)",
    )
    scan_parser.add_argument(
        "-t",
        "--threshold",
        type=float,
        default=10.0,
        help="dB above noise floor to consider a signal (default: 10.0)",
    )
    scan_parser.add_argument(
        "-s",
        "--step",
        type=int,
        default=25000,
        help="Frequency step size in Hz (default: 25000)",
    )
    scan_parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Only show final summary, not per-band progress",
    )
    scan_parser.set_defaults(func=_cmd_scan)

    args = parser.parse_args(argv[1:])
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
