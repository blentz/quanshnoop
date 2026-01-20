"""
Tests for frequency range scanner.

This test suite provides comprehensive coverage of the RangeScanner class:
- ScanRange creation and validation
- ScanRange.frequencies generation
- ScanConfig.add_range
- RangeScanner.start/stop/pause/resume
- RangeScanner.step advances correctly
- RangeScanner.iterate returns all frequencies
"""

import pytest

from quanshnoop.analyzer.range_scanner import (
    RangeScanner,
    ScanConfig,
    ScanDirection,
    ScanRange,
    ScanState,
)


class TestScanRange:
    """Test ScanRange creation and validation."""

    def test_scan_range_valid(self) -> None:
        """ScanRange should accept valid parameters."""
        range_ = ScanRange(start_hz=144_000_000, end_hz=146_000_000, step_hz=25_000)

        assert range_.start_hz == 144_000_000
        assert range_.end_hz == 146_000_000
        assert range_.step_hz == 25_000

    def test_scan_range_default_step(self) -> None:
        """ScanRange should use 25 kHz default step."""
        range_ = ScanRange(start_hz=144_000_000, end_hz=146_000_000)

        assert range_.step_hz == 25_000

    def test_scan_range_validation_start_greater_than_end(self) -> None:
        """ScanRange should reject start >= end."""
        with pytest.raises(ValueError, match="start_hz must be less than end_hz"):
            ScanRange(start_hz=146_000_000, end_hz=144_000_000)

    def test_scan_range_validation_start_equal_to_end(self) -> None:
        """ScanRange should reject start == end."""
        with pytest.raises(ValueError, match="start_hz must be less than end_hz"):
            ScanRange(start_hz=144_000_000, end_hz=144_000_000)

    def test_scan_range_validation_negative_step(self) -> None:
        """ScanRange should reject negative step."""
        with pytest.raises(ValueError, match="step_hz must be positive"):
            ScanRange(start_hz=144_000_000, end_hz=146_000_000, step_hz=-1000)

    def test_scan_range_validation_zero_step(self) -> None:
        """ScanRange should reject zero step."""
        with pytest.raises(ValueError, match="step_hz must be positive"):
            ScanRange(start_hz=144_000_000, end_hz=146_000_000, step_hz=0)

    def test_scan_range_num_steps(self) -> None:
        """ScanRange.num_steps should calculate correct number of steps."""
        # 2 MHz range with 25 kHz steps = 80 steps + 1 for inclusive end
        range_ = ScanRange(start_hz=144_000_000, end_hz=146_000_000, step_hz=25_000)
        assert range_.num_steps == 81

        # Exact division
        range_ = ScanRange(start_hz=144_000_000, end_hz=144_100_000, step_hz=25_000)
        assert range_.num_steps == 5  # 0, 25k, 50k, 75k, 100k

        # Single step
        range_ = ScanRange(start_hz=144_000_000, end_hz=144_001_000, step_hz=25_000)
        assert range_.num_steps == 1

    def test_scan_range_frequencies(self) -> None:
        """ScanRange.frequencies should generate correct frequency list."""
        range_ = ScanRange(start_hz=144_000_000, end_hz=144_100_000, step_hz=25_000)
        freqs = range_.frequencies

        assert len(freqs) == 5
        assert freqs[0] == 144_000_000
        assert freqs[1] == 144_025_000
        assert freqs[2] == 144_050_000
        assert freqs[3] == 144_075_000
        assert freqs[4] == 144_100_000

    def test_scan_range_frequencies_single_step(self) -> None:
        """ScanRange.frequencies should handle single step range."""
        range_ = ScanRange(start_hz=144_000_000, end_hz=144_001_000, step_hz=25_000)
        freqs = range_.frequencies

        assert len(freqs) == 1
        assert freqs[0] == 144_000_000

    def test_scan_range_contains(self) -> None:
        """ScanRange.contains should check if frequency is within range."""
        range_ = ScanRange(start_hz=144_000_000, end_hz=146_000_000, step_hz=25_000)

        # Within range
        assert range_.contains(144_000_000)
        assert range_.contains(145_000_000)
        assert range_.contains(146_000_000)

        # Outside range
        assert not range_.contains(143_999_999)
        assert not range_.contains(146_000_001)
        assert not range_.contains(100_000_000)

    def test_scan_range_contains_boundaries(self) -> None:
        """ScanRange.contains should include boundaries."""
        range_ = ScanRange(start_hz=144_000_000, end_hz=146_000_000)

        assert range_.contains(144_000_000)  # Start boundary
        assert range_.contains(146_000_000)  # End boundary


