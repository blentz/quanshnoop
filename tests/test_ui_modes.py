"""
Tests for UI mode system.

This test suite verifies:
- UIMode enum contains all three mode values
- BaseModePanel is abstract and cannot be instantiated
- BaseModePanel concrete implementations can be created
- SharedState event pub/sub mechanism works correctly
- SharedState default values are properly initialized
"""

import pytest
from bokeh.document import Document
from bokeh.models import ColumnDataSource, TabPanel

from quanshnoop.ui import BaseModePanel, SharedState, UIMode


class TestUIMode:
    """Test UIMode enum."""

    def test_has_monitor_mode(self) -> None:
        """UIMode should have MONITOR value."""
        assert hasattr(UIMode, "MONITOR")
        assert UIMode.MONITOR is not None

    def test_has_survey_mode(self) -> None:
        """UIMode should have SURVEY value."""
        assert hasattr(UIMode, "SURVEY")
        assert UIMode.SURVEY is not None

    def test_has_memories_mode(self) -> None:
        """UIMode should have MEMORIES value."""
        assert hasattr(UIMode, "MEMORIES")
        assert UIMode.MEMORIES is not None

    def test_has_exactly_three_modes(self) -> None:
        """UIMode should have exactly three values."""
        assert len(UIMode) == 3

    def test_modes_are_unique(self) -> None:
        """All mode values should be unique."""
        modes = [UIMode.MONITOR, UIMode.SURVEY, UIMode.MEMORIES]
        assert len(modes) == len(set(modes))


class TestBaseModePanel:
    """Test BaseModePanel abstract base class."""

    def test_cannot_instantiate_directly(self) -> None:
        """BaseModePanel is abstract and cannot be instantiated."""
        state = SharedState()
        with pytest.raises(TypeError, match="Can't instantiate abstract class"):
            BaseModePanel(state)  # type: ignore[abstract]

    def test_has_required_abstract_methods(self) -> None:
        """BaseModePanel should define required abstract methods."""
        abstract_methods = BaseModePanel.__abstractmethods__
        assert "title" in abstract_methods
        assert "build" in abstract_methods
        assert "on_activate" in abstract_methods
        assert "on_deactivate" in abstract_methods

    def test_concrete_implementation_works(self) -> None:
        """Concrete implementation of BaseModePanel should work."""

        class TestPanel(BaseModePanel):
            @property
            def title(self) -> str:
                return "Test Panel"

            def build(self) -> TabPanel:
                from bokeh.models.widgets import Div

                return TabPanel(child=Div(text="test"), title=self.title)

            def on_activate(self) -> None:
                pass

            def on_deactivate(self) -> None:
                pass

        state = SharedState()
        panel = TestPanel(state)
        assert panel is not None
        assert panel.title == "Test Panel"
        assert panel._shared is state

    def test_concrete_implementation_build(self) -> None:
        """Concrete implementation should return a valid TabPanel."""

        class TestPanel(BaseModePanel):
            @property
            def title(self) -> str:
                return "Test Panel"

            def build(self) -> TabPanel:
                from bokeh.models.widgets import Div

                return TabPanel(child=Div(text="test"), title=self.title)

            def on_activate(self) -> None:
                pass

            def on_deactivate(self) -> None:
                pass

        state = SharedState()
        panel = TestPanel(state)
        result = panel.build()
        assert isinstance(result, TabPanel)
        assert result.title == "Test Panel"

    def test_lifecycle_methods_called(self) -> None:
        """Lifecycle methods should be callable."""

        class TestPanel(BaseModePanel):
            def __init__(self, shared_state: SharedState) -> None:
                super().__init__(shared_state)
                self.activated = False
                self.deactivated = False

            @property
            def title(self) -> str:
                return "Test Panel"

            def build(self) -> TabPanel:
                from bokeh.models.widgets import Div

                return TabPanel(child=Div(text="test"), title=self.title)

            def on_activate(self) -> None:
                self.activated = True

            def on_deactivate(self) -> None:
                self.deactivated = True

        state = SharedState()
        panel = TestPanel(state)
        assert not panel.activated
        assert not panel.deactivated

        panel.on_activate()
        assert panel.activated

        panel.on_deactivate()
        assert panel.deactivated


