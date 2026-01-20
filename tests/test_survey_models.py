"""
Tests for survey mode signal detection models.

Tests the SurveySignal and SignalDetection models including creation,
factory methods, updates, constraints, and common query patterns.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError

from quanshnoop.models import SignalDetection, SurveySignal


class TestSurveySignal:
    """Test suite for SurveySignal model."""

    def test_create_survey_signal_minimal(self, db_session):
        """Test creating SurveySignal with required fields."""
        now = datetime.now(UTC)
        signal = SurveySignal(
            frequency_bucket_hz=146_520_000,
            bucket_size_hz=12_500,
            peak_frequency_hz=146_520_000,
            peak_rssi_dbm=-85.5,
            last_rssi_dbm=-85.5,
            noise_floor_dbm=-120.0,
            snr_db=34.5,
            first_seen=now,
            last_seen=now,
            hit_count=1,
        )

        db_session.add(signal)
        db_session.commit()

        assert signal.id is not None
        assert signal.frequency_bucket_hz == 146_520_000
        assert signal.latitude is None
        assert signal.longitude is None
        assert signal.survey_session_id is None

    def test_create_survey_signal_with_gps(self, db_session):
        """Test creating SurveySignal with GPS coordinates."""
        now = datetime.now(UTC)
        signal = SurveySignal(
            frequency_bucket_hz=146_520_000,
            bucket_size_hz=12_500,
            peak_frequency_hz=146_520_000,
            peak_rssi_dbm=-85.5,
            last_rssi_dbm=-85.5,
            noise_floor_dbm=-120.0,
            snr_db=34.5,
            first_seen=now,
            last_seen=now,
            hit_count=1,
            latitude=37.7749,
            longitude=-122.4194,
        )

        db_session.add(signal)
        db_session.commit()

        assert signal.latitude == 37.7749
        assert signal.longitude == -122.4194

    def test_gps_constraint_both_null_ok(self, db_session):
        """Test that both lat/lon null is allowed."""
        now = datetime.now(UTC)
        signal = SurveySignal(
            frequency_bucket_hz=146_520_000,
            bucket_size_hz=12_500,
            peak_frequency_hz=146_520_000,
            peak_rssi_dbm=-85.5,
            last_rssi_dbm=-85.5,
            noise_floor_dbm=-120.0,
            snr_db=34.5,
            first_seen=now,
            last_seen=now,
            hit_count=1,
            latitude=None,
            longitude=None,
        )

        db_session.add(signal)
        db_session.commit()
        assert signal.id is not None

    def test_gps_constraint_rejects_partial_lat_only(self, db_session):
        """Test that latitude without longitude is rejected."""
        now = datetime.now(UTC)
        signal = SurveySignal(
            frequency_bucket_hz=146_520_000,
            bucket_size_hz=12_500,
            peak_frequency_hz=146_520_000,
            peak_rssi_dbm=-85.5,
            last_rssi_dbm=-85.5,
            noise_floor_dbm=-120.0,
            snr_db=34.5,
            first_seen=now,
            last_seen=now,
            hit_count=1,
            latitude=37.7749,
            longitude=None,
        )

        db_session.add(signal)
        with pytest.raises(IntegrityError):
            db_session.commit()

    def test_gps_constraint_rejects_partial_lon_only(self, db_session):
        """Test that longitude without latitude is rejected."""
        now = datetime.now(UTC)
        signal = SurveySignal(
            frequency_bucket_hz=146_520_000,
            bucket_size_hz=12_500,
            peak_frequency_hz=146_520_000,
            peak_rssi_dbm=-85.5,
            last_rssi_dbm=-85.5,
            noise_floor_dbm=-120.0,
            snr_db=34.5,
            first_seen=now,
            last_seen=now,
            hit_count=1,
            latitude=None,
            longitude=-122.4194,
        )

        db_session.add(signal)
        with pytest.raises(IntegrityError):
            db_session.commit()

    def test_from_detection_factory(self, db_session):
        """Test creating SurveySignal via factory method."""
        signal = SurveySignal.from_detection(
            frequency_hz=146_522_500,  # Will be bucketed
            bucket_size_hz=12_500,
            rssi_dbm=-85.0,
            noise_floor_dbm=-120.0,
            latitude=37.7749,
            longitude=-122.4194,
            survey_session_id="survey-001",
        )

        db_session.add(signal)
        db_session.commit()

        # Check frequency was bucketed correctly (floor division)
        # 146522500 // 12500 = 11721, 11721 * 12500 = 146512500
        assert signal.frequency_bucket_hz == 146_512_500
        assert signal.peak_frequency_hz == 146_522_500  # Original preserved
        assert signal.snr_db == 35.0  # -85 - (-120)
        assert signal.hit_count == 1

    def test_compute_bucket_static_method(self):
        """Test the compute_bucket static method."""
        # 12.5 kHz bucket (floor division behavior)
        assert SurveySignal.compute_bucket(146_522_500, 12_500) == 146_512_500
        assert SurveySignal.compute_bucket(146_520_000, 12_500) == 146_512_500
        assert SurveySignal.compute_bucket(146_512_500, 12_500) == 146_512_500
        # Edge case: frequency exactly at bucket boundary
        assert SurveySignal.compute_bucket(146_525_000, 12_500) == 146_525_000

        # 25 kHz bucket
        assert SurveySignal.compute_bucket(146_522_500, 25_000) == 146_500_000
        assert SurveySignal.compute_bucket(146_520_000, 25_000) == 146_500_000
        assert SurveySignal.compute_bucket(146_525_000, 25_000) == 146_525_000

    def test_update_from_detection(self, db_session):
        """Test updating signal with new detection."""
        signal = SurveySignal.from_detection(
            frequency_hz=146_520_000,
            bucket_size_hz=12_500,
            rssi_dbm=-90.0,
            noise_floor_dbm=-120.0,
        )
        db_session.add(signal)
        db_session.commit()

        original_first_seen = signal.first_seen
        original_hit_count = signal.hit_count

        # Simulate second detection (weaker signal)
        signal.update_from_detection(
            rssi_dbm=-95.0,
            noise_floor_dbm=-118.0,
            frequency_hz=146_521_000,
        )
        db_session.commit()

        assert signal.hit_count == original_hit_count + 1
        assert signal.first_seen == original_first_seen  # Unchanged
        assert signal.last_seen > original_first_seen
        assert signal.last_rssi_dbm == -95.0
        # Peak should still be original (stronger)
        assert signal.peak_rssi_dbm == -90.0

    def test_update_from_detection_stronger_signal(self, db_session):
        """Test that stronger detection updates peak values."""
        signal = SurveySignal.from_detection(
            frequency_hz=146_520_000,
            bucket_size_hz=12_500,
            rssi_dbm=-90.0,
            noise_floor_dbm=-120.0,
        )
        db_session.add(signal)
        db_session.commit()

        # Simulate stronger detection
        signal.update_from_detection(
            rssi_dbm=-80.0,  # Stronger
            noise_floor_dbm=-115.0,
            frequency_hz=146_522_000,
        )
        db_session.commit()

        assert signal.peak_rssi_dbm == -80.0
        assert signal.peak_frequency_hz == 146_522_000
        assert signal.noise_floor_dbm == -115.0
        assert signal.snr_db == 35.0  # -80 - (-115)

    def test_unique_constraint_same_session(self, db_session):
        """Test unique constraint prevents duplicate freq+session."""
        now = datetime.now(UTC)

        signal1 = SurveySignal(
            frequency_bucket_hz=146_520_000,
            bucket_size_hz=12_500,
            peak_frequency_hz=146_520_000,
            peak_rssi_dbm=-85.5,
            last_rssi_dbm=-85.5,
            noise_floor_dbm=-120.0,
            snr_db=34.5,
            first_seen=now,
            last_seen=now,
            hit_count=1,
            survey_session_id="session-1",
        )
        db_session.add(signal1)
        db_session.commit()

        signal2 = SurveySignal(
            frequency_bucket_hz=146_520_000,  # Same frequency
            bucket_size_hz=12_500,
            peak_frequency_hz=146_520_000,
            peak_rssi_dbm=-90.0,
            last_rssi_dbm=-90.0,
            noise_floor_dbm=-120.0,
            snr_db=30.0,
            first_seen=now,
            last_seen=now,
            hit_count=1,
            survey_session_id="session-1",  # Same session
        )
        db_session.add(signal2)

        with pytest.raises(IntegrityError):
            db_session.commit()

    def test_unique_constraint_different_sessions_ok(self, db_session):
        """Test same frequency allowed in different sessions."""
        now = datetime.now(UTC)

        signal1 = SurveySignal(
            frequency_bucket_hz=146_520_000,
            bucket_size_hz=12_500,
            peak_frequency_hz=146_520_000,
            peak_rssi_dbm=-85.5,
            last_rssi_dbm=-85.5,
            noise_floor_dbm=-120.0,
            snr_db=34.5,
            first_seen=now,
            last_seen=now,
            hit_count=1,
            survey_session_id="session-1",
        )

        signal2 = SurveySignal(
            frequency_bucket_hz=146_520_000,  # Same frequency
            bucket_size_hz=12_500,
            peak_frequency_hz=146_520_000,
            peak_rssi_dbm=-90.0,
            last_rssi_dbm=-90.0,
            noise_floor_dbm=-120.0,
            snr_db=30.0,
            first_seen=now,
            last_seen=now,
            hit_count=1,
            survey_session_id="session-2",  # Different session
        )

        db_session.add(signal1)
        db_session.add(signal2)
        db_session.commit()

        assert signal1.id is not None
        assert signal2.id is not None
        assert signal1.id != signal2.id

    def test_repr(self, db_session):
        """Test SurveySignal __repr__ output."""
        signal = SurveySignal.from_detection(
            frequency_hz=146_520_000,
            bucket_size_hz=12_500,
            rssi_dbm=-85.5,
            noise_floor_dbm=-120.0,
        )
        db_session.add(signal)
        db_session.commit()

        repr_str = repr(signal)
        assert "SurveySignal" in repr_str
        assert "146.5" in repr_str  # MHz
        assert "-85.5" in repr_str  # peak dBm
        assert "hits=1" in repr_str


class TestSignalDetection:
    """Test suite for SignalDetection model."""

    def test_create_detection(self, db_session):
        """Test creating SignalDetection linked to SurveySignal."""
        # Create parent signal first
        signal = SurveySignal.from_detection(
            frequency_hz=146_520_000,
            bucket_size_hz=12_500,
            rssi_dbm=-85.0,
            noise_floor_dbm=-120.0,
        )
        db_session.add(signal)
        db_session.commit()

        # Create detection
        detection = SignalDetection.from_survey_data(
            signal_id=signal.id,
            rssi_dbm=-85.0,
            noise_floor_dbm=-120.0,
            latitude=37.7749,
            longitude=-122.4194,
        )
        db_session.add(detection)
        db_session.commit()

        assert detection.id is not None
        assert detection.signal_id == signal.id
        assert detection.snr_db == 35.0

    def test_detection_relationship(self, db_session):
        """Test bidirectional relationship between signal and detections."""
        signal = SurveySignal.from_detection(
            frequency_hz=146_520_000,
            bucket_size_hz=12_500,
            rssi_dbm=-85.0,
            noise_floor_dbm=-120.0,
        )
        db_session.add(signal)
        db_session.commit()

        detection1 = SignalDetection.from_survey_data(
            signal_id=signal.id,
            rssi_dbm=-85.0,
            noise_floor_dbm=-120.0,
        )
        detection2 = SignalDetection.from_survey_data(
            signal_id=signal.id,
            rssi_dbm=-88.0,
            noise_floor_dbm=-118.0,
        )
        db_session.add_all([detection1, detection2])
        db_session.commit()

        # Access detections through signal
        db_session.refresh(signal)
        assert len(signal.detections) == 2

        # Access signal through detection
        assert detection1.signal.id == signal.id

    def test_cascade_delete(self, db_session):
        """Test that deleting signal cascades to detections."""
        signal = SurveySignal.from_detection(
            frequency_hz=146_520_000,
            bucket_size_hz=12_500,
            rssi_dbm=-85.0,
            noise_floor_dbm=-120.0,
        )
        db_session.add(signal)
        db_session.commit()

        detection = SignalDetection.from_survey_data(
            signal_id=signal.id,
            rssi_dbm=-85.0,
            noise_floor_dbm=-120.0,
        )
        db_session.add(detection)
        db_session.commit()

        detection_id = detection.id

        # Delete parent signal
        db_session.delete(signal)
        db_session.commit()

        # Detection should be gone
        result = db_session.get(SignalDetection, detection_id)
        assert result is None


class TestSurveyQueries:
    """Test common query patterns for survey models."""

    @pytest.fixture
    def populated_session(self, db_session):
        """Create a session with sample survey data."""
        base_time = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        # Create signals at various frequencies
        signals = [
            SurveySignal.from_detection(
                frequency_hz=146_520_000,
                bucket_size_hz=12_500,
                rssi_dbm=-85.0,
                noise_floor_dbm=-120.0,
                timestamp=base_time,
                latitude=37.77,
                longitude=-122.42,
                survey_session_id="survey-1",
            ),
            SurveySignal.from_detection(
                frequency_hz=146_580_000,
                bucket_size_hz=12_500,
                rssi_dbm=-92.0,
                noise_floor_dbm=-118.0,
                timestamp=base_time + timedelta(minutes=5),
                latitude=37.78,
                longitude=-122.43,
                survey_session_id="survey-1",
            ),
            SurveySignal.from_detection(
                frequency_hz=147_000_000,
                bucket_size_hz=12_500,
                rssi_dbm=-78.0,
                noise_floor_dbm=-115.0,
                timestamp=base_time + timedelta(minutes=10),
                latitude=37.79,
                longitude=-122.44,
                survey_session_id="survey-1",
            ),
            SurveySignal.from_detection(
                frequency_hz=446_000_000,
                bucket_size_hz=12_500,
                rssi_dbm=-95.0,
                noise_floor_dbm=-122.0,
                timestamp=base_time + timedelta(hours=1),
                survey_session_id="survey-1",
            ),
        ]

        # Update some signals with more hits (provide explicit timestamps within the base window)
        signals[0].update_from_detection(
            -82.0, -119.0, 146_521_000, base_time + timedelta(minutes=2)
        )
        signals[0].update_from_detection(
            -88.0, -121.0, 146_519_000, base_time + timedelta(minutes=3)
        )
        signals[2].update_from_detection(
            -75.0, -114.0, 147_001_000, base_time + timedelta(minutes=12)
        )

        for sig in signals:
            db_session.add(sig)

        # Add some individual detections
        # Note: Using relationship append instead of signal_id directly
        for sig in signals[:3]:
            for i in range(3):
                det = SignalDetection(
                    rssi_dbm=sig.peak_rssi_dbm - i,
                    noise_floor_dbm=sig.noise_floor_dbm,
                    snr_db=(sig.peak_rssi_dbm - i) - sig.noise_floor_dbm,
                    latitude=sig.latitude + i * 0.001 if sig.latitude else None,
                    longitude=sig.longitude - i * 0.001 if sig.longitude else None,
                )
                sig.detections.append(det)

        db_session.commit()

        return db_session

    def test_query_by_frequency_range(self, populated_session):
        """Query signals in a frequency range."""
        # Find signals in 2m band (144-148 MHz)
        stmt = (
            select(SurveySignal)
            .where(
                and_(
                    SurveySignal.frequency_bucket_hz >= 144_000_000,
                    SurveySignal.frequency_bucket_hz <= 148_000_000,
                )
            )
            .order_by(SurveySignal.frequency_bucket_hz)
        )

        results = list(populated_session.execute(stmt).scalars())

        assert len(results) == 3
        assert all(144_000_000 <= r.frequency_bucket_hz <= 148_000_000 for r in results)

    def test_query_by_signal_strength(self, populated_session):
        """Query signals above a strength threshold."""
        # Find strong signals (> -90 dBm)
        stmt = (
            select(SurveySignal)
            .where(SurveySignal.peak_rssi_dbm > -90.0)
            .order_by(SurveySignal.peak_rssi_dbm.desc())
        )

        results = list(populated_session.execute(stmt).scalars())

        assert len(results) == 2
        assert results[0].peak_rssi_dbm > results[1].peak_rssi_dbm

    def test_query_by_time_range(self, populated_session):
        """Query signals detected within a time window."""
        base_time = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        stmt = select(SurveySignal).where(
            and_(
                SurveySignal.last_seen >= base_time,
                SurveySignal.last_seen <= base_time + timedelta(minutes=30),
            )
        )

        results = list(populated_session.execute(stmt).scalars())

        assert len(results) == 3  # Excludes the one at +1 hour

    def test_query_by_location_bounding_box(self, populated_session):
        """Query signals within a geographic bounding box."""
        # Find signals in San Francisco area
        stmt = select(SurveySignal).where(
            and_(
                SurveySignal.latitude >= 37.77,
                SurveySignal.latitude <= 37.80,
                SurveySignal.longitude >= -122.45,
                SurveySignal.longitude <= -122.41,
            )
        )

        results = list(populated_session.execute(stmt).scalars())

        assert len(results) == 3  # All signals with GPS
        assert all(r.latitude is not None for r in results)

    def test_query_most_active_signals(self, populated_session):
        """Query signals with highest hit counts."""
        stmt = select(SurveySignal).order_by(SurveySignal.hit_count.desc()).limit(3)

        results = list(populated_session.execute(stmt).scalars())

        assert len(results) == 3
        assert results[0].hit_count >= results[1].hit_count

    def test_query_recently_active(self, populated_session):
        """Query signals active within last N minutes."""
        cutoff = datetime(2024, 1, 15, 12, 15, 0, tzinfo=UTC)

        stmt = (
            select(SurveySignal)
            .where(SurveySignal.last_seen >= cutoff)
            .order_by(SurveySignal.last_seen.desc())
        )

        results = list(populated_session.execute(stmt).scalars())

        assert all(r.last_seen >= cutoff for r in results)

    def test_query_signals_without_gps(self, populated_session):
        """Query signals that don't have GPS data."""
        stmt = select(SurveySignal).where(SurveySignal.latitude.is_(None))

        results = list(populated_session.execute(stmt).scalars())

        assert len(results) == 1  # UHF signal without GPS
        assert results[0].frequency_bucket_hz == 446_000_000

    def test_query_detections_at_location(self, populated_session):
        """Query individual detections at a specific location."""
        # Find all detections in small area
        stmt = select(SignalDetection).where(
            and_(
                SignalDetection.latitude >= 37.77,
                SignalDetection.latitude <= 37.775,
                SignalDetection.longitude >= -122.425,
                SignalDetection.longitude <= -122.42,
            )
        )

        results = list(populated_session.execute(stmt).scalars())

        # Should find detections from the first signal
        assert len(results) > 0

    def test_query_detection_history_for_signal(self, populated_session):
        """Query detection history for a specific signal."""
        # Get the first signal
        signal = populated_session.execute(select(SurveySignal).limit(1)).scalar()

        # Query its detections
        stmt = (
            select(SignalDetection)
            .where(SignalDetection.signal_id == signal.id)
            .order_by(SignalDetection.timestamp)
        )

        results = list(populated_session.execute(stmt).scalars())

        assert len(results) == 3