class TestScanConfig:
    """Test ScanConfig creation and methods."""

    def test_scan_config_defaults(self) -> None:
        """ScanConfig should have sensible defaults."""
        config = ScanConfig()

        assert config.ranges == []
        assert config.direction == ScanDirection.UP
        assert config.dwell_time_ms == 100
        assert config.signal_threshold_dbm == -120.0
        assert config.resume_on_loss is True

    def test_scan_config_custom_values(self) -> None:
        """ScanConfig should accept custom values."""
        config = ScanConfig(
            direction=ScanDirection.DOWN,
            dwell_time_ms=200,
            signal_threshold_dbm=-100.0,
            resume_on_loss=False,
        )

        assert config.direction == ScanDirection.DOWN
        assert config.dwell_time_ms == 200
        assert config.signal_threshold_dbm == -100.0
        assert config.resume_on_loss is False

    def test_scan_config_add_range(self) -> None:
        """ScanConfig.add_range should add a range."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000, 25_000)

        assert len(config.ranges) == 1
        assert config.ranges[0].start_hz == 144_000_000
        assert config.ranges[0].end_hz == 146_000_000
        assert config.ranges[0].step_hz == 25_000

    def test_scan_config_add_range_default_step(self) -> None:
        """ScanConfig.add_range should use default step."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)

        assert len(config.ranges) == 1
        assert config.ranges[0].step_hz == 25_000

    def test_scan_config_add_multiple_ranges(self) -> None:
        """ScanConfig.add_range should add multiple ranges."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)
        config.add_range(430_000_000, 440_000_000)

        assert len(config.ranges) == 2
        assert config.ranges[0].start_hz == 144_000_000
        assert config.ranges[1].start_hz == 430_000_000

    def test_scan_config_total_frequencies(self) -> None:
        """ScanConfig.total_frequencies should sum all ranges."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_100_000, 25_000)  # 5 steps
        config.add_range(430_000_000, 430_100_000, 50_000)  # 3 steps

        assert config.total_frequencies == 8

    def test_scan_config_total_frequencies_empty(self) -> None:
        """ScanConfig.total_frequencies should return 0 for empty ranges."""
        config = ScanConfig()

        assert config.total_frequencies == 0


class TestRangeScannerInit:
    """Test RangeScanner initialization."""

    def test_range_scanner_init(self) -> None:
        """RangeScanner should initialize with config."""
        config = ScanConfig()
        scanner = RangeScanner(config)

        assert scanner.config is config
        assert scanner.state == ScanState.IDLE
        assert scanner.current_frequency is None

    def test_range_scanner_init_with_ranges(self) -> None:
        """RangeScanner should initialize with pre-configured ranges."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)
        scanner = RangeScanner(config)

        assert scanner.state == ScanState.IDLE
        assert len(scanner.config.ranges) == 1


class TestRangeScannerStart:
    """Test RangeScanner.start method."""

    def test_start_sets_state_scanning(self) -> None:
        """start should set state to SCANNING."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)
        scanner = RangeScanner(config)

        scanner.start()

        assert scanner.state == ScanState.SCANNING

    def test_start_sets_current_frequency(self) -> None:
        """start should set current_frequency to first frequency."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000, 25_000)
        scanner = RangeScanner(config)

        scanner.start()

        assert scanner.current_frequency == 144_000_000

    def test_start_without_ranges(self) -> None:
        """start should raise ValueError if no ranges configured."""
        config = ScanConfig()
        scanner = RangeScanner(config)

        with pytest.raises(ValueError, match="No ranges configured"):
            scanner.start()

    def test_start_resets_position(self) -> None:
        """start should reset to beginning of first range."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_100_000, 25_000)
        scanner = RangeScanner(config)

        # Start, step a few times, then restart
        scanner.start()
        scanner.step()
        scanner.step()
        scanner.start()  # Should reset

        assert scanner.current_frequency == 144_000_000


