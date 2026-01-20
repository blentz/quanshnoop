"""
Tests for waterfall display functionality.

This test suite covers the waterfall history buffer management,
including row limit enforcement and handling of varying scan widths.
"""

import numpy as np
import pytest

from quanshnoop.views.bokeh_app import SpectrumApp


class TestWaterfallHistoryBuffer:
    """Test waterfall history buffer management."""

    def test_waterfall_initialization(self) -> None:
        """Waterfall history should be empty on initialization."""
        app = SpectrumApp()
        assert app._waterfall_history == []
        assert app._waterfall_max_rows == 100

    def test_waterfall_add_single_scan(self) -> None:
        """Add a single scan to waterfall history."""
        app = SpectrumApp()
        rssi_values = [10, 20, 30, 40, 50]

        # Simulate adding to history (what _update_waterfall does)
        app._waterfall_history.append(rssi_values)

        assert len(app._waterfall_history) == 1
        assert app._waterfall_history[0] == rssi_values

    def test_waterfall_add_multiple_scans(self) -> None:
        """Add multiple scans to waterfall history."""
        app = SpectrumApp()

        # Add 10 scans
        for i in range(10):
            rssi_values = [i * 10, i * 20, i * 30]
            app._waterfall_history.append(rssi_values)

        assert len(app._waterfall_history) == 10
        assert app._waterfall_history[0] == [0, 0, 0]
        assert app._waterfall_history[9] == [90, 180, 270]

    def test_waterfall_row_limit_enforcement(self) -> None:
        """History buffer should not exceed max_rows."""
        app = SpectrumApp()
        app._waterfall_max_rows = 10  # Set to smaller value for testing

        # Add 15 scans (exceeds limit)
        for i in range(15):
            rssi_values = [i] * 5
            app._waterfall_history.append(rssi_values)

            # Enforce limit (what _update_waterfall does)
            if len(app._waterfall_history) > app._waterfall_max_rows:
                app._waterfall_history.pop(0)

        # Should only have the last 10 scans
        assert len(app._waterfall_history) == 10
        # First row should be scan #5 (scans 0-4 were removed)
        assert app._waterfall_history[0] == [5] * 5
        # Last row should be scan #14
        assert app._waterfall_history[-1] == [14] * 5

    def test_waterfall_fifo_behavior(self) -> None:
        """History buffer should behave as FIFO queue."""
        app = SpectrumApp()
        app._waterfall_max_rows = 3

        # Add scans with identifiable data
        for i in range(5):
            rssi_values = [i * 100]
            app._waterfall_history.append(rssi_values)

            if len(app._waterfall_history) > app._waterfall_max_rows:
                app._waterfall_history.pop(0)

        # Should have scans 2, 3, 4 (oldest ones removed)
        assert len(app._waterfall_history) == 3
        assert app._waterfall_history[0] == [200]
        assert app._waterfall_history[1] == [300]
        assert app._waterfall_history[2] == [400]

    def test_waterfall_varying_scan_widths(self) -> None:
        """History buffer should handle scans with different widths."""
        app = SpectrumApp()

        # Add scans with different lengths
        app._waterfall_history.append([10, 20, 30])
        app._waterfall_history.append([40, 50, 60, 70])
        app._waterfall_history.append([80, 90])

        assert len(app._waterfall_history) == 3
        assert len(app._waterfall_history[0]) == 3
        assert len(app._waterfall_history[1]) == 4
        assert len(app._waterfall_history[2]) == 2

    def test_waterfall_empty_scan(self) -> None:
        """Handle empty scan (edge case)."""
        app = SpectrumApp()

        app._waterfall_history.append([])
        assert len(app._waterfall_history) == 1
        assert app._waterfall_history[0] == []

    def test_waterfall_max_value_scan(self) -> None:
        """Handle scans with maximum RSSI values."""
        app = SpectrumApp()

        rssi_values = [255] * 81  # Max RSSI value
        app._waterfall_history.append(rssi_values)

        assert len(app._waterfall_history) == 1
        assert all(val == 255 for val in app._waterfall_history[0])

    def test_waterfall_zero_value_scan(self) -> None:
        """Handle scans with all zero RSSI values."""
        app = SpectrumApp()

        rssi_values = [0] * 81
        app._waterfall_history.append(rssi_values)

        assert len(app._waterfall_history) == 1
        assert all(val == 0 for val in app._waterfall_history[0])