class TestSharedState:
    """Test SharedState dataclass."""

    def test_default_values(self) -> None:
        """SharedState should have correct default values."""
        state = SharedState()
        assert state.doc is None
        assert state.serial is None
        assert state.port == "/dev/ttyUSB0"
        assert state.is_connected is False
        assert state.is_reading is False
        assert state.spectrum_source is None
        assert state.waterfall_source is None

    def test_can_set_values(self) -> None:
        """SharedState fields should be mutable."""
        state = SharedState()
        state.port = "/dev/ttyUSB1"
        state.is_connected = True
        state.is_reading = True
        assert state.port == "/dev/ttyUSB1"
        assert state.is_connected is True
        assert state.is_reading is True

    def test_can_set_data_sources(self) -> None:
        """SharedState should accept ColumnDataSource objects."""
        state = SharedState()
        spectrum = ColumnDataSource(data={"x": [1, 2, 3], "y": [4, 5, 6]})
        waterfall = ColumnDataSource(data={"image": []})

        state.spectrum_source = spectrum
        state.waterfall_source = waterfall

        assert state.spectrum_source is spectrum
        assert state.waterfall_source is waterfall

    def test_can_set_document(self) -> None:
        """SharedState should accept a Bokeh Document."""
        state = SharedState()
        doc = Document()

        state.doc = doc

        assert state.doc is doc

    def test_subscribe_creates_event_list(self) -> None:
        """Subscribing to a new event should create subscriber list."""
        state = SharedState()
        callback_called = False

        def callback() -> None:
            nonlocal callback_called
            callback_called = True

        state.subscribe("test_event", callback)
        assert "test_event" in state._subscribers
        assert callback in state._subscribers["test_event"]

    def test_subscribe_multiple_callbacks(self) -> None:
        """Multiple callbacks can subscribe to the same event."""
        state = SharedState()
        calls = []

        def callback1() -> None:
            calls.append(1)

        def callback2() -> None:
            calls.append(2)

        state.subscribe("test_event", callback1)
        state.subscribe("test_event", callback2)

        assert len(state._subscribers["test_event"]) == 2

    def test_publish_calls_subscribers(self) -> None:
        """Publishing an event should call all subscribers."""
        state = SharedState()
        calls = []

        def callback() -> None:
            calls.append(1)

        state.subscribe("test_event", callback)
        state.publish("test_event")

        assert len(calls) == 1

    def test_publish_passes_kwargs(self) -> None:
        """Published event data should be passed to subscribers."""
        state = SharedState()
        received_data = {}

        def callback(**kwargs: int) -> None:
            received_data.update(kwargs)

        state.subscribe("test_event", callback)
        state.publish("test_event", value=42, name="test")

        assert received_data["value"] == 42
        assert received_data["name"] == "test"

    def test_publish_calls_all_subscribers(self) -> None:
        """All subscribers should receive published events."""
        state = SharedState()
        calls = []

        def callback1(value: int) -> None:
            calls.append(("callback1", value))

        def callback2(value: int) -> None:
            calls.append(("callback2", value))

        state.subscribe("test_event", callback1)
        state.subscribe("test_event", callback2)
        state.publish("test_event", value=42)

        assert len(calls) == 2
        assert ("callback1", 42) in calls
        assert ("callback2", 42) in calls

    def test_publish_nonexistent_event_does_nothing(self) -> None:
        """Publishing to an event with no subscribers should not error."""
        state = SharedState()
        # Should not raise an exception
        state.publish("nonexistent_event", data="test")

    def test_multiple_events_are_independent(self) -> None:
        """Different events should have independent subscriber lists."""
        state = SharedState()
        event1_calls = []
        event2_calls = []

        def callback1() -> None:
            event1_calls.append(1)

        def callback2() -> None:
            event2_calls.append(1)

        state.subscribe("event1", callback1)
        state.subscribe("event2", callback2)

        state.publish("event1")
        assert len(event1_calls) == 1
        assert len(event2_calls) == 0

        state.publish("event2")
        assert len(event1_calls) == 1
        assert len(event2_calls) == 1
