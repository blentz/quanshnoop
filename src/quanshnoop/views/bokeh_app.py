"""
Bokeh spectrum analyzer application.

This module provides a Bokeh server application that displays real-time
spectrum data from the UV-K5 radio.

The radio is expected to already be streaming CMD_SCAN_REPLY packets
(configured by QuanshengDock or similar). This app passively reads
and displays the incoming data.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import numpy as np
import serial
from bokeh.models import ColumnDataSource, Tabs
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    from bokeh.document import Document
    from sqlalchemy import Engine

from tornado.ioloop import IOLoop

from quanshnoop.analyzer.monitor import MonitorConfig, MonitorMode, MonitorState
from quanshnoop.models import Base, SurveySignal
from quanshnoop.radio.async_serial import AsyncSerialConnection
from quanshnoop.radio.channels import (
    Channel,
    get_valid_channels,
    read_channels_sync,
)
from quanshnoop.radio.commands import (
    CMD_SCAN_REPLY,
    build_set_modulation,
    build_write_registers,
    parse_spectrum_response,
)
from quanshnoop.radio.modulation import ModulationMode
from quanshnoop.radio.protocol import build_packet
from quanshnoop.radio.scan import (
    calculate_scan_params,
)
from quanshnoop.ui.panels import MemoriesPanel, MonitorPanel, SurveyPanel
from quanshnoop.ui.state import SharedState

logger = logging.getLogger(__name__)

# Default frequency range (FM broadcast)
DEFAULT_START_HZ = 88_000_000
DEFAULT_END_HZ = 108_000_000
DEFAULT_STEP_HZ = 25_000


class SpectrumApp:
    """
    Bokeh application for real-time spectrum visualization.

    Passively reads spectrum data from the UV-K5 radio's stream and
    displays it in real-time using Bokeh's streaming updates.

    The radio must already be configured and streaming CMD_SCAN_REPLY
    packets (e.g., from a previous QuanshengDock session).
    """

    def __init__(
        self,
        port: str = "/dev/ttyUSB0",
        start_hz: int = DEFAULT_START_HZ,
        end_hz: int = DEFAULT_END_HZ,
        step_hz: int = DEFAULT_STEP_HZ,
        database_url: str = "sqlite:///quanshnoop.db",
    ) -> None:
        """
        Initialize spectrum application.

        Args:
            port: Serial port path for radio connection
            start_hz: Starting frequency in Hz (for display)
            end_hz: Ending frequency in Hz (for display)
            step_hz: Step size in Hz (for display)
            database_url: SQLAlchemy database URL for survey persistence
        """
        self.port = port
        # Store original defaults for reset on connect
        self._default_start_hz = start_hz
        self._default_end_hz = end_hz
        self._default_step_hz = step_hz
        # Current scan range (may be modified by tune operations)
        self.start_hz = start_hz
        self.end_hz = end_hz
        self.step_hz = step_hz

        # Database for survey persistence
        self._db_engine: Engine | None = None
        self._survey_session_id: str | None = None
        if database_url:
            self._db_engine = create_engine(database_url, echo=False)
            Base.metadata.create_all(self._db_engine)

        # Async serial connection (replaces sync serial + parser)
        self._conn: AsyncSerialConnection | None = None
        self._reading = False

        # Accumulated RSSI values for current scan sweep
        self._rssi_buffer: list[int] = []

        # Waterfall history buffer for spectrogram display
        self._waterfall_history: list[list[int]] = []  # List of RSSI arrays
        self._waterfall_max_rows = 100  # Keep last 100 scans

        # Channel data
        self._channels: list[Channel] = []
        self._channel_map: dict[str, Channel] = {}  # Map option label to Channel

        # Monitor mode
        monitor_config = MonitorConfig(threshold_dbm=-100.0, min_signal_count=3)
        self._monitor = MonitorMode(monitor_config)

        # Bokeh components (initialized in __call__)
        self._source: ColumnDataSource | None = None
        self._waterfall_source: ColumnDataSource | None = None
        self._doc: Document | None = None
        self._tabs: Tabs | None = None

        # Panel instances
        self._monitor_panel: MonitorPanel | None = None
        self._survey_panel: SurveyPanel | None = None
        self._memories_panel: MemoriesPanel | None = None

        # Shared state
        self._shared_state: SharedState | None = None

        # Data reception tracking for timeout detection
        self._last_data_time: float = 0.0
        self._data_timeout_seconds: float = 3.0  # Show error if no data for 3 seconds
        self._data_received: bool = False  # Track if we've ever received data

        # Survey mode state
        self._survey_active: bool = False
        self._survey_callback_id: str | None = None  # ID for tracking survey scan callback

    def __call__(self, doc: Document) -> None:
        """
        Create and configure the Bokeh document.

        This is the entry point for Bokeh server. Called on each new session
        (including browser reloads).

        Args:
            doc: Bokeh document to configure
        """
        # If we had a previous session (e.g., browser reload), stop the old read loop
        # The serial connection is preserved, but we need new data sources for the new doc
        was_reading = self._reading
        if self._reading:
            logger.info("New session detected while reading - stopping old read loop")
            self._reading = False  # Stop the old IOLoop callback chain

        self._doc = doc

        # Create data sources with empty arrays (no placeholder data)
        # Graph will be blank until real data arrives from the radio
        self._source = ColumnDataSource(
            data={
                "frequency": [],
                "rssi": [],
                "dbm": [],
            }
        )

        # Initialize waterfall data source with empty image
        self._waterfall_source = ColumnDataSource(
            data={
                "image": [np.zeros((1, 1))],  # Minimal empty image
                "x": [0],
                "y": [0],
                "dw": [1],
                "dh": [1],
            }
        )

        # Create shared state FIRST (before creating panels)
        self._shared_state = SharedState(
            doc=doc,
            port=self.port,
            spectrum_source=self._source,
            waterfall_source=self._waterfall_source,
        )

        # Subscribe to events from panels
        self._subscribe_to_events()

        # Create Monitor panel
        self._monitor_panel = MonitorPanel(self._shared_state)
        monitor_tab = self._monitor_panel.build()

        # Create Survey panel
        self._survey_panel = SurveyPanel(self._shared_state)
        survey_tab = self._survey_panel.build()

        # Create Memories panel
        self._memories_panel = MemoriesPanel(self._shared_state)
        memories_tab = self._memories_panel.build()

        # Create Tabs widget with stretch sizing
        self._tabs = Tabs(tabs=[monitor_tab, survey_tab, memories_tab], sizing_mode="stretch_width")

        # Add tab change callback
        self._tabs.on_change("active", self._on_tab_change)

        # Add tabs as root
        doc.add_root(self._tabs)
        doc.title = "Quanshnoop Spectrum Analyzer"

        # If we were reading before the reload, restart reading with new doc/sources
        if was_reading and self._conn and self._conn.is_connected:
            logger.info("Resuming spectrum reading after session reload")
            self._reading = True
            self._conn.start_reading(self._on_packet_received)
            if self._monitor_panel:
                self._monitor_panel.update_status("Connected - receiving data", "#00ff88")

    def _subscribe_to_events(self) -> None:
        """Subscribe to all events from panels."""
        if not self._shared_state:
            return

        # Connection events
        self._shared_state.subscribe("connect_request", self._on_connect)
        self._shared_state.subscribe("disconnect_request", self._on_disconnect)

        # Channel events
        self._shared_state.subscribe("load_channels_request", self._on_load_channels)
        self._shared_state.subscribe("tune_channel_request", self._on_tune_channel)

        # Frequency events
        self._shared_state.subscribe("frequency_change_request", self._on_frequency_change)
        self._shared_state.subscribe("tune_request", self._on_tune_request)

        # Monitor mode events
        self._shared_state.subscribe("monitor_toggle_request", self._on_monitor_toggle)
        self._shared_state.subscribe("threshold_change_request", self._on_threshold_change)
        self._shared_state.subscribe("blacklist_current_request", self._on_blacklist_current)

        # Modulation events
        self._shared_state.subscribe("modulation_change_request", self._on_modulation_change)

        # Survey events
        self._shared_state.subscribe("survey_start_request", self._on_survey_start)
        self._shared_state.subscribe("survey_stop_request", self._on_survey_stop)
        self._shared_state.subscribe("survey_scan_request", self._on_survey_scan)
        self._shared_state.subscribe("persist_signal", self._on_persist_signal)

    def _safe_update_ui(self, callback) -> None:
        """
        Safely execute a UI update callback.

        When called from Tornado IOLoop (outside Bokeh's document lock),
        this wraps the callback in add_next_tick_callback.

        Args:
            callback: Zero-argument callable that updates UI elements
        """
        if self._doc:
            self._doc.add_next_tick_callback(callback)

    def _on_connect(self) -> None:
        """Handle connect request from MonitorPanel.

        Schedules async connection - the actual work happens in _connect_async().
        """
        logger.info("Connect button clicked - attempting to open %s", self.port)

        if self._reading:
            logger.warning("Already connected and reading")
            return

        # Schedule async connection on the IOLoop
        # Use IOLoop.current().spawn_callback for Tornado compatibility
        logger.info("Scheduling _connect_async via IOLoop.spawn_callback")
        IOLoop.current().spawn_callback(self._connect_async)

    async def _connect_async(self) -> None:
        """Async implementation of connect logic.

        IMPORTANT: All UI updates must use add_next_tick_callback since
        this runs outside the Bokeh document lock.
        """
        logger.info("_connect_async STARTED")
        try:
            # Create async serial connection
            logger.info("Creating AsyncSerialConnection for %s", self.port)
            self._conn = AsyncSerialConnection(self.port, validate_crc=False)
            logger.info("Calling await self._conn.connect()")
            await self._conn.connect()
            logger.info("Serial port opened successfully: %s", self.port)

            # Reset to default frequency range on connect
            self.start_hz = self._default_start_hz
            self.end_hz = self._default_end_hz
            self.step_hz = self._default_step_hz

            # Update frequency display to show default center frequency
            center_freq_mhz = (self.start_hz + self.end_hz) / 2 / 1_000_000
            if self._monitor_panel and self._doc:
                self._doc.add_next_tick_callback(
                    lambda: self._monitor_panel.update_freq_display(center_freq_mhz)
                    if self._monitor_panel
                    else None
                )

            # Send key press sequence to reset radio state (like QuanshengDock does)
            # This ensures the radio is in a known state before we start scanning
            await self._send_radio_reset_sequence_async()

            # Start spectrum scanning - send CMD_SCAN to ensure radio is streaming
            await self._restart_spectrum_scan_async()

            # Reset data reception tracking
            self._last_data_time = time.time()
            self._data_received = False

            self._reading = True
            if self._monitor_panel and self._doc:
                self._doc.add_next_tick_callback(
                    lambda: self._monitor_panel.update_status(
                        "Connected - waiting for data...", "#ffaa00"
                    )
                    if self._monitor_panel
                    else None
                )

            # Synchronize with SharedState (note: _conn is not a serial.Serial)
            if self._shared_state:
                self._shared_state.is_connected = True
                self._shared_state.is_reading = True

            # Start async packet reading with callback
            logger.info("Calling self._conn.start_reading()")
            self._conn.start_reading(self._on_packet_received)
            logger.info("_connect_async COMPLETED SUCCESSFULLY")

        except Exception as e:
            logger.exception("Failed to open serial port")
            if self._monitor_panel and self._doc:
                self._doc.add_next_tick_callback(
                    lambda e=e: self._monitor_panel.update_status(f"Error: {e}", "#ff4444")
                    if self._monitor_panel
                    else None
                )

    def _on_disconnect(self) -> None:
        """Handle disconnect request from MonitorPanel.

        Schedules async disconnection.
        """
        logger.info("Disconnect button clicked")
        IOLoop.current().spawn_callback(self._disconnect_async)

    async def _disconnect_async(self) -> None:
        """Async implementation of disconnect logic.

        IMPORTANT: All UI updates must use add_next_tick_callback since
        this runs outside the Bokeh document lock.
        """
        self._reading = False
        self._data_received = False

        if self._conn:
            try:
                await self._conn.close()
                logger.info("Serial port closed")
            except Exception as e:
                logger.warning("Error closing serial: %s", e)
            self._conn = None

        # Clear the display - no placeholder data when disconnected
        # (this method already uses add_next_tick_callback internally)
        self._clear_display()

        # Synchronize with SharedState
        if self._shared_state:
            self._shared_state.serial = None
            self._shared_state.is_connected = False
            self._shared_state.is_reading = False

        # Update UI status - must use add_next_tick_callback from async context
        if self._monitor_panel and self._doc:
            self._doc.add_next_tick_callback(
                lambda: self._monitor_panel.update_status("Disconnected", "#a0a0a0")
                if self._monitor_panel
                else None
            )

    def _on_packet_received(self, cmd: int, payload: bytes) -> None:
        """Callback for when a packet is received from async serial reader.

        This is called by AsyncSerialConnection.start_reading() when a
        complete packet is parsed. Runs on the asyncio event loop thread.
        """
        if cmd == CMD_SCAN_REPLY:
            # Route to survey mode if active, otherwise to monitor mode
            if self._survey_active:
                # Process for survey mode
                if self._doc:
                    self._doc.add_next_tick_callback(
                        lambda payload=payload: self._process_survey_scan_reply(payload)
                    )
            else:
                # Process for normal spectrum display
                if self._doc:
                    self._doc.add_next_tick_callback(
                        lambda payload=payload: self._process_scan_reply(payload)
                    )

    def _process_scan_reply(self, payload: bytes) -> None:
        """Process a CMD_SCAN_REPLY packet."""
        rssi_values = parse_spectrum_response(payload)

        if not rssi_values:
            return

        # Mark that we've received real data from the radio
        if not self._data_received:
            self._data_received = True
            logger.info("Receiving spectrum data from radio")
            if self._monitor_panel:
                self._safe_update_ui(
                    lambda: self._monitor_panel.update_status(
                        "Connected - receiving data", "#00ff88"
                    )
                )

        # Update last data time for timeout tracking
        self._last_data_time = time.time()

        # Get sync counter from payload (byte 1, after len byte)
        # sync=0 means start of new sweep
        sync = payload[1] if len(payload) >= 2 else 0

        if sync == 0:
            # Start of new sweep - if we have buffered data from incomplete sweep, display it first
            if self._rssi_buffer:
                self._update_display(self._rssi_buffer)
                self._rssi_buffer = []

            # Display this sweep's data immediately (complete single-packet sweep)
            self._update_display(rssi_values)
        else:
            # Continuation of multi-packet sweep - append to buffer
            self._rssi_buffer.extend(rssi_values)

    def _update_display(self, rssi_values: list[int]) -> None:
        """Update the Bokeh chart with new RSSI data."""
        if not self._doc or not self._source:
            return

        # Convert RSSI to dBm
        dbm_values = [(r / 2.0) - 160.0 for r in rssi_values]

        # Generate frequency axis based on number of points
        num_points = len(rssi_values)
        step_mhz = (self.end_hz - self.start_hz) / (num_points or 1) / 1_000_000
        frequencies_mhz = [self.start_hz / 1_000_000 + i * step_mhz for i in range(num_points)]

        # Debug logging for frequency range issues
        logger.debug(
            "Updating display: %d points, range %.3f-%.3f MHz",
            num_points,
            frequencies_mhz[0] if frequencies_mhz else 0,
            frequencies_mhz[-1] if frequencies_mhz else 0,
        )
        frequencies_hz = [int(f * 1_000_000) for f in frequencies_mhz]

        # Update via next_tick_callback for thread safety
        def update():
            if self._source:
                self._source.data = {
                    "frequency": frequencies_mhz,
                    "rssi": rssi_values,
                    "dbm": dbm_values,
                }

        self._doc.add_next_tick_callback(update)

        # Update waterfall display
        self._update_waterfall(rssi_values)

        # Monitor mode processing
        if self._monitor.state != MonitorState.IDLE:
            state, tune_freq_hz = self._monitor.analyze_spectrum(frequencies_hz, dbm_values)

            # Update monitor status display (via callback for thread safety)
            if state == MonitorState.SCANNING:
                if self._monitor_panel:
                    self._safe_update_ui(
                        lambda: (
                            self._monitor_panel.update_monitor_status("Scanning", "#ffaa00"),
                            self._monitor_panel.set_blacklist_button_enabled(False),
                        )
                    )
            elif state == MonitorState.MONITORING:
                freq_mhz = (
                    self._monitor.monitoring_frequency_hz / 1_000_000
                    if self._monitor.monitoring_frequency_hz
                    else 0
                )
                if self._monitor_panel:
                    self._safe_update_ui(
                        lambda freq_mhz=freq_mhz: (
                            self._monitor_panel.update_monitor_status(
                                f"Monitoring {freq_mhz:.3f} MHz", "#00ff88"
                            ),
                            self._monitor_panel.set_blacklist_button_enabled(True),
                        )
                    )

            # If monitor wants to tune to a frequency, do it
            if tune_freq_hz is not None:
                self._tune_to_frequency_hz(tune_freq_hz)
                logger.info("Monitor mode auto-tuned to %d Hz", tune_freq_hz)

    def _update_waterfall(self, rssi_values: list[int]) -> None:
        """Update the waterfall display with new RSSI data."""
        if not self._doc or not self._waterfall_source:
            return

        # Add new row to history
        self._waterfall_history.append(rssi_values)

        # Keep only last N rows
        if len(self._waterfall_history) > self._waterfall_max_rows:
            self._waterfall_history.pop(0)

        # Convert to 2D numpy array
        # Handle varying row lengths by padding/truncating to match current scan width
        current_width = len(rssi_values)
        normalized_history = []
        for scan_row in self._waterfall_history:
            if len(scan_row) == current_width:
                normalized_history.append(scan_row)
            elif len(scan_row) < current_width:
                # Pad with zeros
                padded = scan_row + [0] * (current_width - len(scan_row))
                normalized_history.append(padded)
            else:
                # Truncate
                normalized_history.append(scan_row[:current_width])

        image_data = np.array(normalized_history, dtype=np.float64)

        # Update via callback for thread safety
        def update():
            if self._waterfall_source:
                self._waterfall_source.data = {
                    "image": [image_data],
                    "x": [self.start_hz / 1_000_000],
                    "y": [0],
                    "dw": [(self.end_hz - self.start_hz) / 1_000_000],
                    "dh": [len(normalized_history)],
                }

        self._doc.add_next_tick_callback(update)

    def _clear_display(self) -> None:
        """Clear the spectrum and waterfall displays (no placeholder data)."""
        if not self._doc:
            return

        # Clear waterfall history
        self._waterfall_history = []
        self._rssi_buffer = []

        def update():
            # Clear spectrum display
            if self._source:
                self._source.data = {
                    "frequency": [],
                    "rssi": [],
                    "dbm": [],
                }
            # Clear waterfall display
            if self._waterfall_source:
                self._waterfall_source.data = {
                    "image": [np.zeros((1, 1))],
                    "x": [0],
                    "y": [0],
                    "dw": [1],
                    "dh": [1],
                }

        self._doc.add_next_tick_callback(update)

    def _on_load_channels(self) -> None:
        """Handle Load Channels request from MonitorPanel.

        Channel loading uses synchronous EEPROM reads which require exclusive
        serial access. We pause the async read loop, close the async connection,
        perform sync reads, then reopen the async connection.
        """
        if not self._conn or not self._conn.is_connected:
            if self._monitor_panel:
                self._monitor_panel.update_status("Connect first to load channels", "#ff4444")
            return

        # Show loading status immediately
        if self._monitor_panel:
            self._monitor_panel.update_status("Loading channels from memory...", "#ffaa00")

        # Schedule async channel loading
        IOLoop.current().spawn_callback(self._load_channels_async)

    async def _load_channels_async(self) -> None:
        """Load channels from EEPROM using sync serial in a thread pool.

        This method:
        1. Sends Exit key presses to stop spectrum scanning mode
        2. Stops the async read loop
        3. Closes the async serial connection
        4. Opens a sync serial connection in a thread pool
        5. Reads all channels from EEPROM
        6. Closes sync connection
        7. Reopens async connection and resumes spectrum reading

        All UI updates use _safe_update_ui since we're running outside the
        Bokeh document lock.
        """
        logger.info("Starting channel loading from EEPROM")

        try:
            # Step 1: Send Exit key presses to stop spectrum scanning mode
            # The radio won't respond to EEPROM reads while streaming spectrum data
            logger.info("Sending Exit key presses to stop spectrum scanning")
            if self._conn and self._conn.is_connected:
                # Send Exit key (19) multiple times to ensure we exit spectrum mode
                await self._conn.send_key_press(19)  # Exit
                await asyncio.sleep(0.1)
                await self._conn.send_key_press(19)  # Exit again
                await asyncio.sleep(0.1)

            # Step 2: Stop the async read loop
            logger.info("Stopping async read loop for EEPROM access")
            if self._conn:
                self._conn.stop_reading()
            self._reading = False

            # Step 3: Close async connection
            logger.info("Closing async serial connection")
            if self._conn:
                await self._conn.close()
                self._conn = None

            # Brief delay to let serial port fully release
            await asyncio.sleep(0.2)

            # Step 4: Read channels using sync serial in a thread pool
            logger.info("Reading channels from EEPROM (sync)")

            def read_channels_blocking() -> list[Channel]:
                """Blocking function to run in thread pool."""
                with serial.Serial(self.port, 38400, timeout=1) as ser:
                    return read_channels_sync(ser)

            # Run blocking I/O in thread pool
            loop = asyncio.get_event_loop()
            with ThreadPoolExecutor(max_workers=1) as executor:
                channels = await loop.run_in_executor(executor, read_channels_blocking)

            logger.info("Read %d channels from EEPROM", len(channels))

            # Step 4: Update UI with channel list
            valid_channels = get_valid_channels(channels)
            logger.info("Found %d valid channels", len(valid_channels))

            # Update channel list in UI
            if self._doc:
                self._doc.add_next_tick_callback(
                    lambda vc=valid_channels: self._update_channel_list(vc)
                )

            # Step 5: Reopen async connection
            logger.info("Reopening async serial connection")
            self._conn = AsyncSerialConnection(self.port, validate_crc=False)
            await self._conn.connect()

            # Step 6: Restart spectrum scan and reading
            await self._restart_spectrum_scan_async()
            self._reading = True
            self._conn.start_reading(self._on_packet_received)

            logger.info("Channel loading complete, spectrum resumed")

            if self._monitor_panel and self._doc:
                count = len(valid_channels)
                self._doc.add_next_tick_callback(
                    lambda c=count: self._monitor_panel.update_status(
                        f"Loaded {c} channels", "#00ff88"
                    )
                    if self._monitor_panel
                    else None
                )

        except Exception as e:
            logger.exception("Failed to load channels from EEPROM")
            if self._monitor_panel and self._doc:
                self._doc.add_next_tick_callback(
                    lambda e=e: self._monitor_panel.update_status(
                        f"Channel load failed: {e}", "#ff4444"
                    )
                    if self._monitor_panel
                    else None
                )

            # Try to recover the connection
            try:
                if not self._conn or not self._conn.is_connected:
                    logger.info("Attempting to recover async connection")
                    self._conn = AsyncSerialConnection(self.port, validate_crc=False)
                    await self._conn.connect()
                    await self._restart_spectrum_scan_async()
                    self._reading = True
                    self._conn.start_reading(self._on_packet_received)
                    logger.info("Connection recovered")
            except Exception as recover_error:
                logger.exception("Failed to recover connection: %s", recover_error)

    async def _send_radio_reset_sequence_async(self) -> None:
        """Send key press sequence to reset radio to known state.

        This matches QuanshengDock's initialization: send KeyPress(13) then KeyPress(19)
        with a 50ms delay between them. This ensures the radio exits any menu or mode
        it might be stuck in.

        Uses async sleep instead of blocking time.sleep.
        """
        if not self._conn or not self._conn.is_connected:
            return

        # Key codes from QuanshengDock: 13 (menu) then 19 (exit)
        await self._conn.send_key_press(13)
        await asyncio.sleep(0.05)  # 50ms delay like QuanshengDock (non-blocking)

        await self._conn.send_key_press(19)
        await asyncio.sleep(0.05)  # Brief delay before starting scan (non-blocking)

        logger.info("Sent radio reset sequence (KeyPress 13, 19)")

    async def _restart_spectrum_scan_async(self) -> None:
        """Send CMD_SCAN to restart spectrum streaming after EEPROM operations."""
        if not self._conn or not self._conn.is_connected:
            return

        # Calculate scan parameters from current range
        mid_hz = (self.start_hz + self.end_hz) // 2
        params = calculate_scan_params(
            center_hz=mid_hz,
            start_hz=self.start_hz,
            end_hz=self.end_hz,
            step_hz=self.step_hz,
        )

        # Note: On initial connect, we use CMD_SCAN (not adjust) since there's no
        # existing scan to adjust. But after that, frequency changes use adjust.
        await self._conn.send_scan_command(params)

        logger.info(
            "Restarted spectrum scan: mid=%.3f MHz, step=%d kHz, steps=%d",
            mid_hz / 1e6,
            params.step_hz // 1000,
            params.steps,
        )

    def _update_channel_list(self, channels: list[Channel]) -> None:
        """Update the channel dropdown with loaded channels."""
        self._channels = channels
        self._channel_map = {}

        if not channels:
            if self._monitor_panel:
                self._monitor_panel.update_channel_list([("", "-- No channels found --")])
                self._monitor_panel.update_status("No programmed channels found", "#ffaa00")
            return

        # Build options list
        options: list[tuple[str, str]] = [("", f"-- Select channel ({len(channels)} found) --")]
        for ch in channels:
            label = f"{ch.number + 1:03d}: {ch.display_name} ({ch.frequency_mhz:.5f} MHz)"
            options.append((label, label))
            self._channel_map[label] = ch

        if self._monitor_panel:
            self._monitor_panel.update_channel_list(options)
            self._monitor_panel.update_status(f"Loaded {len(channels)} channels", "#00ff88")

    def _on_tune_channel(self, channel_label: str) -> None:
        """Handle Tune button click for a specific channel."""
        logger.info("Tune button clicked for channel: %s", channel_label)

        channel = self._channel_map.get(channel_label)

        if not channel:
            logger.warning("Channel not found: %s", channel_label)
            return

        if not self._conn or not self._conn.is_connected:
            logger.warning("Cannot tune - not connected to radio")
            if self._monitor_panel:
                self._monitor_panel.update_status("Not connected", "#ff4444")
            return

        # Schedule async tune operation
        IOLoop.current().spawn_callback(lambda: self._tune_channel_async(channel))

    async def _tune_channel_async(self, channel: Channel) -> None:
        """Async implementation of channel tuning.

        IMPORTANT: All UI updates must use _safe_update_ui.
        """
        logger.info("Tuning to channel %s at %.5f MHz", channel.display_name, channel.frequency_mhz)

        if not self._conn or not self._conn.is_connected:
            return

        # Calculate scan parameters for this channel
        params = calculate_scan_params(center_hz=channel.rx_frequency_hz)

        try:
            # send_scan_command handles parser reset internally via flush_input()
            await self._conn.send_scan_command(params, use_adjust=True)

            # Update display range to match
            self.start_hz = params.start_hz
            self.end_hz = params.end_hz
            self.step_hz = params.step_hz

            # Update frequency input to show new center frequency
            if self._monitor_panel:
                self._safe_update_ui(
                    lambda: (
                        self._monitor_panel.update_freq_display(channel.frequency_mhz),
                        self._monitor_panel.update_status(
                            f"Tuned to {channel.display_name} ({channel.frequency_mhz:.5f} MHz)",
                            "#00ff88",
                        ),
                    )
                    if self._monitor_panel
                    else None
                )
        except Exception as e:
            logger.exception("Failed to send tune command")
            if self._monitor_panel:
                self._safe_update_ui(
                    lambda e=e: self._monitor_panel.update_status(f"Tune failed: {e}", "#ff4444")
                    if self._monitor_panel
                    else None
                )

    def _on_frequency_change(self, center_hz: int, start_hz: int, end_hz: int) -> None:
        """Handle frequency change request from MonitorPanel.

        Uses band-specific span from start_hz/end_hz (calculated by MonitorPanel
        using get_scan_range() which detects the band and returns appropriate span).

        Schedules async operation to avoid blocking the IOLoop.
        """
        freq_mhz = center_hz / 1_000_000
        logger.info("Go button clicked - tuning to %.5f MHz", freq_mhz)

        if not self._conn or not self._conn.is_connected:
            logger.warning("Cannot tune - not connected to radio")
            if self._monitor_panel:
                self._monitor_panel.update_status("Not connected", "#ff4444")
            return

        # Validate frequency range (18 MHz - 1300 MHz)
        if freq_mhz < 18.0 or freq_mhz > 1300.0:
            logger.warning("Frequency %.3f MHz out of range (18-1300 MHz)", freq_mhz)
            if self._monitor_panel:
                self._monitor_panel.update_status("Frequency must be 18-1300 MHz", "#ff4444")
            return

        # Schedule async frequency change
        IOLoop.current().spawn_callback(
            lambda: self._frequency_change_async(center_hz, start_hz, end_hz)
        )

    async def _frequency_change_async(self, center_hz: int, start_hz: int, end_hz: int) -> None:
        """Async implementation of frequency change.

        IMPORTANT: All UI updates must use _safe_update_ui since this runs
        outside the Bokeh document lock.
        """
        if not self._conn or not self._conn.is_connected:
            return

        freq_mhz = center_hz / 1_000_000

        # Calculate scan parameters from band-specific span
        params = calculate_scan_params(
            center_hz=center_hz,
            start_hz=start_hz,
            end_hz=end_hz,
        )

        span_mhz = (end_hz - start_hz) / 1_000_000
        logger.info(
            "Sending CMD_SCAN_ADJUST: freq=%.3f MHz, span=%.3f MHz, step=%d kHz",
            freq_mhz,
            span_mhz,
            params.step_hz // 1000,
        )

        try:
            # send_scan_command handles parser reset internally via flush_input()
            await self._conn.send_scan_command(params, use_adjust=True)

            # Update display range using the band-specific span
            self.start_hz = params.start_hz
            self.end_hz = params.end_hz
            self.step_hz = params.step_hz

            logger.info("CMD_SCAN_ADJUST sent successfully")
            if self._monitor_panel:
                self._safe_update_ui(
                    lambda: self._monitor_panel.update_status(
                        f"Tuned to {freq_mhz:.5f} MHz", "#00ff88"
                    )
                    if self._monitor_panel
                    else None
                )
        except Exception as e:
            logger.exception("Failed to send tune command")
            if self._monitor_panel:
                self._safe_update_ui(
                    lambda e=e: self._monitor_panel.update_status(f"Tune failed: {e}", "#ff4444")
                    if self._monitor_panel
                    else None
                )

    def _tune_to_frequency_hz(self, freq_hz: int) -> None:
        """Tune radio to specified frequency in Hz (used by monitor mode).

        Schedules async tune operation.
        """
        if not self._conn or not self._conn.is_connected:
            return

        IOLoop.current().spawn_callback(lambda: self._tune_to_frequency_hz_async(freq_hz))

    async def _tune_to_frequency_hz_async(self, freq_hz: int) -> None:
        """Async implementation of frequency tuning.

        IMPORTANT: All UI updates must use _safe_update_ui.
        """
        if not self._conn or not self._conn.is_connected:
            return

        params = calculate_scan_params(center_hz=freq_hz)

        try:
            # send_scan_command handles parser reset internally via flush_input()
            await self._conn.send_scan_command(params, use_adjust=True)

            # Update display range to match
            self.start_hz = params.start_hz
            self.end_hz = params.end_hz

            # Update frequency input to show new center frequency
            freq_mhz = freq_hz / 1_000_000
            if self._monitor_panel:
                self._safe_update_ui(
                    lambda: self._monitor_panel.update_freq_display(freq_mhz)
                    if self._monitor_panel
                    else None
                )

            logger.info("Tuned to %.3f MHz", freq_mhz)
        except Exception as e:
            logger.exception("Failed to tune: %s", e)

    def _on_monitor_toggle(self, active: bool) -> None:
        """Handle Monitor Mode toggle from MonitorPanel."""
        if active:
            # Start monitoring
            self._monitor.start()
            if self._monitor_panel:
                self._monitor_panel.update_monitor_status("Scanning", "#ffaa00")
            logger.info("Monitor mode started")
        else:
            # Stop monitoring
            self._monitor.stop()
            if self._monitor_panel:
                self._monitor_panel.update_monitor_status("Idle", "#a0a0a0")
                self._monitor_panel.set_blacklist_button_enabled(False)
            logger.info("Monitor mode stopped")

    def _on_threshold_change(self, threshold_dbm: float) -> None:
        """Handle threshold change from MonitorPanel."""
        self._monitor.config.threshold_dbm = threshold_dbm
        logger.info("Monitor threshold changed to %.1f dBm", threshold_dbm)

    def _on_blacklist_current(self) -> None:
        """Handle Blacklist Current request from MonitorPanel."""
        freq_hz = self._monitor.monitoring_frequency_hz
        if freq_hz:
            self._monitor.add_to_blacklist(freq_hz)
            logger.info("Added %d Hz to blacklist", freq_hz)
            if self._monitor_panel:
                self._monitor_panel.update_status(f"Blacklisted {freq_hz / 1e6:.3f} MHz", "#ffaa00")
            # Resume scanning since we blacklisted the current frequency
            if self._monitor.state == MonitorState.MONITORING:
                self._monitor._resume_scanning()
                if self._monitor_panel:
                    self._monitor_panel.update_monitor_status("Scanning", "#ffaa00")
                    self._monitor_panel.set_blacklist_button_enabled(False)

    def _on_modulation_change(self, mode: str) -> None:
        """Handle modulation mode change from MonitorPanel.

        Schedules async modulation change.
        """
        if not self._conn or not self._conn.is_connected:
            if self._monitor_panel:
                self._monitor_panel.update_status("Not connected", "#ff4444")
            return

        IOLoop.current().spawn_callback(lambda: self._modulation_change_async(mode))

    async def _modulation_change_async(self, mode: str) -> None:
        """Async implementation of modulation change.

        Uses the QuanshengDock CMD_SET_MODULATION (0x0872) protocol:
        1. Send modulation mode command (count=1, mode_value)
        2. Write register 0x50 with 0x3b20 (normal) or 0xbb20 (CW modes)
        """
        if not self._conn or not self._conn.is_connected:
            return

        try:
            # Parse modulation mode from dropdown
            mod_mode = ModulationMode.from_name(mode)
            logger.info("Modulation mode changed to %s (%d)", mode, mod_mode)

            # Step 1: Send CMD_SET_MODULATION (0x0872) with mode value
            cmd_id, payload = build_set_modulation(int(mod_mode))
            await self._conn.send_packet(cmd_id, payload)

            # Step 2: Write register 0x50 (audio path configuration)
            reg50_value = 0x3B20
            cmd_id, payload = build_write_registers(0x50, reg50_value)
            await self._conn.send_packet(cmd_id, payload)

            logger.info(
                "Set modulation to %s (cmd 0x0872 mode=%d, reg 0x50=0x%04X)",
                mode,
                int(mod_mode),
                reg50_value,
            )
            if self._monitor_panel:
                self._safe_update_ui(
                    lambda: self._monitor_panel.update_status(f"Modulation: {mode}", "#00ff88")
                    if self._monitor_panel
                    else None
                )

        except KeyError:
            logger.error("Invalid modulation mode: %s", mode)
            if self._monitor_panel:
                self._safe_update_ui(
                    lambda: self._monitor_panel.update_status(
                        f"Invalid modulation: {mode}", "#ff4444"
                    )
                    if self._monitor_panel
                    else None
                )
        except Exception as e:
            logger.exception("Failed to set modulation mode")
            if self._monitor_panel:
                self._safe_update_ui(
                    lambda e=e: self._monitor_panel.update_status(
                        f"Modulation change failed: {e}", "#ff4444"
                    )
                    if self._monitor_panel
                    else None
                )

    def _on_tune_request(self, center_hz: int, switch_to_monitor: bool = True) -> None:
        """Handle tune request from other panels (e.g., Memories)."""
        if switch_to_monitor and self._tabs:
            self._tabs.active = 0  # Monitor tab
            logger.info("Switched to Monitor tab for tune request")

        # Tune to the frequency
        self._tune_to_frequency_hz(center_hz)

    def _on_tab_change(self, attr: str, old: int, new: int) -> None:  # noqa: ARG002
        """Handle tab switching."""
        tab_names = ["Monitor", "Survey", "Memories"]
        logger.info("Switched to %s tab", tab_names[new])

        # Call deactivate on old panel
        if old == 0 and self._monitor_panel:
            self._monitor_panel.on_deactivate()
        elif old == 1 and self._survey_panel:
            self._survey_panel.on_deactivate()
        elif old == 2 and self._memories_panel:
            self._memories_panel.on_deactivate()

        # Call activate on new panel
        if new == 0 and self._monitor_panel:
            self._monitor_panel.on_activate()
        elif new == 1 and self._survey_panel:
            self._survey_panel.on_activate()
        elif new == 2 and self._memories_panel:
            self._memories_panel.on_activate()

    # ========== Survey Mode Handlers ==========

    def _on_survey_start(self) -> None:
        """Handle survey start request from SurveyPanel.

        Validates connection and signals readiness to start surveying.
        """
        logger.info("Survey start request received")

        if not self._conn or not self._conn.is_connected:
            # Publish error back to Survey panel
            logger.warning("Survey start failed: not connected")
            if self._shared_state:
                self._shared_state.publish("survey_error", message="Not connected to radio")
            return

        self._survey_active = True
        # Generate a unique session ID for this survey run
        self._survey_session_id = str(uuid.uuid4())[:8]
        logger.info("Survey mode activated with session ID: %s", self._survey_session_id)

        # Signal that survey can proceed
        if self._shared_state:
            self._shared_state.publish("survey_ready")

    def _on_survey_stop(self) -> None:
        """Handle survey stop request from SurveyPanel."""
        self._survey_active = False
        logger.info("Survey mode stopped")

    def _on_survey_scan(self, center_hz: int, step_hz: int, num_steps: int) -> None:
        """Handle survey scan request from SurveyPanel.

        Sends a scan command and returns the results via event.

        Args:
            center_hz: Center frequency to scan
            step_hz: Step size in Hz
            num_steps: Number of steps
        """
        if not self._survey_active:
            return

        if not self._conn or not self._conn.is_connected:
            if self._shared_state:
                self._shared_state.publish("survey_error", message="Connection lost")
            return

        # Schedule async scan
        IOLoop.current().spawn_callback(
            lambda: self._survey_scan_async(center_hz, step_hz, num_steps)
        )

    async def _survey_scan_async(self, center_hz: int, step_hz: int, num_steps: int) -> None:
        """Async implementation of survey scan.

        Sends CMD_SCAN and waits for response, then publishes result.
        """
        if not self._conn or not self._conn.is_connected:
            return

        try:
            # Build scan parameters
            params = calculate_scan_params(
                center_hz=center_hz,
                start_hz=center_hz - (num_steps * step_hz // 2),
                end_hz=center_hz + (num_steps * step_hz // 2),
                step_hz=step_hz,
            )

            # Send scan command (use regular CMD_SCAN for survey, not adjust)
            # We need to temporarily stop the normal spectrum reading and
            # capture this specific response
            await self._conn.send_scan_command(params, use_adjust=False)

            # The response will come through the normal _on_packet_received callback
            # We need to intercept it for survey mode
            # For now, we'll use a simple approach: the next scan reply goes to survey

            # Note: This is a simplified approach. In production, you might want
            # to use a more sophisticated mechanism to route specific responses.

            # For survey mode, we rely on the fact that we control when scans are sent
            # The _on_packet_received will route to survey via _process_survey_scan_reply

            logger.debug(
                "Sent survey scan: center=%d Hz, step=%d Hz, steps=%d",
                center_hz,
                step_hz,
                num_steps,
            )

        except Exception as e:
            logger.exception("Survey scan failed")
            if self._shared_state:
                self._shared_state.publish("survey_error", message=str(e))

    def _process_survey_scan_reply(self, payload: bytes) -> None:
        """Process a CMD_SCAN_REPLY packet for survey mode.

        Parses the response and publishes results back to the Survey panel.
        """
        logger.debug("Processing survey scan reply: %d bytes", len(payload))

        if not self._survey_active:
            logger.debug("Survey not active, ignoring reply")
            return

        # Parse RSSI values from response
        rssi_values = parse_spectrum_response(payload)
        if not rssi_values:
            logger.warning("No RSSI values parsed from survey response")
            return

        # Convert RSSI to dBm
        dbm_values = [(r / 2.0) - 160.0 for r in rssi_values]

        logger.info("Survey scan result: %d points, publishing to panel", len(rssi_values))

        # Publish results to Survey panel
        if self._shared_state:
            self._shared_state.publish(
                "survey_scan_result",
                rssi_values=rssi_values,
                dbm_values=dbm_values,
            )

        logger.debug("Survey scan result published")

    def _on_persist_signal(
        self,
        frequency_hz: int,
        rssi_dbm: float,
        noise_floor_dbm: float,
        bucket_size_hz: int,
    ) -> None:
        """Handle signal persistence request from SurveyPanel.

        Persists detected signals to the database with upsert behavior:
        - New frequencies create new records
        - Existing frequencies update hit count and peak values

        Args:
            frequency_hz: Detected signal frequency in Hz
            rssi_dbm: Signal strength in dBm
            noise_floor_dbm: Noise floor at detection in dBm
            bucket_size_hz: Bucket size for frequency binning (step size)
        """
        if not self._db_engine:
            return

        try:
            with Session(self._db_engine) as session:
                # Compute bucket for lookup
                bucket_hz = SurveySignal.compute_bucket(frequency_hz, bucket_size_hz)

                # Look for existing signal in this bucket for this session
                stmt = select(SurveySignal).where(
                    SurveySignal.frequency_bucket_hz == bucket_hz,
                    SurveySignal.survey_session_id == self._survey_session_id,
                )
                existing = session.execute(stmt).scalar_one_or_none()

                if existing:
                    # Update existing record
                    existing.update_from_detection(
                        rssi_dbm=rssi_dbm,
                        noise_floor_dbm=noise_floor_dbm,
                        frequency_hz=frequency_hz,
                    )
                    logger.debug("Updated signal %d Hz, hits=%d", bucket_hz, existing.hit_count)
                else:
                    # Create new record
                    signal = SurveySignal.from_detection(
                        frequency_hz=frequency_hz,
                        bucket_size_hz=bucket_size_hz,
                        rssi_dbm=rssi_dbm,
                        noise_floor_dbm=noise_floor_dbm,
                        survey_session_id=self._survey_session_id,
                    )
                    session.add(signal)
                    logger.debug("Created new signal at %d Hz", bucket_hz)

                session.commit()

        except Exception as e:
            logger.exception("Failed to persist survey signal: %s", e)


def create_spectrum_app(
    port: str = "/dev/ttyUSB0",
    start_hz: int = DEFAULT_START_HZ,
    end_hz: int = DEFAULT_END_HZ,
    step_hz: int = DEFAULT_STEP_HZ,
    database_url: str = "sqlite:///quanshnoop.db",
) -> SpectrumApp:
    """
    Create a spectrum analyzer application.

    Args:
        port: Serial port path for radio connection
        start_hz: Starting frequency in Hz
        end_hz: Ending frequency in Hz
        step_hz: Step size in Hz
        database_url: SQLAlchemy database URL for survey persistence

    Returns:
        Configured SpectrumApp instance
    """
    return SpectrumApp(port, start_hz, end_hz, step_hz, database_url)
