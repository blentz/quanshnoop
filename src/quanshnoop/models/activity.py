"""
SQLAlchemy model for radio activity detection records.

This module defines the Activity model for storing discovered radio transmissions
detected during frequency scanning operations. Each record captures signal metadata
including frequency, strength, duration, and modulation type.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, Index, Integer, String, Text, TypeDecorator
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import Mapped, mapped_column

from . import Base


class TZDateTime(TypeDecorator):
    """
    Timezone-aware DateTime type.

    Ensures all datetime values are stored and retrieved as UTC timezone-aware
    datetime objects, even when using SQLite which doesn't natively support
    timezone information.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(
        self, value: datetime | None, dialect: Dialect  # noqa: ARG002
    ) -> datetime | None:
        """
        Convert timezone-aware datetime to naive UTC before storing.

        Args:
            value: Datetime value to store
            dialect: SQL dialect name

        Returns:
            Naive datetime in UTC
        """
        if value is not None:
            if value.tzinfo is None:
                # Assume naive datetimes are UTC
                return value
            # Convert to UTC and make naive for storage
            return value.astimezone(UTC).replace(tzinfo=None)
        return value

    def process_result_value(
        self, value: datetime | None, dialect: Dialect  # noqa: ARG002
    ) -> datetime | None:
        """
        Convert naive UTC datetime from database to timezone-aware.

        Args:
            value: Datetime value from database
            dialect: SQL dialect name

        Returns:
            Timezone-aware datetime in UTC
        """
        if value is not None and value.tzinfo is None:
            # Add UTC timezone to naive datetime from database
            return value.replace(tzinfo=UTC)
        return value


class Activity(Base):
    """
    Radio activity detection record.

    Stores metadata about discovered radio transmissions including frequency,
    signal strength, duration, and modulation characteristics. Records are
    created automatically during scanning operations when signals exceed
    the configured squelch threshold.

    Attributes:
        id: Primary key for the activity record
        timestamp: UTC timestamp when signal was detected (indexed)
        frequency_hz: Frequency in Hertz (indexed)
        signal_strength_dbm: Received signal strength in dBm
        duration_seconds: How long the signal was active
        bandwidth_hz: Detected signal bandwidth in Hertz
        modulation: Modulation type (AM/FM/NFM/USB/LSB/etc), nullable
        squelch_level: Squelch threshold setting when signal was detected
        notes: Optional user-provided notes or annotations
        created_at: Record creation timestamp in UTC

    Example:
        >>> activity = Activity(
        ...     frequency_hz=146_520_000,
        ...     signal_strength_dbm=-85.5,
        ...     duration_seconds=2.3,
        ...     bandwidth_hz=12_500,
        ...     modulation="NFM",
        ...     squelch_level=3
        ... )
    """

    __tablename__ = "activity"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Signal detection metadata
    timestamp: Mapped[datetime] = mapped_column(
        TZDateTime(),
        index=True,
        default=lambda: datetime.now(UTC),
        comment="UTC timestamp when signal was detected",
    )

    frequency_hz: Mapped[int] = mapped_column(
        Integer,
        index=True,
        comment="Frequency in Hertz",
    )

    signal_strength_dbm: Mapped[float] = mapped_column(
        Float,
        comment="Received signal strength indicator (RSSI) in dBm",
    )

    duration_seconds: Mapped[float] = mapped_column(
        Float,
        comment="Duration signal was active in seconds",
    )

    bandwidth_hz: Mapped[int] = mapped_column(
        Integer,
        comment="Detected signal bandwidth in Hertz",
    )

    modulation: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        comment="Modulation type: AM, FM, NFM, USB, LSB, etc.",
    )

    squelch_level: Mapped[int] = mapped_column(
        Integer,
        comment="Squelch threshold setting when detected (0-9)",
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="User-provided notes or annotations",
    )

    # Record metadata
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime(),
        default=lambda: datetime.now(UTC),
        comment="Record creation timestamp in UTC",
    )

    # Composite index for common queries
    __table_args__ = (Index("ix_activity_timestamp_frequency", "timestamp", "frequency_hz"),)

    def __repr__(self) -> str:
        """
        Return string representation of Activity record.

        Returns:
            String representation showing key fields

        Example:
            >>> activity = Activity(frequency_hz=146520000, signal_strength_dbm=-85.5)
            >>> repr(activity)
            '<Activity(id=None, freq=146.520 MHz, rssi=-85.5 dBm, ts=2024-01-15 12:00:00+00:00)>'
        """
        freq_mhz = self.frequency_hz / 1_000_000
        ts_str = self.timestamp.isoformat() if self.timestamp else "None"
        return (
            f"<Activity(id={self.id}, freq={freq_mhz:.3f} MHz, "
            f"rssi={self.signal_strength_dbm} dBm, ts={ts_str})>"
        )

    @classmethod
    def from_scan_data(
        cls,
        frequency_hz: int,
        signal_strength_dbm: float,
        duration_seconds: float,
        bandwidth_hz: int,
        squelch_level: int,
        modulation: str | None = None,
        timestamp: datetime | None = None,
        notes: str | None = None,
    ) -> "Activity":
        """
        Create Activity record from scan data.

        Factory method for creating Activity instances from scanner output.
        Automatically sets timestamp to current UTC time if not provided.

        Args:
            frequency_hz: Frequency in Hertz
            signal_strength_dbm: Signal strength in dBm
            duration_seconds: Signal duration in seconds
            bandwidth_hz: Signal bandwidth in Hertz
            squelch_level: Squelch threshold (0-9)
            modulation: Modulation type (AM/FM/NFM/etc), optional
            timestamp: Detection timestamp, defaults to now()
            notes: Optional user notes

        Returns:
            New Activity instance ready to be added to session

        Example:
            >>> activity = Activity.from_scan_data(
            ...     frequency_hz=146_520_000,
            ...     signal_strength_dbm=-85.5,
            ...     duration_seconds=2.3,
            ...     bandwidth_hz=12_500,
            ...     squelch_level=3,
            ...     modulation="NFM"
            ... )
            >>> activity.frequency_hz
            146520000
        """
        if timestamp is None:
            timestamp = datetime.now(UTC)

        return cls(  # type: ignore[call-arg]
            timestamp=timestamp,
            frequency_hz=frequency_hz,
            signal_strength_dbm=signal_strength_dbm,
            duration_seconds=duration_seconds,
            bandwidth_hz=bandwidth_hz,
            modulation=modulation,
            squelch_level=squelch_level,
            notes=notes,
        )