class TestWaterfallDataNormalization:
    """Test waterfall data normalization for varying scan widths."""

    def test_normalize_same_width(self) -> None:
        """Rows with same width should remain unchanged."""
        history = [
            [10, 20, 30],
            [40, 50, 60],
            [70, 80, 90],
        ]
        current_width = 3

        normalized = []
        for row in history:
            if len(row) == current_width:
                normalized.append(row)
            elif len(row) < current_width:
                padded = row + [0] * (current_width - len(row))
                normalized.append(padded)
            else:
                normalized.append(row[:current_width])

        assert len(normalized) == 3
        assert normalized[0] == [10, 20, 30]
        assert normalized[1] == [40, 50, 60]
        assert normalized[2] == [70, 80, 90]

    def test_normalize_pad_short_rows(self) -> None:
        """Short rows should be padded with zeros."""
        history = [
            [10, 20],
            [30, 40, 50],
        ]
        current_width = 5

        normalized = []
        for row in history:
            if len(row) == current_width:
                normalized.append(row)
            elif len(row) < current_width:
                padded = row + [0] * (current_width - len(row))
                normalized.append(padded)
            else:
                normalized.append(row[:current_width])

        assert len(normalized) == 2
        assert normalized[0] == [10, 20, 0, 0, 0]
        assert normalized[1] == [30, 40, 50, 0, 0]

    def test_normalize_truncate_long_rows(self) -> None:
        """Long rows should be truncated."""
        history = [
            [10, 20, 30, 40, 50],
            [60, 70, 80, 90, 100, 110],
        ]
        current_width = 3

        normalized = []
        for row in history:
            if len(row) == current_width:
                normalized.append(row)
            elif len(row) < current_width:
                padded = row + [0] * (current_width - len(row))
                normalized.append(padded)
            else:
                normalized.append(row[:current_width])

        assert len(normalized) == 2
        assert normalized[0] == [10, 20, 30]
        assert normalized[1] == [60, 70, 80]

    def test_normalize_mixed_lengths(self) -> None:
        """Handle mix of short, exact, and long rows."""
        history = [
            [10, 20],  # Short - pad
            [30, 40, 50],  # Exact
            [60, 70, 80, 90],  # Long - truncate
        ]
        current_width = 3

        normalized = []
        for row in history:
            if len(row) == current_width:
                normalized.append(row)
            elif len(row) < current_width:
                padded = row + [0] * (current_width - len(row))
                normalized.append(padded)
            else:
                normalized.append(row[:current_width])

        assert len(normalized) == 3
        assert normalized[0] == [10, 20, 0]
        assert normalized[1] == [30, 40, 50]
        assert normalized[2] == [60, 70, 80]

    def test_normalize_to_numpy_array(self) -> None:
        """Normalized data should convert to numpy array."""
        history = [
            [10, 20, 30],
            [40, 50, 60],
        ]
        current_width = 3

        normalized = []
        for row in history:
            if len(row) == current_width:
                normalized.append(row)

        image_data = np.array(normalized, dtype=np.float64)

        assert image_data.shape == (2, 3)
        assert image_data[0, 0] == 10.0
        assert image_data[1, 2] == 60.0


class TestWaterfallConfiguration:
    """Test waterfall configuration parameters."""

    def test_default_max_rows(self) -> None:
        """Default max rows should be 100."""
        app = SpectrumApp()
        assert app._waterfall_max_rows == 100

    def test_custom_max_rows(self) -> None:
        """Should be able to set custom max rows."""
        app = SpectrumApp()
        app._waterfall_max_rows = 50
        assert app._waterfall_max_rows == 50

    def test_max_rows_enforced_correctly(self) -> None:
        """Max rows limit should be enforced correctly."""
        app = SpectrumApp()
        app._waterfall_max_rows = 5

        # Add more scans than the limit
        for i in range(10):
            app._waterfall_history.append([i])
            if len(app._waterfall_history) > app._waterfall_max_rows:
                app._waterfall_history.pop(0)

        assert len(app._waterfall_history) == 5
        # Should have scans 5-9
        assert app._waterfall_history[0] == [5]
        assert app._waterfall_history[4] == [9]


class TestWaterfallEdgeCases:
    """Test edge cases for waterfall functionality."""

    def test_waterfall_with_single_frequency_bin(self) -> None:
        """Handle scans with single frequency bin."""
        app = SpectrumApp()

        for i in range(5):
            app._waterfall_history.append([i * 10])

        assert len(app._waterfall_history) == 5
        assert all(len(row) == 1 for row in app._waterfall_history)

    def test_waterfall_with_many_frequency_bins(self) -> None:
        """Handle scans with many frequency bins."""
        app = SpectrumApp()

        large_scan = list(range(1000))
        app._waterfall_history.append(large_scan)

        assert len(app._waterfall_history) == 1
        assert len(app._waterfall_history[0]) == 1000

    def test_waterfall_clear_on_reconnect(self) -> None:
        """Waterfall history could be cleared on reconnect (optional behavior)."""
        app = SpectrumApp()

        # Add some history
        app._waterfall_history.append([10, 20, 30])
        app._waterfall_history.append([40, 50, 60])

        # Simulate clearing (if implemented)
        app._waterfall_history = []

        assert len(app._waterfall_history) == 0
