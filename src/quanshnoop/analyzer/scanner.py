"""
Async spectrum scanner for UV-K5 radio.

This module provides the SpectrumScanner class which performs frequency sweeps
across configurable ranges and emits spectrum data via async generators.

The scanner can operate in two modes:
- Single scan: perform one complete frequency sweep
- Continuous scan: repeatedly scan until stopped

Features:
- Async iterator for continuous scanning
- Runtime parameter configuration
- Graceful shutdown mechanism
- Error handling and recovery
- Statistics tracking (scans/second, error count)

Example:
    >>> async with RadioConnection("/dev/ttyUSB0") as conn:
    ...     scanner = SpectrumScanner(conn, 88_000_000, 108_000_000)
    ...     # Single scan
    ...     data = await scanner.scan_once()
    ...     print(f"Scanned {len(data.rssi_values)} frequencies")
    ...
    ...     # Continuous scanning
    ...     async for data in scanner.scan_continuous():
    ...         print(f"Scan at {data.timestamp}")
    ...         if some_condition:
    ...             await scanner.stop()

Thread Safety:
    This class is NOT thread-safe. It should be used within a single asyncio
    task. The scanner maintains internal state that could be corrupted by
    concurrent access.
"""

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from datetime import datetime

from quanshnoop.radio.commands import (
    CMD_SCAN_REPLY,
    SpectrumData,
    build_spectrum_scan,
    parse_spectrum_response,
)
from quanshnoop.radio.connection import RadioConnection

logger = logging.getLogger(__name__)


class ScannerError(Exception):
    """Base exception for scanner errors."""


class ScannerNotConnectedError(ScannerError):
    """Raised when scanner operation attempted without connection."""


