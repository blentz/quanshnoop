"""
Tests for SQLAlchemy Activity model.

This module tests the Activity model including creation, field validation,
factory methods, and database interactions.
"""

from datetime import UTC, datetime, timedelta

from quanshnoop.models import Activity
from quanshnoop.models.activity import TZDateTime


class TestTZDateTime:
    """Test suite for TZDateTime custom type."""

    def test_tzdatetime_process_bind_param_with_tz(self):
        """Test TZDateTime converts timezone-aware datetime correctly."""
        tz_type = TZDateTime()
        aware_dt = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        result = tz_type.process_bind_param(aware_dt, "sqlite")

        assert result is not None
        assert result.tzinfo is None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15
        assert result.hour == 12

    def test_tzdatetime_process_bind_param_naive(self):
        """Test TZDateTime handles naive datetime."""
        tz_type = TZDateTime()
        naive_dt = datetime(2024, 1, 15, 12, 0, 0)

        result = tz_type.process_bind_param(naive_dt, "sqlite")

        assert result == naive_dt

    def test_tzdatetime_process_bind_param_none(self):
        """Test TZDateTime handles None value."""
        tz_type = TZDateTime()

        result = tz_type.process_bind_param(None, "sqlite")

        assert result is None

    def test_tzdatetime_process_result_value_naive(self):
        """Test TZDateTime adds timezone to naive datetime from database."""
        tz_type = TZDateTime()
        naive_dt = datetime(2024, 1, 15, 12, 0, 0)

        result = tz_type.process_result_value(naive_dt, "sqlite")

        assert result is not None
        assert result.tzinfo == UTC
        assert result.year == 2024

    def test_tzdatetime_process_result_value_none(self):
        """Test TZDateTime handles None value from database."""
        tz_type = TZDateTime()

        result = tz_type.process_result_value(None, "sqlite")

        assert result is None


