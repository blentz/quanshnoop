"""
SQLAlchemy models for survey mode signal detection logging.

This module defines the schema for tracking detected signals during spectrum
survey operations. It uses a two-table design:

- SurveySignal: Aggregated signal records per frequency bucket with summary
  statistics (hit count, first/last seen, peak RSSI, etc.)
- SignalDetection: Individual detection events for detailed analysis and
  location-based queries (optional, can be disabled for low-storage scenarios)

The aggregation approach bins signals by frequency bucket (configurable size)
and updates existing records on repeated detections rather than inserting new
rows. This dramatically reduces storage requirements while preserving the
information needed for survey analysis.

Example:
    >>> from quanshnoop.models.survey import SurveySignal, SignalDetection
    >>> from datetime import datetime, UTC
    >>> signal = SurveySignal(
    ...     frequency_bucket_hz=146_520_000,
    ...     bucket_size_hz=12_500,
    ...     peak_frequency_hz=146_520_000,
    ...     peak_rssi_dbm=-85.5,
    ...     last_rssi_dbm=-85.5,
    ...     noise_floor_dbm=-120.0,
    ...     snr_db=34.5,
    ...     first_seen=datetime.now(UTC),
    ...     last_seen=datetime.now(UTC),
    ...     hit_count=1,
    ... )
"""

from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from . import Base
from .activity import TZDateTime