class SpectrumScanner:
    """
    Async spectrum scanner for UV-K5 radio.

    Performs frequency sweeps using the radio's spectrum scan command and
    provides both single-scan and continuous-scan interfaces.

    Attributes:
        connection: RadioConnection instance for communication
        start_hz: Starting frequency in Hz
        end_hz: Ending frequency in Hz
        step_hz: Step size in Hz
        is_scanning: Whether continuous scan is active
        scan_count: Total number of successful scans performed
        error_count: Total number of scan errors encountered
        scan_rate: Recent scan rate in scans/second (updated during continuous scan)

    Example:
        >>> async with RadioConnection() as conn:
        ...     scanner = SpectrumScanner(
        ...         connection=conn,
        ...         start_hz=144_000_000,
        ...         end_hz=146_000_000,
        ...         step_hz=25_000,
        ...     )
        ...
        ...     # Single scan
        ...     data = await scanner.scan_once()
        ...     print(f"Found {len(data.rssi_values)} measurements")
        ...
        ...     # Continuous scan
        ...     async for data in scanner.scan_continuous():
        ...         print(f"Scan {scanner.scan_count}: rate={scanner.scan_rate:.1f}/s")
        ...         if scanner.scan_count >= 10:
        ...             await scanner.stop()
    """

    def __init__(
        self,
        connection: RadioConnection,
        start_hz: int = 88_000_000,
        end_hz: int = 108_000_000,
        step_hz: int = 25_000,
    ) -> None:
        """
        Initialize spectrum scanner.

        Args:
            connection: RadioConnection instance for communication with radio
            start_hz: Starting frequency in Hz (default: 88 MHz, FM broadcast start)
            end_hz: Ending frequency in Hz (default: 108 MHz, FM broadcast end)
            step_hz: Step size in Hz (default: 25 kHz, typical FM channel spacing)

        Raises:
            ValueError: If scan parameters are invalid (validated by build_spectrum_scan)

        Example:
            >>> conn = RadioConnection("/dev/ttyUSB0")
            >>> await conn.connect()
            >>> scanner = SpectrumScanner(conn, 144_000_000, 146_000_000)
            >>> # Use scanner...
            >>> await conn.disconnect()
        """
        self.connection = connection
        self._start_hz = start_hz
        self._end_hz = end_hz
        self._step_hz = step_hz

        # State tracking
        self._is_scanning = False
        self._stop_requested = False
        self._scan_count = 0
        self._error_count = 0
        self._scan_rate = 0.0

        # Validate parameters by attempting to build command
        # This will raise ValueError if parameters are invalid
        build_spectrum_scan(start_hz, end_hz, step_hz)

        logger.info(
            "SpectrumScanner initialized: %d Hz - %d Hz, step %d Hz",
            start_hz,
            end_hz,
            step_hz,
        )

    @property
    def start_hz(self) -> int:
        """Get current starting frequency in Hz."""
        return self._start_hz

    @property
    def end_hz(self) -> int:
        """Get current ending frequency in Hz."""
        return self._end_hz

    @property
    def step_hz(self) -> int:
        """Get current step size in Hz."""
        return self._step_hz

    @property
    def is_scanning(self) -> bool:
        """
        Check if continuous scan is active.

        Returns:
            True if scan_continuous() is running, False otherwise
        """
        return self._is_scanning

    @property
    def scan_count(self) -> int:
        """
        Get total number of successful scans performed.

        Returns:
            Number of successful scans since scanner creation
        """
        return self._scan_count

    @property
    def error_count(self) -> int:
        """
        Get total number of scan errors encountered.

        Returns:
            Number of scan errors since scanner creation
        """
        return self._error_count

    @property
    def scan_rate(self) -> float:
        """
        Get recent scan rate in scans per second.

        This value is calculated during continuous scanning based on a rolling
        window of recent scans. Returns 0.0 when not scanning.

        Returns:
            Scans per second (0.0 if not currently scanning)
        """
        return self._scan_rate

    def configure(
        self,
        start_hz: int | None = None,
        end_hz: int | None = None,
        step_hz: int | None = None,
    ) -> None:
        """
        Update scan parameters.

        Parameters can be changed while scanning - the new values will be used
        for the next scan iteration. All parameters are optional; only provided
        values will be updated.

        Args:
            start_hz: New starting frequency in Hz (default: keep current)
            end_hz: New ending frequency in Hz (default: keep current)
            step_hz: New step size in Hz (default: keep current)

        Raises:
            ValueError: If new parameters are invalid when combined with existing ones

        Example:
            >>> scanner = SpectrumScanner(conn, 88_000_000, 108_000_000)
            >>> # Change to 2-meter ham band
            >>> scanner.configure(start_hz=144_000_000, end_hz=148_000_000)
            >>> # Just change step size
            >>> scanner.configure(step_hz=12_500)
        """
        # Use current values as defaults
        new_start = start_hz if start_hz is not None else self._start_hz
        new_end = end_hz if end_hz is not None else self._end_hz
        new_step = step_hz if step_hz is not None else self._step_hz

        # Validate new parameters by attempting to build command
        # This will raise ValueError if parameters are invalid
        build_spectrum_scan(new_start, new_end, new_step)

        # If validation passed, update parameters
        old_params = (self._start_hz, self._end_hz, self._step_hz)
        self._start_hz = new_start
        self._end_hz = new_end
        self._step_hz = new_step

        logger.info(
            "Scanner parameters updated: %d Hz - %d Hz, step %d Hz "
            "(was: %d Hz - %d Hz, step %d Hz)",
            new_start,
            new_end,
            new_step,
            *old_params,
        )

    async def scan_once(self) -> SpectrumData:
        """
        Perform a single spectrum sweep.

        Sends a spectrum scan command to the radio, waits for the response,
        and returns the structured spectrum data.

        Returns:
            SpectrumData containing scan results with frequency mapping and
            RSSI values

        Raises:
            ScannerNotConnectedError: If radio connection is not established
            ScannerError: If scan fails (timeout, invalid response, etc.)
            asyncio.CancelledError: If operation is cancelled

        Example:
            >>> async with RadioConnection() as conn:
            ...     scanner = SpectrumScanner(conn, 88_000_000, 108_000_000)
            ...     data = await scanner.scan_once()
            ...     print(f"Scanned {len(data.frequencies)} frequencies")
            ...     print(f"First frequency: {data.frequencies[0]} Hz")
            ...     print(f"First RSSI: {data.rssi_values[0]}")
        """
        if not self.connection.is_connected:
            raise ScannerNotConnectedError("Radio connection not established")

        logger.debug(
            "Starting scan: %d Hz - %d Hz, step %d Hz",
            self._start_hz,
            self._end_hz,
            self._step_hz,
        )

        try:
            # Build and send scan command
            cmd_id, payload = build_spectrum_scan(self._start_hz, self._end_hz, self._step_hz)
            result = await self.connection.send_and_receive(cmd_id, payload, timeout=5.0)

            if result is None:
                raise ScannerError("Scan timeout: no response from radio")

            resp_cmd, resp_payload = result

            # Verify response command ID
            if resp_cmd != CMD_SCAN_REPLY:
                raise ScannerError(
                    f"Unexpected response command: expected 0x{CMD_SCAN_REPLY:04x}, "
                    f"got 0x{resp_cmd:04x}"
                )

            # Parse RSSI values
            rssi_values = parse_spectrum_response(resp_payload)

            if not rssi_values:
                logger.warning("Scan returned no RSSI values")

            # Create structured data
            data = SpectrumData(
                start_hz=self._start_hz,
                end_hz=self._end_hz,
                step_hz=self._step_hz,
                rssi_values=rssi_values,
                timestamp=datetime.now(),
            )

            logger.debug("Scan complete: %d measurements", len(rssi_values))
            return data

        except asyncio.CancelledError:
            logger.info("Scan cancelled")
            raise
        except ScannerError:
            # Re-raise scanner errors as-is
            raise
        except Exception as e:
            # Wrap other exceptions as ScannerError
            logger.error("Scan failed: %s", e)
            raise ScannerError(f"Scan failed: {e}") from e

    async def scan_continuous(self) -> AsyncIterator[SpectrumData]:
        """
        Continuously scan and yield spectrum data.

        Performs repeated scans until stop() is called. Yields SpectrumData
        after each successful scan. Updates scan_rate based on recent scan
        timing.

        Yields:
            SpectrumData for each successful scan

        Raises:
            ScannerNotConnectedError: If radio connection is not established
            ScannerError: If scan fails and error recovery is not possible
            ValueError: If continuous scan is already running

        Example:
            >>> async with RadioConnection() as conn:
            ...     scanner = SpectrumScanner(conn, 144_000_000, 146_000_000)
            ...     async for data in scanner.scan_continuous():
            ...         print(f"Scan {scanner.scan_count}: {len(data.rssi_values)} points")
            ...         if scanner.scan_count >= 100:
            ...             await scanner.stop()
            ...
            ...     print(f"Final rate: {scanner.scan_rate:.1f} scans/sec")
            ...     print(f"Errors: {scanner.error_count}")
        """
        if self._is_scanning:
            raise ValueError("Continuous scan already running")

        if not self.connection.is_connected:
            raise ScannerNotConnectedError("Radio connection not established")

        logger.info("Starting continuous scan")
        self._is_scanning = True
        self._stop_requested = False

        # Track scan timing for rate calculation
        scan_times: list[float] = []
        max_timing_samples = 10  # Use last 10 scans for rate calculation

        try:
            while not self._stop_requested:
                try:
                    scan_start = time.monotonic()

                    # Perform single scan
                    data = await self.scan_once()

                    scan_end = time.monotonic()
                    scan_duration = scan_end - scan_start

                    # Update statistics
                    self._scan_count += 1

                    # Track timing for rate calculation
                    scan_times.append(scan_end)
                    if len(scan_times) > max_timing_samples:
                        scan_times.pop(0)

                    # Calculate scan rate from timing window
                    if len(scan_times) >= 2:
                        time_span = scan_times[-1] - scan_times[0]
                        if time_span > 0:
                            self._scan_rate = (len(scan_times) - 1) / time_span
                        else:
                            self._scan_rate = 0.0
                    else:
                        self._scan_rate = 0.0

                    logger.debug(
                        "Scan %d complete in %.3fs (rate: %.1f/s)",
                        self._scan_count,
                        scan_duration,
                        self._scan_rate,
                    )

                    # Yield data to caller
                    yield data

                except asyncio.CancelledError:
                    logger.info("Continuous scan cancelled")
                    raise
                except ScannerError as e:
                    self._error_count += 1
                    logger.error("Scan error (%d total): %s", self._error_count, e)
                    # Continue scanning despite error
                    # Small delay to avoid tight error loop
                    await asyncio.sleep(0.1)
                except Exception as e:
                    self._error_count += 1
                    logger.error(
                        "Unexpected error during scan (%d total): %s", self._error_count, e
                    )
                    # Continue scanning despite error
                    await asyncio.sleep(0.1)

        finally:
            self._is_scanning = False
            self._stop_requested = False
            self._scan_rate = 0.0
            logger.info(
                "Continuous scan stopped (total scans: %d, errors: %d)",
                self._scan_count,
                self._error_count,
            )

    async def stop(self) -> None:
        """
        Stop continuous scanning gracefully.

        Requests the continuous scan loop to stop after the current scan
        completes. This method returns immediately; the scan_continuous()
        generator will finish after the current iteration.

        Safe to call even when not scanning (no-op in that case).

        Example:
            >>> scanner = SpectrumScanner(conn, 88_000_000, 108_000_000)
            >>> # In one task
            >>> async for data in scanner.scan_continuous():
            ...     process_data(data)
            ...
            >>> # In another task
            >>> await asyncio.sleep(10)
            >>> await scanner.stop()  # Request stop
            >>> # scan_continuous() will finish after current scan
        """
        if not self._is_scanning:
            logger.debug("stop() called but scanner is not running")
            return

        logger.info("Requesting scan stop")
        self._stop_requested = True