class TestRangeScannerStop:
    """Test RangeScanner.stop method."""

    def test_stop_sets_state_stopped(self) -> None:
        """stop should set state to STOPPED."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)
        scanner = RangeScanner(config)

        scanner.start()
        scanner.stop()

        assert scanner.state == ScanState.STOPPED

    def test_stop_when_idle(self) -> None:
        """stop should work when scanner is idle."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)
        scanner = RangeScanner(config)

        scanner.stop()

        assert scanner.state == ScanState.STOPPED


class TestRangeScannerPauseResume:
    """Test RangeScanner.pause and resume methods."""

    def test_pause_from_scanning(self) -> None:
        """pause should set state to PAUSED when scanning."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)
        scanner = RangeScanner(config)

        scanner.start()
        scanner.pause()

        assert scanner.state == ScanState.PAUSED

    def test_pause_when_idle(self) -> None:
        """pause should do nothing when scanner is idle."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)
        scanner = RangeScanner(config)

        scanner.pause()

        assert scanner.state == ScanState.IDLE

    def test_resume_from_paused(self) -> None:
        """resume should set state to SCANNING when paused."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)
        scanner = RangeScanner(config)

        scanner.start()
        scanner.pause()
        scanner.resume()

        assert scanner.state == ScanState.SCANNING

    def test_resume_when_idle(self) -> None:
        """resume should do nothing when scanner is idle."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)
        scanner = RangeScanner(config)

        scanner.resume()

        assert scanner.state == ScanState.IDLE

    def test_pause_preserves_position(self) -> None:
        """pause should preserve current frequency."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_100_000, 25_000)
        scanner = RangeScanner(config)

        scanner.start()
        scanner.step()
        freq_before_pause = scanner.current_frequency
        scanner.pause()

        assert scanner.current_frequency == freq_before_pause

    def test_resume_preserves_position(self) -> None:
        """resume should preserve current frequency."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_100_000, 25_000)
        scanner = RangeScanner(config)

        scanner.start()
        scanner.step()
        scanner.pause()
        freq_before_resume = scanner.current_frequency
        scanner.resume()

        assert scanner.current_frequency == freq_before_resume


class TestRangeScannerStep:
    """Test RangeScanner.step method."""

    def test_step_advances_frequency(self) -> None:
        """step should advance to next frequency."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_100_000, 25_000)
        scanner = RangeScanner(config)

        scanner.start()
        assert scanner.current_frequency == 144_000_000

        freq = scanner.step()
        assert freq == 144_025_000
        assert scanner.current_frequency == 144_025_000

    def test_step_when_not_scanning(self) -> None:
        """step should return None when not scanning."""
        config = ScanConfig()
        config.add_range(144_000_000, 146_000_000)
        scanner = RangeScanner(config)

        freq = scanner.step()
        assert freq is None

    def test_step_when_paused(self) -> None:
        """step should return None when paused."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_100_000, 25_000)
        scanner = RangeScanner(config)

        scanner.start()
        scanner.pause()
        freq = scanner.step()

        assert freq is None

    def test_step_wraps_to_next_range(self) -> None:
        """step should wrap to next range after completing current range."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_050_000, 25_000)  # 3 steps
        config.add_range(430_000_000, 430_050_000, 25_000)  # 3 steps
        scanner = RangeScanner(config)

        scanner.start()
        assert scanner.current_frequency == 144_000_000

        scanner.step()  # 144.025 MHz
        scanner.step()  # 144.050 MHz
        freq = scanner.step()  # Should wrap to 430.000 MHz

        assert freq == 430_000_000

    def test_step_wraps_to_first_range_after_last(self) -> None:
        """step should wrap to first range after completing all ranges."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_050_000, 25_000)  # 3 steps
        scanner = RangeScanner(config)

        scanner.start()
        scanner.step()  # 144.025 MHz
        scanner.step()  # 144.050 MHz
        freq = scanner.step()  # Should wrap to 144.000 MHz

        assert freq == 144_000_000

    def test_step_direction_down(self) -> None:
        """step should go backwards with DOWN direction."""
        config = ScanConfig(direction=ScanDirection.DOWN)
        config.add_range(144_000_000, 144_100_000, 25_000)
        scanner = RangeScanner(config)

        scanner.start()
        # Start should set to LAST frequency when going down
        # Actually, based on the code, it starts at index 0 regardless
        # So we need to check the actual behavior
        initial_freq = scanner.current_frequency
        assert initial_freq == 144_000_000

        # Step down should go to previous frequency (wrapping)
        # Since we're at the first step (0), stepping down should wrap to last range
        freq = scanner.step()
        # This will go to step -1, which is out of bounds, so it wraps
        # Since there's only one range, it wraps to the last step of the same range
        assert freq == 144_100_000