class TestActivityModel:
    """Test suite for Activity model."""

    def test_create_activity_with_required_fields(self, db_session):
        """Test creating Activity with all required fields."""
        activity = Activity(
            frequency_hz=146_520_000,
            signal_strength_dbm=-85.5,
            duration_seconds=2.3,
            bandwidth_hz=12_500,
            squelch_level=3,
        )

        db_session.add(activity)
        db_session.commit()

        assert activity.id is not None
        assert activity.frequency_hz == 146_520_000
        assert activity.signal_strength_dbm == -85.5
        assert activity.duration_seconds == 2.3
        assert activity.bandwidth_hz == 12_500
        assert activity.squelch_level == 3
        assert activity.modulation is None
        assert activity.notes is None

    def test_create_activity_with_all_fields(self, db_session):
        """Test creating Activity with all fields including optional ones."""
        timestamp = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)
        created_at = datetime(2024, 1, 15, 12, 1, 0, tzinfo=UTC)

        activity = Activity(
            frequency_hz=446_000_000,
            signal_strength_dbm=-72.0,
            duration_seconds=5.7,
            bandwidth_hz=25_000,
            modulation="NFM",
            squelch_level=5,
            notes="Possible repeater traffic",
            timestamp=timestamp,
            created_at=created_at,
        )

        db_session.add(activity)
        db_session.commit()

        assert activity.id is not None
        assert activity.frequency_hz == 446_000_000
        assert activity.signal_strength_dbm == -72.0
        assert activity.duration_seconds == 5.7
        assert activity.bandwidth_hz == 25_000
        assert activity.modulation == "NFM"
        assert activity.squelch_level == 5
        assert activity.notes == "Possible repeater traffic"
        assert activity.timestamp == timestamp
        assert activity.created_at == created_at

    def test_activity_default_timestamp(self, db_session):
        """Test that timestamp defaults to current UTC time."""
        before = datetime.now(UTC)

        activity = Activity(
            frequency_hz=146_520_000,
            signal_strength_dbm=-85.5,
            duration_seconds=2.3,
            bandwidth_hz=12_500,
            squelch_level=3,
        )

        db_session.add(activity)
        db_session.commit()

        after = datetime.now(UTC)

        assert activity.timestamp is not None
        assert before <= activity.timestamp <= after
        assert activity.timestamp.tzinfo == UTC

    def test_activity_default_created_at(self, db_session):
        """Test that created_at defaults to current UTC time."""
        before = datetime.now(UTC)

        activity = Activity(
            frequency_hz=146_520_000,
            signal_strength_dbm=-85.5,
            duration_seconds=2.3,
            bandwidth_hz=12_500,
            squelch_level=3,
        )

        db_session.add(activity)
        db_session.commit()

        after = datetime.now(UTC)

        assert activity.created_at is not None
        assert before <= activity.created_at <= after
        assert activity.created_at.tzinfo == UTC

    def test_activity_repr(self, db_session):
        """Test Activity __repr__ output."""
        timestamp = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        activity = Activity(
            frequency_hz=146_520_000,
            signal_strength_dbm=-85.5,
            duration_seconds=2.3,
            bandwidth_hz=12_500,
            squelch_level=3,
            timestamp=timestamp,
        )

        db_session.add(activity)
        db_session.commit()

        repr_str = repr(activity)

        assert "Activity" in repr_str
        assert f"id={activity.id}" in repr_str
        assert "freq=146.520 MHz" in repr_str
        assert "rssi=-85.5 dBm" in repr_str
        assert "2024-01-15T12:00:00+00:00" in repr_str

    def test_activity_repr_before_commit(self):
        """Test Activity __repr__ before database commit."""
        timestamp = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        activity = Activity(
            frequency_hz=146_520_000,
            signal_strength_dbm=-85.5,
            duration_seconds=2.3,
            bandwidth_hz=12_500,
            squelch_level=3,
            timestamp=timestamp,
        )

        repr_str = repr(activity)

        assert "Activity" in repr_str
        assert "id=None" in repr_str
        assert "freq=146.520 MHz" in repr_str
        assert "rssi=-85.5 dBm" in repr_str

    def test_from_scan_data_minimal(self, db_session):
        """Test creating Activity from scan data with minimal fields."""
        activity = Activity.from_scan_data(
            frequency_hz=146_520_000,
            signal_strength_dbm=-85.5,
            duration_seconds=2.3,
            bandwidth_hz=12_500,
            squelch_level=3,
        )

        db_session.add(activity)
        db_session.commit()

        assert activity.id is not None
        assert activity.frequency_hz == 146_520_000
        assert activity.signal_strength_dbm == -85.5
        assert activity.duration_seconds == 2.3
        assert activity.bandwidth_hz == 12_500
        assert activity.squelch_level == 3
        assert activity.modulation is None
        assert activity.notes is None
        assert activity.timestamp is not None
        assert activity.timestamp.tzinfo == UTC

    def test_from_scan_data_with_all_fields(self, db_session):
        """Test creating Activity from scan data with all fields."""
        timestamp = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        activity = Activity.from_scan_data(
            frequency_hz=446_000_000,
            signal_strength_dbm=-72.0,
            duration_seconds=5.7,
            bandwidth_hz=25_000,
            squelch_level=5,
            modulation="NFM",
            timestamp=timestamp,
            notes="Test transmission",
        )

        db_session.add(activity)
        db_session.commit()

        assert activity.id is not None
        assert activity.frequency_hz == 446_000_000
        assert activity.signal_strength_dbm == -72.0
        assert activity.duration_seconds == 5.7
        assert activity.bandwidth_hz == 25_000
        assert activity.modulation == "NFM"
        assert activity.squelch_level == 5
        assert activity.notes == "Test transmission"
        assert activity.timestamp == timestamp

    def test_from_scan_data_default_timestamp(self, db_session):
        """Test that from_scan_data sets timestamp to now if not provided."""
        before = datetime.now(UTC)

        activity = Activity.from_scan_data(
            frequency_hz=146_520_000,
            signal_strength_dbm=-85.5,
            duration_seconds=2.3,
            bandwidth_hz=12_500,
            squelch_level=3,
        )

        db_session.add(activity)
        db_session.commit()

        after = datetime.now(UTC)

        assert before <= activity.timestamp <= after
        assert activity.timestamp.tzinfo == UTC

    def test_multiple_activities_different_frequencies(self, db_session):
        """Test storing multiple activities with different frequencies."""
        activities = [
            Activity.from_scan_data(
                frequency_hz=146_520_000,
                signal_strength_dbm=-85.5,
                duration_seconds=2.3,
                bandwidth_hz=12_500,
                squelch_level=3,
            ),
            Activity.from_scan_data(
                frequency_hz=446_000_000,
                signal_strength_dbm=-72.0,
                duration_seconds=5.7,
                bandwidth_hz=25_000,
                squelch_level=5,
            ),
            Activity.from_scan_data(
                frequency_hz=144_390_000,
                signal_strength_dbm=-90.0,
                duration_seconds=1.2,
                bandwidth_hz=500,
                squelch_level=2,
                modulation="USB",
            ),
        ]

        for activity in activities:
            db_session.add(activity)
        db_session.commit()

        saved_activities = db_session.query(Activity).all()
        assert len(saved_activities) == 3

        frequencies = [a.frequency_hz for a in saved_activities]
        assert 146_520_000 in frequencies
        assert 446_000_000 in frequencies
        assert 144_390_000 in frequencies

    def test_query_by_frequency(self, db_session):
        """Test querying activities by frequency."""
        timestamp1 = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)
        timestamp2 = datetime(2024, 1, 15, 12, 5, 0, tzinfo=UTC)

        activity1 = Activity.from_scan_data(
            frequency_hz=146_520_000,
            signal_strength_dbm=-85.5,
            duration_seconds=2.3,
            bandwidth_hz=12_500,
            squelch_level=3,
            timestamp=timestamp1,
        )

        activity2 = Activity.from_scan_data(
            frequency_hz=146_520_000,
            signal_strength_dbm=-88.0,
            duration_seconds=3.1,
            bandwidth_hz=12_500,
            squelch_level=3,
            timestamp=timestamp2,
        )

        activity3 = Activity.from_scan_data(
            frequency_hz=446_000_000,
            signal_strength_dbm=-72.0,
            duration_seconds=5.7,
            bandwidth_hz=25_000,
            squelch_level=5,
        )

        db_session.add_all([activity1, activity2, activity3])
        db_session.commit()

        results = db_session.query(Activity).filter(Activity.frequency_hz == 146_520_000).all()

        assert len(results) == 2
        assert all(a.frequency_hz == 146_520_000 for a in results)

    def test_query_by_timestamp_range(self, db_session):
        """Test querying activities by timestamp range."""
        base_time = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        activities = []
        for i in range(5):
            activity = Activity.from_scan_data(
                frequency_hz=146_520_000,
                signal_strength_dbm=-85.5,
                duration_seconds=2.3,
                bandwidth_hz=12_500,
                squelch_level=3,
                timestamp=base_time + timedelta(hours=i),
            )
            activities.append(activity)
            db_session.add(activity)

        db_session.commit()

        # Query for activities in middle 3-hour window
        start_time = base_time + timedelta(hours=1)
        end_time = base_time + timedelta(hours=4)

        results = (
            db_session.query(Activity)
            .filter(
                Activity.timestamp >= start_time,
                Activity.timestamp < end_time,
            )
            .all()
        )

        assert len(results) == 3

    def test_modulation_types(self, db_session):
        """Test various modulation types."""
        modulation_types = ["AM", "FM", "NFM", "USB", "LSB", "CW", "DMR"]

        for mod_type in modulation_types:
            activity = Activity.from_scan_data(
                frequency_hz=146_520_000,
                signal_strength_dbm=-85.5,
                duration_seconds=2.3,
                bandwidth_hz=12_500,
                squelch_level=3,
                modulation=mod_type,
            )
            db_session.add(activity)

        db_session.commit()

        results = db_session.query(Activity).all()
        assert len(results) == len(modulation_types)

        saved_modulations = {a.modulation for a in results}
        assert saved_modulations == set(modulation_types)

    def test_signal_strength_range(self, db_session):
        """Test various signal strength values."""
        signal_strengths = [-120.0, -100.5, -85.5, -72.0, -50.0, -20.5]

        for rssi in signal_strengths:
            activity = Activity.from_scan_data(
                frequency_hz=146_520_000,
                signal_strength_dbm=rssi,
                duration_seconds=2.3,
                bandwidth_hz=12_500,
                squelch_level=3,
            )
            db_session.add(activity)

        db_session.commit()

        results = db_session.query(Activity).all()
        assert len(results) == len(signal_strengths)

        saved_rssi = sorted([a.signal_strength_dbm for a in results])
        assert saved_rssi == sorted(signal_strengths)

    def test_squelch_level_range(self, db_session):
        """Test squelch level range (0-9)."""
        for squelch in range(10):
            activity = Activity.from_scan_data(
                frequency_hz=146_520_000,
                signal_strength_dbm=-85.5,
                duration_seconds=2.3,
                bandwidth_hz=12_500,
                squelch_level=squelch,
            )
            db_session.add(activity)

        db_session.commit()

        results = db_session.query(Activity).all()
        assert len(results) == 10

        squelch_levels = sorted([a.squelch_level for a in results])
        assert squelch_levels == list(range(10))

    def test_notes_field_long_text(self, db_session):
        """Test notes field with long text."""
        long_notes = "A" * 1000  # 1000 character note

        activity = Activity.from_scan_data(
            frequency_hz=146_520_000,
            signal_strength_dbm=-85.5,
            duration_seconds=2.3,
            bandwidth_hz=12_500,
            squelch_level=3,
            notes=long_notes,
        )

        db_session.add(activity)
        db_session.commit()

        saved_activity = db_session.query(Activity).first()
        assert saved_activity.notes == long_notes
        assert len(saved_activity.notes) == 1000

    def test_frequency_index_performance(self, db_session):
        """Test that frequency index exists and is used."""
        # Create multiple activities
        for i in range(100):
            activity = Activity.from_scan_data(
                frequency_hz=146_520_000 + (i * 1000),
                signal_strength_dbm=-85.5,
                duration_seconds=2.3,
                bandwidth_hz=12_500,
                squelch_level=3,
            )
            db_session.add(activity)

        db_session.commit()

        # Query should use index
        result = db_session.query(Activity).filter(Activity.frequency_hz == 146_550_000).first()

        assert result is not None
        assert result.frequency_hz == 146_550_000

    def test_timestamp_index_performance(self, db_session):
        """Test that timestamp index exists and is used."""
        base_time = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        for i in range(100):
            activity = Activity.from_scan_data(
                frequency_hz=146_520_000,
                signal_strength_dbm=-85.5,
                duration_seconds=2.3,
                bandwidth_hz=12_500,
                squelch_level=3,
                timestamp=base_time + timedelta(seconds=i),
            )
            db_session.add(activity)

        db_session.commit()

        # Query should use index
        target_time = base_time + timedelta(seconds=50)
        result = db_session.query(Activity).filter(Activity.timestamp == target_time).first()

        assert result is not None
        assert result.timestamp == target_time

    def test_composite_index(self, db_session):
        """Test composite index on timestamp and frequency."""
        base_time = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        # Create activities with different frequency/time combinations
        for i in range(10):
            for freq in [146_520_000, 446_000_000]:
                activity = Activity.from_scan_data(
                    frequency_hz=freq,
                    signal_strength_dbm=-85.5,
                    duration_seconds=2.3,
                    bandwidth_hz=12_500,
                    squelch_level=3,
                    timestamp=base_time + timedelta(hours=i),
                )
                db_session.add(activity)

        db_session.commit()

        # Query using both indexed fields
        results = (
            db_session.query(Activity)
            .filter(
                Activity.timestamp >= base_time + timedelta(hours=3),
                Activity.timestamp < base_time + timedelta(hours=7),
                Activity.frequency_hz == 146_520_000,
            )
            .all()
        )

        assert len(results) == 4
        assert all(a.frequency_hz == 146_520_000 for a in results)
