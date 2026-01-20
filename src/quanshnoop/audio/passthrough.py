"""Audio passthrough for RX/TX audio."""

import queue
from dataclasses import dataclass
from typing import Any

# Handle optional dependency
try:
    import numpy as np
    import sounddevice as sd

    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False
    sd = None  # type: ignore
    np = None  # type: ignore


@dataclass
class AudioConfig:
    """Audio passthrough configuration."""

    input_device: int | None = None  # None = default
    output_device: int | None = None  # None = default
    sample_rate: int = 22050
    channels: int = 1
    dtype: str = "int16"
    latency: float = 0.1
    buffer_size: int = 1024


class AudioPassthrough:
    """Bidirectional audio passthrough between radio and PC."""

    def __init__(self, config: AudioConfig | None = None):
        if not AUDIO_AVAILABLE:  # pragma: no cover
            raise RuntimeError(
                "Audio support requires 'sounddevice' and 'numpy'. "
                "Install with: pip install sounddevice numpy"
            )
        self.config = config or AudioConfig()
        self._running = False
        self._muted = False
        self._volume = 1.0
        self._audio_queue: queue.Queue[Any] = queue.Queue(maxsize=10)
        self._input_stream: Any | None = None
        self._output_stream: Any | None = None

    @staticmethod
    def is_available() -> bool:
        """Check if audio support is available."""
        return AUDIO_AVAILABLE

    @staticmethod
    def list_devices() -> list[Any]:  # pragma: no cover
        """List available audio devices."""
        if not AUDIO_AVAILABLE or sd is None:
            return []
        return list(sd.query_devices())

    def start(self) -> None:  # pragma: no cover
        """Start audio passthrough streams."""
        if self._running or sd is None:
            return

        self._input_stream = sd.InputStream(
            device=self.config.input_device,
            channels=self.config.channels,
            samplerate=self.config.sample_rate,
            dtype=self.config.dtype,
            blocksize=self.config.buffer_size,
            callback=self._input_callback,
        )

        self._output_stream = sd.OutputStream(
            device=self.config.output_device,
            channels=self.config.channels,
            samplerate=self.config.sample_rate,
            dtype=self.config.dtype,
            blocksize=self.config.buffer_size,
            callback=self._output_callback,
        )

        self._input_stream.start()
        self._output_stream.start()
        self._running = True

    def stop(self) -> None:  # pragma: no cover
        """Stop audio passthrough streams."""
        self._running = False
        if self._input_stream:
            self._input_stream.stop()
            self._input_stream.close()
            self._input_stream = None
        if self._output_stream:
            self._output_stream.stop()
            self._output_stream.close()
            self._output_stream = None

    def _input_callback(
        self, indata: Any, _frames: int, _time: Any, _status: Any
    ) -> None:  # pragma: no cover
        """Handle input audio data."""
        if self._muted or not self._running or np is None:
            return
        audio = (indata * self._volume).astype(np.int16)
        try:
            self._audio_queue.put_nowait(audio.copy())
        except queue.Full:
            # Drop oldest frame and add new one
            try:
                self._audio_queue.get_nowait()
                self._audio_queue.put_nowait(audio.copy())
            except queue.Empty:
                pass

    def _output_callback(
        self, outdata: Any, _frames: int, _time: Any, _status: Any
    ) -> None:  # pragma: no cover
        """Handle output audio data."""
        try:
            data = self._audio_queue.get_nowait()
            if len(data) >= len(outdata):
                outdata[:] = data[: len(outdata)]
            else:
                outdata[: len(data)] = data
                outdata[len(data) :].fill(0)
        except queue.Empty:
            outdata.fill(0)

    @property
    def volume(self) -> float:
        """Get current volume level (0.0-2.0)."""
        return self._volume

    @volume.setter
    def volume(self, value: float) -> None:
        """Set volume level (0.0-2.0)."""
        self._volume = max(0.0, min(2.0, value))

    @property
    def muted(self) -> bool:
        """Get mute state."""
        return self._muted

    @muted.setter
    def muted(self, value: bool) -> None:
        """Set mute state."""
        self._muted = value

    @property
    def is_running(self) -> bool:
        """Check if passthrough is currently running."""
        return self._running
