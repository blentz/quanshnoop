"""
Tests for activity logging of detected signals.

This module tests the ActivityLogger class including signal logging,
deduplication, batch operations, and database queries.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from quanshnoop.analyzer.detector import DetectedSignal
from quanshnoop.analyzer.logger import ActivityLogger
from quanshnoop.models import Activity


class TestActivityLoggerInit:
    """Test suite for ActivityLogger initialization."""

    def test_default_initialization(self, db_engine):
        """Test ActivityLogger with default parameters."""
        logger = ActivityLogger(db_engine)

        assert logger.engine is db_engine
        assert logger.dedup_window_seconds == 60
        assert logger.tolerance_hz == 25_000

    def test_custom_initialization(self, db_engine):
        """Test ActivityLogger with custom parameters."""
        logger = ActivityLogger(
            db_engine,
            dedup_window_seconds=120,
            tolerance_hz=50_000,
        )

        assert logger.dedup_window_seconds == 120
        assert logger.tolerance_hz == 50_000

    def test_invalid_dedup_window_negative(self, db_engine):
        """Test that negative dedup_window_seconds raises ValueError."""
        with pytest.raises(ValueError, match="dedup_window_seconds must be >= 0"):
            ActivityLogger(db_engine, dedup_window_seconds=-1)

    def test_invalid_tolerance_hz_negative(self, db_engine):
        """Test that negative tolerance_hz raises ValueError."""
        with pytest.raises(ValueError, match="tolerance_hz must be >= 0"):
            ActivityLogger(db_engine, tolerance_hz=-1)

    def test_zero_dedup_window_allowed(self, db_engine):
        """Test that zero dedup_window_seconds is allowed."""
        logger = ActivityLogger(db_engine, dedup_window_seconds=0)
        assert logger.dedup_window_seconds == 0

    def test_zero_tolerance_allowed(self, db_engine):
        """Test that zero tolerance_hz is allowed."""
        logger = ActivityLogger(db_engine, tolerance_hz=0)
        assert logger.tolerance_hz == 0

    def test_tables_created(self, db_engine):
        """Test that database tables are created on initialization."""
        ActivityLogger(db_engine)

        # Verify tables exist by attempting to query
        with Session(db_engine) as session:
            result = session.query(Activity).all()
            assert result == []


class TestActivityLoggerLogSignal:
    """Test suite for ActivityLogger.log_signal()."""

    def test_log_signal_minimal(self, db_engine):
        """Test logging signal with minimal parameters."""
        logger = ActivityLogger(db_engine)

        signal = DetectedSignal(
            frequency_hz=146_520_000,
            peak_rssi=120,
            peak_dbm=-100.0,
            bandwidth_hz=25_000,
            start_freq_hz=146_507_500,
            end_freq_hz=146_532_500,
        )

        activity = logger.log_signal(signal)

        assert activity is not None
        assert activity.id is not None
        assert activity.frequency_hz == 146_520_000
        assert activity.signal_strength_dbm == -100.0
        assert activity.duration_seconds == 0.0
        assert activity.bandwidth_hz == 25_000
        assert activity.squelch_level == 0
        assert activity.modulation is None
        assert activity.notes is None
        assert activity.timestamp.tzinfo == UTC

    def test_log_signal_with_all_parameters(self, db_engine):
        """Test logging signal with all optional parameters."""
        logger = ActivityLogger(db_engine)

        signal = DetectedSignal(
            frequency_hz=446_000_000,
            peak_rssi=150,
            peak_dbm=-85.0,
            bandwidth_hz=12_500,
            start_freq_hz=445_993_750,
            end_freq_hz=446_006_250,
        )

        timestamp = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)
        activity = logger.log_signal(
            signal,
            squelch_level=5,
            modulation="NFM",
            notes="Test signal",
            timestamp=timestamp,
        )

        assert activity is not None
        assert activity.frequency_hz == 446_000_000
        assert activity.signal_strength_dbm == -85.0
        assert activity.squelch_level == 5
        assert activity.modulation == "NFM"
        assert activity.notes == "Test signal"
        assert activity.timestamp == timestamp

    def test_log_signal_deduplication_same_frequency(self, db_engine):
        """Test that duplicate signals at same frequency are not logged."""
        logger = ActivityLogger(db_engine, dedup_window_seconds=60)

        signal = DetectedSignal(
            frequency_hz=146_520_000,
            peak_rssi=120,
            peak_dbm=-100.0,
            bandwidth_hz=25_000,
            start_freq_hz=146_507_500,
            end_freq_hz=146_532_500,
        )

        # First log should succeed
        activity1 = logger.log_signal(signal)
        assert activity1 is not None

        # Second log within dedup window should return None
        activity2 = logger.log_signal(signal)
        assert activity2 is None

    def test_log_signal_deduplication_within_tolerance(self, db_engine):
        """Test that signals within frequency tolerance are considered duplicates."""
        logger = ActivityLogger(db_engine, tolerance_hz=25_000)

        signal1 = DetectedSignal(
            frequency_hz=146_520_000,
            peak_rssi=120,
            peak_dbm=-100.0,
            bandwidth_hz=25_000,
            start_freq_hz=146_507_500,
            end_freq_hz=146_532_500,
        )

        # Second signal 20 kHz away (within tolerance)
        signal2 = DetectedSignal(
            frequency_hz=146_540_000,
            peak_rssi=125,
            peak_dbm=-98.0,
            bandwidth_hz=25_000,
            start_freq_hz=146_527_500,
            end_freq_hz=146_552_500,
        )

        activity1 = logger.log_signal(signal1)
        assert activity1 is not None

        activity2 = logger.log_signal(signal2)
        assert activity2 is None  # Within tolerance, should be duplicate

    def test_log_signal_deduplication_outside_tolerance(self, db_engine):
        """Test that signals outside frequency tolerance are logged separately."""
        logger = ActivityLogger(db_engine, tolerance_hz=25_000)

        signal1 = DetectedSignal(
            frequency_hz=146_520_000,
            peak_rssi=120,
            peak_dbm=-100.0,
            bandwidth_hz=25_000,
            start_freq_hz=146_507_500,
            end_freq_hz=146_532_500,
        )

        # Second signal 50 kHz away (outside tolerance)
        signal2 = DetectedSignal(
            frequency_hz=146_570_000,
            peak_rssi=125,
            peak_dbm=-98.0,
            bandwidth_hz=25_000,
            start_freq_hz=146_557_500,
            end_freq_hz=146_582_500,
        )

        activity1 = logger.log_signal(signal1)
        assert activity1 is not None

        activity2 = logger.log_signal(signal2)
        assert activity2 is not None  # Outside tolerance, should be logged

    def test_log_signal_deduplication_outside_time_window(self, db_engine):
        """Test that signals outside time window are logged."""
        logger = ActivityLogger(db_engine, dedup_window_seconds=60)

        signal = DetectedSignal(
            frequency_hz=146_520_000,
            peak_rssi=120,
            peak_dbm=-100.0,
            bandwidth_hz=25_000,
            start_freq_hz=146_507_500,
            end_freq_hz=146_532_500,
        )

        timestamp1 = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)
        timestamp2 = timestamp1 + timedelta(seconds=61)  # Outside window

        activity1 = logger.log_signal(signal, timestamp=timestamp1)
        assert activity1 is not None

        activity2 = logger.log_signal(signal, timestamp=timestamp2)
        assert activity2 is not None  # Outside time window, should be logged

    def test_log_signal_deduplication_at_window_boundary(self, db_engine):
        """Test deduplication at exact window boundary."""
        logger = ActivityLogger(db_engine, dedup_window_seconds=60)

        signal = DetectedSignal(
            frequency_hz=146_520_000,
            peak_rssi=120,
            peak_dbm=-100.0,
            bandwidth_hz=25_000,
            start_freq_hz=146_507_500,
            end_freq_hz=146_532_500,
        )

        timestamp1 = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)
        timestamp2 = timestamp1 + timedelta(seconds=60)  # Exactly at boundary

        activity1 = logger.log_signal(signal, timestamp=timestamp1)
        assert activity1 is not None

        activity2 = logger.log_signal(signal, timestamp=timestamp2)
        assert activity2 is None  # At boundary, should be duplicate

    def test_log_signal_cache_cleanup(self, db_engine):
        """Test that cache is cleaned of old entries."""
        logger = ActivityLogger(db_engine, dedup_window_seconds=60)

        signal1 = DetectedSignal(
            frequency_hz=146_520_000,
            peak_rssi=120,
            peak_dbm=-100.0,
            bandwidth_hz=25_000,
            start_freq_hz=146_507_500,
            end_freq_hz=146_532_500,
        )

        signal2 = DetectedSignal(
            frequency_hz=446_000_000,
            peak_rssi=120,
            peak_dbm=-100.0,
            bandwidth_hz=25_000,
            start_freq_hz=445_987_500,
            end_freq_hz=446_012_500,
        )

        timestamp1 = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)
        timestamp2 = timestamp1 + timedelta(seconds=120)

        # Log first signal
        logger.log_signal(signal1, timestamp=timestamp1)
        assert 146_520_000 in logger._recent_logs

        # Log second signal much later
        logger.log_signal(signal2, timestamp=timestamp2)

        # First signal should be cleaned from cache
        assert 146_520_000 not in logger._recent_logs
        assert 446_000_000 in logger._recent_logs


class TestActivityLoggerLogBatch:
    """Test suite for ActivityLogger.log_batch()."""

    def test_log_batch_empty(self, db_engine):
        """Test logging empty batch returns empty list."""
        logger = ActivityLogger(db_engine)

        activities = logger.log_batch([])

        assert activities == []

    def test_log_batch_single_signal(self, db_engine):
        """Test logging batch with single signal."""
        logger = ActivityLogger(db_engine)

        signals = [
            DetectedSignal(
                frequency_hz=146_520_000,
                peak_rssi=120,
                peak_dbm=-100.0,
                bandwidth_hz=25_000,
                start_freq_hz=146_507_500,
                end_freq_hz=146_532_500,
            )
        ]

        activities = logger.log_batch(signals)

        assert len(activities) == 1
        assert activities[0].frequency_hz == 146_520_000

    def test_log_batch_multiple_signals(self, db_engine):
        """Test logging batch with multiple unique signals."""
        logger = ActivityLogger(db_engine)

        signals = [
            DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500),
            DetectedSignal(446_000_000, 130, -95.0, 25_000, 445_987_500, 446_012_500),
            DetectedSignal(144_390_000, 110, -105.0, 500, 144_389_750, 144_390_250),
        ]

        activities = logger.log_batch(signals)

        assert len(activities) == 3
        frequencies = {a.frequency_hz for a in activities}
        assert frequencies == {146_520_000, 446_000_000, 144_390_000}

    def test_log_batch_with_parameters(self, db_engine):
        """Test logging batch with custom parameters."""
        logger = ActivityLogger(db_engine)

        signals = [
            DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500),
            DetectedSignal(446_000_000, 130, -95.0, 25_000, 445_987_500, 446_012_500),
        ]

        timestamp = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)
        activities = logger.log_batch(
            signals,
            squelch_level=5,
            modulation="NFM",
            timestamp=timestamp,
        )

        assert len(activities) == 2
        for activity in activities:
            assert activity.squelch_level == 5
            assert activity.modulation == "NFM"
            assert activity.timestamp == timestamp

    def test_log_batch_deduplication(self, db_engine):
        """Test that batch logging applies deduplication."""
        logger = ActivityLogger(db_engine, tolerance_hz=25_000)

        # Two signals within tolerance
        signals = [
            DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500),
            DetectedSignal(146_530_000, 125, -98.0, 25_000, 146_517_500, 146_542_500),
        ]

        activities = logger.log_batch(signals)

        # Only first signal should be logged
        assert len(activities) == 1
        assert activities[0].frequency_hz == 146_520_000

    def test_log_batch_after_single_log(self, db_engine):
        """Test batch logging after individual log applies deduplication."""
        logger = ActivityLogger(db_engine, tolerance_hz=25_000)

        # Log individual signal
        signal1 = DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500)
        logger.log_signal(signal1)

        # Batch with duplicate
        signals = [
            DetectedSignal(146_530_000, 125, -98.0, 25_000, 146_517_500, 146_542_500),
            DetectedSignal(446_000_000, 130, -95.0, 25_000, 445_987_500, 446_012_500),
        ]

        activities = logger.log_batch(signals)

        # Only second signal should be logged (first is duplicate)
        assert len(activities) == 1
        assert activities[0].frequency_hz == 446_000_000


class TestActivityLoggerGetRecent:
    """Test suite for ActivityLogger.get_recent()."""

    def test_get_recent_empty_database(self, db_engine):
        """Test get_recent on empty database returns empty list."""
        logger = ActivityLogger(db_engine)

        recent = logger.get_recent()

        assert recent == []

    def test_get_recent_default_limit(self, db_engine):
        """Test get_recent with default limit."""
        logger = ActivityLogger(db_engine)

        # Create 10 signals
        signals = [
            DetectedSignal(
                frequency_hz=146_000_000 + i * 100_000,
                peak_rssi=120,
                peak_dbm=-100.0,
                bandwidth_hz=25_000,
                start_freq_hz=146_000_000 + i * 100_000 - 12_500,
                end_freq_hz=146_000_000 + i * 100_000 + 12_500,
            )
            for i in range(10)
        ]

        logger.log_batch(signals)
        recent = logger.get_recent()

        assert len(recent) == 10

    def test_get_recent_custom_limit(self, db_engine):
        """Test get_recent with custom limit."""
        logger = ActivityLogger(db_engine)

        # Create 10 signals
        signals = [
            DetectedSignal(
                frequency_hz=146_000_000 + i * 100_000,
                peak_rssi=120,
                peak_dbm=-100.0,
                bandwidth_hz=25_000,
                start_freq_hz=146_000_000 + i * 100_000 - 12_500,
                end_freq_hz=146_000_000 + i * 100_000 + 12_500,
            )
            for i in range(10)
        ]

        logger.log_batch(signals)
        recent = logger.get_recent(limit=5)

        assert len(recent) == 5

    def test_get_recent_ordered_by_timestamp(self, db_engine):
        """Test that get_recent returns results ordered by timestamp descending."""
        logger = ActivityLogger(db_engine)

        base_time = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        # Log signals at different times
        for i in range(5):
            signal = DetectedSignal(
                frequency_hz=146_000_000 + i * 100_000,
                peak_rssi=120,
                peak_dbm=-100.0,
                bandwidth_hz=25_000,
                start_freq_hz=146_000_000 + i * 100_000 - 12_500,
                end_freq_hz=146_000_000 + i * 100_000 + 12_500,
            )
            logger.log_signal(signal, timestamp=base_time + timedelta(minutes=i))

        recent = logger.get_recent()

        # Should be ordered newest first
        assert len(recent) == 5
        for i in range(len(recent) - 1):
            assert recent[i].timestamp >= recent[i + 1].timestamp

    def test_get_recent_invalid_limit(self, db_engine):
        """Test get_recent with invalid limit raises ValueError."""
        logger = ActivityLogger(db_engine)

        with pytest.raises(ValueError, match="limit must be >= 1"):
            logger.get_recent(limit=0)


class TestActivityLoggerGetByFrequency:
    """Test suite for ActivityLogger.get_by_frequency()."""

    def test_get_by_frequency_no_matches(self, db_engine):
        """Test get_by_frequency with no matching activities."""
        logger = ActivityLogger(db_engine)

        results = logger.get_by_frequency(146_520_000)

        assert results == []

    def test_get_by_frequency_exact_match(self, db_engine):
        """Test get_by_frequency with exact frequency match."""
        logger = ActivityLogger(db_engine)

        signal = DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500)
        logger.log_signal(signal)

        results = logger.get_by_frequency(146_520_000)

        assert len(results) == 1
        assert results[0].frequency_hz == 146_520_000

    def test_get_by_frequency_within_tolerance(self, db_engine):
        """Test get_by_frequency finds activities within tolerance."""
        logger = ActivityLogger(db_engine, tolerance_hz=50_000)  # Log with 50kHz tolerance

        signal = DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500)
        logger.log_signal(signal)

        # Search with 25kHz tolerance should still find it
        results = logger.get_by_frequency(146_530_000, tolerance_hz=25_000)

        assert len(results) == 1

    def test_get_by_frequency_outside_tolerance(self, db_engine):
        """Test get_by_frequency doesn't find activities outside tolerance."""
        logger = ActivityLogger(db_engine)

        signal = DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500)
        logger.log_signal(signal)

        # Search 50kHz away with 25kHz tolerance should not find it
        results = logger.get_by_frequency(146_570_000, tolerance_hz=25_000)

        assert len(results) == 0

    def test_get_by_frequency_multiple_matches(self, db_engine):
        """Test get_by_frequency with multiple matching activities."""
        logger = ActivityLogger(db_engine, dedup_window_seconds=0)  # Disable dedup

        base_time = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        # Log same frequency at different times
        for i in range(3):
            signal = DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500)
            logger.log_signal(signal, timestamp=base_time + timedelta(minutes=i))

        results = logger.get_by_frequency(146_520_000)

        assert len(results) == 3

    def test_get_by_frequency_ordered_by_timestamp(self, db_engine):
        """Test get_by_frequency returns results ordered by timestamp descending."""
        logger = ActivityLogger(db_engine, dedup_window_seconds=0)

        base_time = datetime(2024, 1, 15, 12, 0, 0, tzinfo=UTC)

        for i in range(3):
            signal = DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500)
            logger.log_signal(signal, timestamp=base_time + timedelta(minutes=i))

        results = logger.get_by_frequency(146_520_000)

        # Should be ordered newest first
        for i in range(len(results) - 1):
            assert results[i].timestamp >= results[i + 1].timestamp

    def test_get_by_frequency_invalid_tolerance(self, db_engine):
        """Test get_by_frequency with invalid tolerance raises ValueError."""
        logger = ActivityLogger(db_engine)

        with pytest.raises(ValueError, match="tolerance_hz must be >= 0"):
            logger.get_by_frequency(146_520_000, tolerance_hz=-1)

    def test_get_by_frequency_custom_tolerance(self, db_engine):
        """Test get_by_frequency with custom tolerance parameter."""
        logger = ActivityLogger(db_engine)

        # Log signals at 146.5 MHz and 146.6 MHz (100 kHz apart)
        signal1 = DetectedSignal(146_500_000, 120, -100.0, 25_000, 146_487_500, 146_512_500)
        signal2 = DetectedSignal(146_600_000, 120, -100.0, 25_000, 146_587_500, 146_612_500)

        logger.log_signal(signal1)
        logger.log_signal(signal2)

        # Search with 50kHz tolerance should find only one
        results_narrow = logger.get_by_frequency(146_500_000, tolerance_hz=50_000)
        assert len(results_narrow) == 1

        # Search with 150kHz tolerance should find both
        results_wide = logger.get_by_frequency(146_500_000, tolerance_hz=150_000)
        assert len(results_wide) == 2