class SurveySignal(Base):
    """
    Aggregated signal record from survey mode scanning.

    Each record represents a unique frequency bucket where signal activity
    was detected. Records are UPDATED (not inserted) on repeated detections
    at the same frequency bucket, incrementing hit_count and updating
    timestamps and peak values.

    The frequency bucket is determined by rounding the detected frequency to
    the nearest bucket_size_hz boundary. For example, with a 12.5 kHz bucket
    size, frequencies 146.518 MHz and 146.522 MHz both map to the 146.5125 MHz
    bucket.

    Attributes:
        id: Primary key
        frequency_bucket_hz: Binned center frequency in Hz (indexed)
        bucket_size_hz: Size of frequency bucket in Hz (e.g., 12500)
        peak_frequency_hz: Exact frequency of strongest detection
        peak_rssi_dbm: Highest RSSI observed in dBm
        last_rssi_dbm: Most recent RSSI in dBm
        noise_floor_dbm: Noise floor at time of peak detection
        snr_db: Signal-to-noise ratio (peak_rssi - noise_floor)
        first_seen: Timestamp of first detection (UTC)
        last_seen: Timestamp of most recent detection (UTC)
        hit_count: Number of times signal detected at this bucket
        latitude: GPS latitude of first detection (nullable)
        longitude: GPS longitude of first detection (nullable)
        survey_session_id: Optional grouping identifier for survey runs
        created_at: Record creation timestamp (UTC)
        detections: Related SignalDetection records (if logging enabled)

    Example:
        >>> signal = SurveySignal(
        ...     frequency_bucket_hz=146_520_000,
        ...     bucket_size_hz=12_500,
        ...     peak_frequency_hz=146_520_000,
        ...     peak_rssi_dbm=-85.5,
        ...     last_rssi_dbm=-85.5,
        ...     noise_floor_dbm=-120.0,
        ...     snr_db=34.5,
        ...     first_seen=datetime.now(UTC),
        ...     last_seen=datetime.now(UTC),
        ...     hit_count=1,
        ... )
        >>> signal.frequency_bucket_hz
        146520000
    """

    __tablename__ = "survey_signal"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Frequency information
    frequency_bucket_hz: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Binned center frequency in Hz",
    )
    bucket_size_hz: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Frequency bucket size in Hz",
    )
    peak_frequency_hz: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Exact frequency of strongest detection in Hz",
    )

    # Signal strength metrics (all in dBm)
    peak_rssi_dbm: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Peak RSSI observed in dBm",
    )
    last_rssi_dbm: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Most recent RSSI in dBm",
    )
    noise_floor_dbm: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Noise floor at detection in dBm",
    )
    snr_db: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Signal-to-noise ratio in dB (RSSI - noise floor)",
    )

    # Timestamps
    first_seen: Mapped[datetime] = mapped_column(
        TZDateTime(),
        nullable=False,
        comment="Timestamp of first detection (UTC)",
    )
    last_seen: Mapped[datetime] = mapped_column(
        TZDateTime(),
        nullable=False,
        index=True,
        comment="Timestamp of most recent detection (UTC)",
    )

    # Hit tracking
    hit_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Number of detections at this frequency bucket",
    )

    # GPS location (nullable - not all receivers have GPS)
    latitude: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="GPS latitude of first detection (WGS84)",
    )
    longitude: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="GPS longitude of first detection (WGS84)",
    )

    # Session grouping (optional)
    survey_session_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
        comment="Optional identifier to group signals from same survey run",
    )

    # Record metadata
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime(),
        default=lambda: datetime.now(UTC),
        nullable=False,
        comment="Record creation timestamp (UTC)",
    )

    # Relationship to individual detections
    detections: Mapped[list["SignalDetection"]] = relationship(
        "SignalDetection",
        back_populates="signal",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        # Unique constraint on frequency bucket + session (allows same freq in different sessions)
        UniqueConstraint(
            "frequency_bucket_hz",
            "survey_session_id",
            name="uq_survey_signal_freq_session",
        ),
        # Index for frequency range queries
        Index("ix_survey_signal_frequency_bucket", "frequency_bucket_hz"),
        # Index for location-based queries (bounding box)
        Index("ix_survey_signal_location", "latitude", "longitude"),
        # Constraint: latitude and longitude must both be null or both be non-null
        CheckConstraint(
            "(latitude IS NULL) = (longitude IS NULL)",
            name="ck_survey_signal_gps_complete",
        ),
    )

    def __repr__(self) -> str:
        """Return string representation of SurveySignal record."""
        freq_mhz = self.frequency_bucket_hz / 1_000_000
        return (
            f"<SurveySignal(id={self.id}, freq={freq_mhz:.4f} MHz, "
            f"peak={self.peak_rssi_dbm:.1f} dBm, hits={self.hit_count})>"
        )

    def update_from_detection(
        self,
        rssi_dbm: float,
        noise_floor_dbm: float,
        frequency_hz: int,
        timestamp: datetime | None = None,
    ) -> None:
        """
        Update signal record with new detection data.

        Called when a signal is detected again at this frequency bucket.
        Updates last_seen, hit_count, and peak values if the new detection
        is stronger.

        Args:
            rssi_dbm: RSSI of new detection in dBm
            noise_floor_dbm: Current noise floor in dBm
            frequency_hz: Exact frequency of detection
            timestamp: Detection time (defaults to now)

        Example:
            >>> signal.update_from_detection(
            ...     rssi_dbm=-80.0,
            ...     noise_floor_dbm=-118.0,
            ...     frequency_hz=146_522_000,
            ... )
            >>> signal.hit_count
            2
        """
        if timestamp is None:
            timestamp = datetime.now(UTC)

        self.last_seen = timestamp
        self.last_rssi_dbm = rssi_dbm
        self.hit_count += 1

        # Update peak if this detection is stronger
        if rssi_dbm > self.peak_rssi_dbm:
            self.peak_rssi_dbm = rssi_dbm
            self.peak_frequency_hz = frequency_hz
            self.noise_floor_dbm = noise_floor_dbm
            self.snr_db = rssi_dbm - noise_floor_dbm

    @classmethod
    def from_detection(
        cls,
        frequency_hz: int,
        bucket_size_hz: int,
        rssi_dbm: float,
        noise_floor_dbm: float,
        timestamp: datetime | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        survey_session_id: str | None = None,
    ) -> "SurveySignal":
        """
        Create a new SurveySignal from first detection.

        Factory method for creating SurveySignal instances. Computes the
        frequency bucket and SNR automatically.

        Args:
            frequency_hz: Exact detection frequency in Hz
            bucket_size_hz: Bucket size for frequency binning
            rssi_dbm: Signal strength in dBm
            noise_floor_dbm: Noise floor in dBm
            timestamp: Detection time (defaults to now)
            latitude: GPS latitude (optional)
            longitude: GPS longitude (optional)
            survey_session_id: Survey session identifier (optional)

        Returns:
            New SurveySignal instance

        Example:
            >>> signal = SurveySignal.from_detection(
            ...     frequency_hz=146_522_000,
            ...     bucket_size_hz=12_500,
            ...     rssi_dbm=-85.0,
            ...     noise_floor_dbm=-120.0,
            ...     latitude=37.7749,
            ...     longitude=-122.4194,
            ... )
            >>> signal.frequency_bucket_hz  # Binned to 12.5 kHz
            146518750
        """
        if timestamp is None:
            timestamp = datetime.now(UTC)

        # Compute frequency bucket (round to nearest bucket boundary)
        # Using floor division to get consistent bucketing
        frequency_bucket_hz = (frequency_hz // bucket_size_hz) * bucket_size_hz

        snr_db = rssi_dbm - noise_floor_dbm

        return cls(  # type: ignore[call-arg]
            frequency_bucket_hz=frequency_bucket_hz,
            bucket_size_hz=bucket_size_hz,
            peak_frequency_hz=frequency_hz,
            peak_rssi_dbm=rssi_dbm,
            last_rssi_dbm=rssi_dbm,
            noise_floor_dbm=noise_floor_dbm,
            snr_db=snr_db,
            first_seen=timestamp,
            last_seen=timestamp,
            hit_count=1,
            latitude=latitude,
            longitude=longitude,
            survey_session_id=survey_session_id,
        )

    @staticmethod
    def compute_bucket(frequency_hz: int, bucket_size_hz: int) -> int:
        """
        Compute the bucket center for a given frequency.

        Useful for lookups and deduplication checks.

        Args:
            frequency_hz: Frequency to bucket
            bucket_size_hz: Bucket size

        Returns:
            Bucket center frequency in Hz

        Example:
            >>> SurveySignal.compute_bucket(146_522_000, 12_500)
            146518750
        """
        return (frequency_hz // bucket_size_hz) * bucket_size_hz


class SignalDetection(Base):
    """
    Individual signal detection event.

    Records a single detection of a signal at a specific time and location.
    Used for detailed temporal and spatial analysis when the aggregate
    SurveySignal record is insufficient.

    This table is optional - detection logging can be disabled to reduce
    storage requirements. When enabled, a time-based throttle should be
    applied to prevent excessive row creation (e.g., max 1 record per
    frequency per 30 seconds).

    Attributes:
        id: Primary key
        signal_id: Foreign key to parent SurveySignal
        timestamp: Detection time (UTC)
        rssi_dbm: Signal strength in dBm
        noise_floor_dbm: Noise floor at detection in dBm
        snr_db: Signal-to-noise ratio in dB
        latitude: GPS latitude (nullable)
        longitude: GPS longitude (nullable)
        signal: Parent SurveySignal relationship

    Example:
        >>> detection = SignalDetection(
        ...     signal_id=1,
        ...     rssi_dbm=-85.0,
        ...     noise_floor_dbm=-120.0,
        ...     snr_db=35.0,
        ...     latitude=37.7749,
        ...     longitude=-122.4194,
        ... )
    """

    __tablename__ = "signal_detection"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Foreign key to parent signal
    signal_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("survey_signal.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Parent SurveySignal record",
    )

    # Detection metrics
    timestamp: Mapped[datetime] = mapped_column(
        TZDateTime(),
        nullable=False,
        default=lambda: datetime.now(UTC),
        index=True,
        comment="Detection timestamp (UTC)",
    )
    rssi_dbm: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="RSSI at detection in dBm",
    )
    noise_floor_dbm: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Noise floor at detection in dBm",
    )
    snr_db: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Signal-to-noise ratio in dB",
    )

    # GPS location (nullable)
    latitude: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="GPS latitude (WGS84)",
    )
    longitude: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="GPS longitude (WGS84)",
    )

    # Relationship to parent signal
    signal: Mapped["SurveySignal"] = relationship(
        "SurveySignal",
        back_populates="detections",
    )

    __table_args__ = (
        # Index for location-based queries
        Index("ix_signal_detection_location", "latitude", "longitude"),
        # Composite index for time-range queries on a signal
        Index("ix_signal_detection_signal_time", "signal_id", "timestamp"),
        # GPS completeness constraint
        CheckConstraint(
            "(latitude IS NULL) = (longitude IS NULL)",
            name="ck_signal_detection_gps_complete",
        ),
    )

    def __repr__(self) -> str:
        """Return string representation of SignalDetection record."""
        ts_str = self.timestamp.isoformat() if self.timestamp else "None"
        return (
            f"<SignalDetection(id={self.id}, signal_id={self.signal_id}, "
            f"rssi={self.rssi_dbm:.1f} dBm, ts={ts_str})>"
        )

    @classmethod
    def from_survey_data(
        cls,
        signal_id: int,
        rssi_dbm: float,
        noise_floor_dbm: float,
        timestamp: datetime | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
    ) -> "SignalDetection":
        """
        Create a SignalDetection from survey data.

        Factory method for creating detection records.

        Args:
            signal_id: Parent SurveySignal ID
            rssi_dbm: Signal strength in dBm
            noise_floor_dbm: Noise floor in dBm
            timestamp: Detection time (defaults to now)
            latitude: GPS latitude (optional)
            longitude: GPS longitude (optional)

        Returns:
            New SignalDetection instance

        Example:
            >>> detection = SignalDetection.from_survey_data(
            ...     signal_id=1,
            ...     rssi_dbm=-85.0,
            ...     noise_floor_dbm=-120.0,
            ...     latitude=37.7749,
            ...     longitude=-122.4194,
            ... )
        """
        if timestamp is None:
            timestamp = datetime.now(UTC)

        snr_db = rssi_dbm - noise_floor_dbm

        return cls(  # type: ignore[call-arg]
            signal_id=signal_id,
            timestamp=timestamp,
            rssi_dbm=rssi_dbm,
            noise_floor_dbm=noise_floor_dbm,
            snr_db=snr_db,
            latitude=latitude,
            longitude=longitude,
        )
