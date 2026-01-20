"""
Activity logging for detected signals.

This module implements logging of detected signals to the database with
deduplication to prevent logging the same signal repeatedly in a short
time window.

The logger tracks recently logged signals and prevents duplicate entries
for the same frequency within a configurable time window. This prevents
database spam from continuous scanning of active signals.

Example:
    >>> from sqlalchemy import create_engine
    >>> from quanshnoop.analyzer.detector import DetectedSignal
    >>> engine = create_engine("sqlite:///:memory:")
    >>> logger = ActivityLogger(engine)
    >>> signal = DetectedSignal(
    ...     frequency_hz=146_520_000,
    ...     peak_rssi=120,
    ...     peak_dbm=-100.0,
    ...     bandwidth_hz=25_000,
    ...     start_freq_hz=146_507_500,
    ...     end_freq_hz=146_532_500
    ... )
    >>> activity = logger.log_signal(signal)
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, and_, desc, select
from sqlalchemy.orm import Session

from quanshnoop.analyzer.detector import DetectedSignal
from quanshnoop.models import Activity, Base


class ActivityLogger:
    """
    Logs detected signals to database.

    Manages activity logging with deduplication to prevent logging the same
    signal repeatedly. Maintains an in-memory cache of recently logged
    frequencies and timestamps for fast deduplication checks.

    The deduplication algorithm uses both frequency tolerance (Hz) and time
    window (seconds) to determine if a signal is a duplicate:
    - Signals within tolerance_hz are considered the same frequency
    - Only one log entry per frequency per dedup_window_seconds

    Attributes:
        engine: SQLAlchemy database engine
        dedup_window_seconds: Time window for deduplication (default: 60)
        tolerance_hz: Frequency tolerance for matching (default: 25000)

    Example:
        >>> from sqlalchemy import create_engine
        >>> engine = create_engine("sqlite:///:memory:")
        >>> logger = ActivityLogger(engine)
        >>> logger.dedup_window_seconds
        60
    """

    def __init__(
        self,
        db_engine: Engine,
        dedup_window_seconds: int = 60,
        tolerance_hz: int = 25_000,
    ):
        """
        Initialize activity logger.

        Args:
            db_engine: SQLAlchemy database engine
            dedup_window_seconds: Deduplication time window (default: 60)
            tolerance_hz: Frequency tolerance in Hz (default: 25000)

        Raises:
            ValueError: If dedup_window_seconds < 0
            ValueError: If tolerance_hz < 0

        Example:
            >>> from sqlalchemy import create_engine
            >>> engine = create_engine("sqlite:///:memory:")
            >>> logger = ActivityLogger(engine, dedup_window_seconds=120)
            >>> logger.dedup_window_seconds
            120
        """
        if dedup_window_seconds < 0:
            raise ValueError(f"dedup_window_seconds must be >= 0, got {dedup_window_seconds}")
        if tolerance_hz < 0:
            raise ValueError(f"tolerance_hz must be >= 0, got {tolerance_hz}")

        self.engine = db_engine
        self.dedup_window_seconds = dedup_window_seconds
        self.tolerance_hz = tolerance_hz

        # Create tables if they don't exist
        Base.metadata.create_all(db_engine)

        # Cache of recently logged signals: {frequency_hz: timestamp}
        self._recent_logs: dict[int, datetime] = {}

    def log_signal(
        self,
        signal: DetectedSignal,
        squelch_level: int = 0,
        modulation: str | None = None,
        notes: str | None = None,
        timestamp: datetime | None = None,
    ) -> Activity | None:
        """
        Log a detected signal to the database.

        Creates an Activity record for the signal if it's not a duplicate.
        Deduplication checks both the in-memory cache and the database to
        ensure no duplicate entries.

        Args:
            signal: Detected signal to log
            squelch_level: Squelch threshold when detected (default: 0)
            modulation: Modulation type (AM/FM/NFM/etc), optional
            notes: Optional user notes
            timestamp: Detection timestamp, defaults to now()

        Returns:
            Created Activity record, or None if duplicate

        Example:
            >>> from sqlalchemy import create_engine
            >>> from quanshnoop.analyzer.detector import DetectedSignal
            >>> engine = create_engine("sqlite:///:memory:")
            >>> logger = ActivityLogger(engine)
            >>> signal = DetectedSignal(
            ...     frequency_hz=146_520_000,
            ...     peak_rssi=120,
            ...     peak_dbm=-100.0,
            ...     bandwidth_hz=25_000,
            ...     start_freq_hz=146_507_500,
            ...     end_freq_hz=146_532_500
            ... )
            >>> activity = logger.log_signal(signal)
            >>> activity.frequency_hz
            146520000
        """
        if timestamp is None:
            timestamp = datetime.now(UTC)

        # Check for duplicates
        if self._is_duplicate(signal.frequency_hz, timestamp):
            return None

        # Create activity record
        activity = Activity.from_scan_data(
            frequency_hz=signal.frequency_hz,
            signal_strength_dbm=signal.peak_dbm,
            duration_seconds=0.0,  # Duration tracking deferred to post-MVP
            bandwidth_hz=signal.bandwidth_hz,
            squelch_level=squelch_level,
            modulation=modulation,
            timestamp=timestamp,
            notes=notes,
        )

        # Save to database
        with Session(self.engine) as session:
            session.add(activity)
            session.commit()
            session.refresh(activity)

        # Update cache
        self._recent_logs[signal.frequency_hz] = timestamp

        # Clean old entries from cache
        self._clean_cache(timestamp)

        return activity

    def log_batch(
        self,
        signals: list[DetectedSignal],
        squelch_level: int = 0,
        modulation: str | None = None,
        timestamp: datetime | None = None,
    ) -> list[Activity]:
        """
        Log multiple signals efficiently.

        Logs a batch of signals with deduplication. More efficient than
        individual log_signal calls for multiple signals from the same scan.

        Args:
            signals: List of detected signals to log
            squelch_level: Squelch threshold when detected (default: 0)
            modulation: Modulation type for all signals, optional
            timestamp: Detection timestamp for all signals, defaults to now()

        Returns:
            List of created Activity records (excludes duplicates)

        Example:
            >>> from sqlalchemy import create_engine
            >>> from quanshnoop.analyzer.detector import DetectedSignal
            >>> engine = create_engine("sqlite:///:memory:")
            >>> logger = ActivityLogger(engine)
            >>> signals = [
            ...     DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500),
            ...     DetectedSignal(446_000_000, 100, -110.0, 25_000, 445_987_500, 446_012_500),
            ... ]
            >>> activities = logger.log_batch(signals)
            >>> len(activities)
            2
        """
        if timestamp is None:
            timestamp = datetime.now(UTC)

        activities: list[Activity] = []

        # Filter out duplicates, checking both cache and within batch
        unique_signals: list[DetectedSignal] = []
        for signal in signals:
            if not self._is_duplicate(signal.frequency_hz, timestamp):
                unique_signals.append(signal)
                # Temporarily update cache to check within batch
                self._recent_logs[signal.frequency_hz] = timestamp

        if not unique_signals:
            return []

        # Create activity records
        with Session(self.engine) as session:
            for signal in unique_signals:
                activity = Activity.from_scan_data(
                    frequency_hz=signal.frequency_hz,
                    signal_strength_dbm=signal.peak_dbm,
                    duration_seconds=0.0,
                    bandwidth_hz=signal.bandwidth_hz,
                    squelch_level=squelch_level,
                    modulation=modulation,
                    timestamp=timestamp,
                )
                session.add(activity)
                activities.append(activity)

            session.commit()

            # Refresh all activities to get IDs
            for activity in activities:
                session.refresh(activity)

        # Clean old entries from cache
        self._clean_cache(timestamp)

        return activities

    def get_recent(self, limit: int = 100) -> list[Activity]:
        """
        Get recent activity records.

        Retrieves the most recent activity records, ordered by timestamp
        descending (newest first).

        Args:
            limit: Maximum number of records to return (default: 100)

        Returns:
            List of Activity records, newest first

        Raises:
            ValueError: If limit < 1

        Example:
            >>> from sqlalchemy import create_engine
            >>> engine = create_engine("sqlite:///:memory:")
            >>> logger = ActivityLogger(engine)
            >>> recent = logger.get_recent(limit=50)
            >>> len(recent) <= 50
            True
        """
        if limit < 1:
            raise ValueError(f"limit must be >= 1, got {limit}")

        with Session(self.engine) as session:
            stmt = select(Activity).order_by(desc(Activity.timestamp)).limit(limit)
            result = session.execute(stmt)
            activities = list(result.scalars().all())

        return activities

    def get_by_frequency(
        self, freq_hz: int, tolerance_hz: int = 25_000
    ) -> list[Activity]:
        """
        Get activity near a specific frequency.

        Retrieves all activity records within tolerance_hz of the specified
        frequency, ordered by timestamp descending.

        Args:
            freq_hz: Center frequency in Hz
            tolerance_hz: Frequency tolerance in Hz (default: 25000)

        Returns:
            List of Activity records near the frequency, newest first

        Raises:
            ValueError: If tolerance_hz < 0

        Example:
            >>> from sqlalchemy import create_engine
            >>> engine = create_engine("sqlite:///:memory:")
            >>> logger = ActivityLogger(engine)
            >>> activities = logger.get_by_frequency(146_520_000, tolerance_hz=50_000)
            >>> all(146_470_000 <= a.frequency_hz <= 146_570_000 for a in activities)
            True
        """
        if tolerance_hz < 0:
            raise ValueError(f"tolerance_hz must be >= 0, got {tolerance_hz}")

        min_freq = freq_hz - tolerance_hz
        max_freq = freq_hz + tolerance_hz

        with Session(self.engine) as session:
            stmt = (
                select(Activity)
                .where(
                    and_(
                        Activity.frequency_hz >= min_freq,
                        Activity.frequency_hz <= max_freq,
                    )
                )
                .order_by(desc(Activity.timestamp))
            )
            result = session.execute(stmt)
            activities = list(result.scalars().all())

        return activities

    def _is_duplicate(self, frequency_hz: int, timestamp: datetime) -> bool:
        """
        Check if signal is a duplicate.

        Checks both the in-memory cache and the database to determine if
        a signal at this frequency was recently logged.

        Args:
            frequency_hz: Signal frequency in Hz
            timestamp: Current timestamp

        Returns:
            True if signal is a duplicate, False otherwise
        """
        # Check in-memory cache first (fast path)
        cutoff_time = timestamp - timedelta(seconds=self.dedup_window_seconds)

        for cached_freq, cached_time in self._recent_logs.items():
            # Check if within frequency tolerance and time window
            if (
                abs(cached_freq - frequency_hz) <= self.tolerance_hz
                and cached_time >= cutoff_time
            ):
                return True

        # Check database for recent activity (slower path)
        # This catches duplicates from previous logger instances
        min_freq = frequency_hz - self.tolerance_hz
        max_freq = frequency_hz + self.tolerance_hz

        with Session(self.engine) as session:
            stmt = (
                select(Activity)
                .where(
                    and_(
                        Activity.frequency_hz >= min_freq,
                        Activity.frequency_hz <= max_freq,
                        Activity.timestamp >= cutoff_time,
                    )
                )
                .limit(1)
            )
            result = session.execute(stmt)
            activity = result.scalar_one_or_none()

        return activity is not None

    def _clean_cache(self, current_time: datetime) -> None:
        """
        Remove old entries from the deduplication cache.

        Keeps cache size manageable by removing entries older than the
        deduplication window.

        Args:
            current_time: Current timestamp for comparison
        """
        cutoff_time = current_time - timedelta(seconds=self.dedup_window_seconds)

        # Remove entries older than cutoff
        frequencies_to_remove = [
            freq for freq, timestamp in self._recent_logs.items() if timestamp < cutoff_time
        ]

        for freq in frequencies_to_remove:
            del self._recent_logs[freq]