class TestActivityLoggerDeduplication:
    """Test suite for deduplication logic."""

    def test_deduplication_database_check(self, db_engine):
        """Test that deduplication checks database for previous logger instances."""
        # First logger instance
        logger1 = ActivityLogger(db_engine)
        signal = DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500)
        logger1.log_signal(signal)

        # Second logger instance (new cache, but same database)
        logger2 = ActivityLogger(db_engine)
        activity = logger2.log_signal(signal)

        # Should be detected as duplicate via database check
        assert activity is None

    def test_deduplication_frequency_boundaries(self, db_engine):
        """Test deduplication at exact tolerance boundaries."""
        logger = ActivityLogger(db_engine, tolerance_hz=25_000)

        signal1 = DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500)
        logger.log_signal(signal1)

        # Exactly at tolerance boundary (25kHz away)
        signal2 = DetectedSignal(146_545_000, 120, -100.0, 25_000, 146_532_500, 146_557_500)
        activity2 = logger.log_signal(signal2)

        # At boundary, should be duplicate
        assert activity2 is None

        # Just outside tolerance boundary (25.001kHz away)
        signal3 = DetectedSignal(146_545_001, 120, -100.0, 25_000, 146_532_501, 146_557_501)
        activity3 = logger.log_signal(signal3)

        # Just outside, should be logged
        assert activity3 is not None

    def test_zero_tolerance_deduplication(self, db_engine):
        """Test deduplication with zero frequency tolerance."""
        logger = ActivityLogger(db_engine, tolerance_hz=0)

        signal1 = DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500)
        logger.log_signal(signal1)

        # Exact same frequency should be duplicate
        signal2 = DetectedSignal(146_520_000, 125, -98.0, 25_000, 146_507_500, 146_532_500)
        activity2 = logger.log_signal(signal2)
        assert activity2 is None

        # Even 1 Hz difference should be logged
        signal3 = DetectedSignal(146_520_001, 125, -98.0, 25_000, 146_507_501, 146_532_501)
        activity3 = logger.log_signal(signal3)
        assert activity3 is not None

    def test_zero_dedup_window(self, db_engine):
        """Test that zero dedup window allows immediate re-logging."""
        logger = ActivityLogger(db_engine, dedup_window_seconds=0)

        signal = DetectedSignal(146_520_000, 120, -100.0, 25_000, 146_507_500, 146_532_500)

        # Both should be logged with zero window
        activity1 = logger.log_signal(signal)
        activity2 = logger.log_signal(signal)

        assert activity1 is not None
        assert activity2 is not None