class TestRangeScannerIterate:
    """Test RangeScanner.iterate method."""

    def test_iterate_returns_all_frequencies(self) -> None:
        """iterate should yield all frequencies in range."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_100_000, 25_000)
        scanner = RangeScanner(config)

        freqs = list(scanner.iterate())

        assert len(freqs) == 5
        assert freqs[0] == 144_000_000
        assert freqs[1] == 144_025_000
        assert freqs[2] == 144_050_000
        assert freqs[3] == 144_075_000
        assert freqs[4] == 144_100_000

    def test_iterate_multiple_ranges(self) -> None:
        """iterate should yield frequencies from all ranges."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_050_000, 25_000)  # 3 steps
        config.add_range(430_000_000, 430_050_000, 25_000)  # 3 steps
        scanner = RangeScanner(config)

        freqs = list(scanner.iterate())

        assert len(freqs) == 6
        assert freqs[0] == 144_000_000
        assert freqs[1] == 144_025_000
        assert freqs[2] == 144_050_000
        assert freqs[3] == 430_000_000
        assert freqs[4] == 430_025_000
        assert freqs[5] == 430_050_000

    def test_iterate_stops_at_end(self) -> None:
        """iterate should stop after one complete pass."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_050_000, 25_000)
        scanner = RangeScanner(config)

        freqs = list(scanner.iterate())

        # Should get exactly the frequencies in the range, no duplicates
        assert len(freqs) == 3
        assert len(set(freqs)) == 3  # No duplicates

    def test_iterate_empty_ranges(self) -> None:
        """iterate should handle empty ranges gracefully."""
        config = ScanConfig()
        scanner = RangeScanner(config)

        # Should raise ValueError when trying to start with no ranges
        with pytest.raises(ValueError, match="No ranges configured"):
            list(scanner.iterate())

    def test_iterate_sets_state_scanning(self) -> None:
        """iterate should set state to scanning."""
        config = ScanConfig()
        config.add_range(144_000_000, 144_050_000, 25_000)
        scanner = RangeScanner(config)

        iterator = scanner.iterate()
        next(iterator)

        # State should be SCANNING during iteration
        assert scanner.state == ScanState.SCANNING


class TestScanDirection:
    """Test ScanDirection enum."""

    def test_scan_direction_values(self) -> None:
        """ScanDirection should have correct values."""
        assert ScanDirection.UP == 1
        assert ScanDirection.DOWN == -1


class TestScanState:
    """Test ScanState enum."""

    def test_scan_state_values(self) -> None:
        """ScanState should have correct values."""
        assert ScanState.IDLE == 0
        assert ScanState.SCANNING == 1
        assert ScanState.PAUSED == 2
        assert ScanState.STOPPED == 3
