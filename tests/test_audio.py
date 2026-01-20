"""Tests for audio passthrough functionality."""

from unittest.mock import MagicMock, Mock, patch

import pytest

from quanshnoop.audio.passthrough import AUDIO_AVAILABLE, AudioConfig, AudioPassthrough


class TestAudioConfig:
    """Test AudioConfig dataclass."""

    def test_default_values(self) -> None:
        """Test AudioConfig has correct default values."""
        config = AudioConfig()
        assert config.input_device is None
        assert config.output_device is None
        assert config.sample_rate == 22050
        assert config.channels == 1
        assert config.dtype == "int16"
        assert config.latency == 0.1
        assert config.buffer_size == 1024

    def test_custom_values(self) -> None:
        """Test AudioConfig with custom values."""
        config = AudioConfig(
            input_device=1,
            output_device=2,
            sample_rate=44100,
            channels=2,
            dtype="float32",
            latency=0.2,
            buffer_size=2048,
        )
        assert config.input_device == 1
        assert config.output_device == 2
        assert config.sample_rate == 44100
        assert config.channels == 2
        assert config.dtype == "float32"
        assert config.latency == 0.2
        assert config.buffer_size == 2048

    def test_partial_custom_values(self) -> None:
        """Test AudioConfig with some custom values."""
        config = AudioConfig(sample_rate=48000, buffer_size=512)
        assert config.sample_rate == 48000
        assert config.buffer_size == 512
        # Other values should be defaults
        assert config.input_device is None
        assert config.channels == 1


class TestAudioAvailability:
    """Test audio availability detection."""

    def test_is_available_returns_bool(self) -> None:
        """Test that is_available returns a boolean."""
        assert isinstance(AudioPassthrough.is_available(), bool)

    def test_audio_available_constant(self) -> None:
        """Test that AUDIO_AVAILABLE is a boolean."""
        assert isinstance(AUDIO_AVAILABLE, bool)


@pytest.mark.skipif(not AUDIO_AVAILABLE, reason="sounddevice not installed")
class TestAudioPassthroughWithAudio:
    """Test AudioPassthrough when audio is available."""

    def test_initialization_with_default_config(self) -> None:
        """Test AudioPassthrough initialization with default config."""
        passthrough = AudioPassthrough()
        assert passthrough.config is not None
        assert isinstance(passthrough.config, AudioConfig)
        assert passthrough.is_running is False
        assert passthrough.muted is False
        assert passthrough.volume == 1.0

    def test_initialization_with_custom_config(self) -> None:
        """Test AudioPassthrough initialization with custom config."""
        config = AudioConfig(sample_rate=48000)
        passthrough = AudioPassthrough(config)
        assert passthrough.config.sample_rate == 48000

    def test_volume_property(self) -> None:
        """Test volume property getter and setter."""
        passthrough = AudioPassthrough()
        assert passthrough.volume == 1.0

        passthrough.volume = 0.5
        assert passthrough.volume == 0.5

        passthrough.volume = 1.5
        assert passthrough.volume == 1.5

    def test_volume_bounds_lower(self) -> None:
        """Test volume is clamped to minimum 0.0."""
        passthrough = AudioPassthrough()
        passthrough.volume = -1.0
        assert passthrough.volume == 0.0

    def test_volume_bounds_upper(self) -> None:
        """Test volume is clamped to maximum 2.0."""
        passthrough = AudioPassthrough()
        passthrough.volume = 3.0
        assert passthrough.volume == 2.0

    def test_volume_at_min_boundary(self) -> None:
        """Test volume at minimum boundary."""
        passthrough = AudioPassthrough()
        passthrough.volume = 0.0
        assert passthrough.volume == 0.0

    def test_volume_at_max_boundary(self) -> None:
        """Test volume at maximum boundary."""
        passthrough = AudioPassthrough()
        passthrough.volume = 2.0
        assert passthrough.volume == 2.0

    def test_muted_property(self) -> None:
        """Test muted property getter and setter."""
        passthrough = AudioPassthrough()
        assert passthrough.muted is False

        passthrough.muted = True
        assert passthrough.muted is True

        passthrough.muted = False
        assert passthrough.muted is False

    def test_is_running_property(self) -> None:
        """Test is_running property."""
        passthrough = AudioPassthrough()
        assert passthrough.is_running is False

    def test_list_devices(self) -> None:
        """Test list_devices returns a list."""
        devices = AudioPassthrough.list_devices()
        assert isinstance(devices, list)


@pytest.mark.skipif(not AUDIO_AVAILABLE, reason="sounddevice not installed")
class TestAudioPassthroughMocked:
    """Test AudioPassthrough with mocked sounddevice."""

    @patch("quanshnoop.audio.passthrough.sd")
    @patch("quanshnoop.audio.passthrough.np")
    def test_start_creates_streams(self, mock_np: Mock, mock_sd: Mock) -> None:
        """Test that start() creates input and output streams."""
        mock_input_stream = MagicMock()
        mock_output_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_input_stream
        mock_sd.OutputStream.return_value = mock_output_stream

        passthrough = AudioPassthrough()
        passthrough.start()

        assert mock_sd.InputStream.called
        assert mock_sd.OutputStream.called
        assert mock_input_stream.start.called
        assert mock_output_stream.start.called
        assert passthrough.is_running is True

    @patch("quanshnoop.audio.passthrough.sd")
    @patch("quanshnoop.audio.passthrough.np")
    def test_start_idempotent(self, mock_np: Mock, mock_sd: Mock) -> None:
        """Test that calling start() multiple times is safe."""
        mock_input_stream = MagicMock()
        mock_output_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_input_stream
        mock_sd.OutputStream.return_value = mock_output_stream

        passthrough = AudioPassthrough()
        passthrough.start()
        passthrough.start()  # Should not create new streams

        # Should only be called once
        assert mock_sd.InputStream.call_count == 1
        assert mock_sd.OutputStream.call_count == 1

    @patch("quanshnoop.audio.passthrough.sd")
    @patch("quanshnoop.audio.passthrough.np")
    def test_stop_closes_streams(self, mock_np: Mock, mock_sd: Mock) -> None:
        """Test that stop() closes streams."""
        mock_input_stream = MagicMock()
        mock_output_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_input_stream
        mock_sd.OutputStream.return_value = mock_output_stream

        passthrough = AudioPassthrough()
        passthrough.start()
        passthrough.stop()

        assert mock_input_stream.stop.called
        assert mock_input_stream.close.called
        assert mock_output_stream.stop.called
        assert mock_output_stream.close.called
        assert passthrough.is_running is False

    @patch("quanshnoop.audio.passthrough.sd")
    @patch("quanshnoop.audio.passthrough.np")
    def test_stop_without_start(self, mock_np: Mock, mock_sd: Mock) -> None:
        """Test that calling stop() without start() is safe."""
        passthrough = AudioPassthrough()
        passthrough.stop()  # Should not raise

    @patch("quanshnoop.audio.passthrough.sd")
    @patch("quanshnoop.audio.passthrough.np")
    def test_stream_uses_config(self, mock_np: Mock, mock_sd: Mock) -> None:
        """Test that streams are created with config parameters."""
        config = AudioConfig(
            input_device=1,
            output_device=2,
            sample_rate=48000,
            channels=2,
            dtype="float32",
            buffer_size=512,
        )
        passthrough = AudioPassthrough(config)
        passthrough.start()

        # Check input stream was created with correct params
        input_call = mock_sd.InputStream.call_args
        assert input_call[1]["device"] == 1
        assert input_call[1]["channels"] == 2
        assert input_call[1]["samplerate"] == 48000
        assert input_call[1]["dtype"] == "float32"
        assert input_call[1]["blocksize"] == 512

        # Check output stream was created with correct params
        output_call = mock_sd.OutputStream.call_args
        assert output_call[1]["device"] == 2
        assert output_call[1]["channels"] == 2
        assert output_call[1]["samplerate"] == 48000
        assert output_call[1]["dtype"] == "float32"
        assert output_call[1]["blocksize"] == 512

    @patch("quanshnoop.audio.passthrough.sd")
    def test_list_devices_calls_sounddevice(self, mock_sd: Mock) -> None:
        """Test that list_devices calls sounddevice query_devices."""
        mock_sd.query_devices.return_value = [{"name": "Device 1"}]
        devices = AudioPassthrough.list_devices()
        assert mock_sd.query_devices.called
        assert len(devices) == 1


class TestAudioPassthroughWithoutAudio:
    """Test AudioPassthrough when sounddevice is not available."""

    @patch("quanshnoop.audio.passthrough.AUDIO_AVAILABLE", False)
    def test_initialization_without_sounddevice(self) -> None:
        """Test that initialization fails gracefully without sounddevice."""
        with pytest.raises(RuntimeError, match="Audio support requires"):
            AudioPassthrough()

    @patch("quanshnoop.audio.passthrough.AUDIO_AVAILABLE", False)
    def test_is_available_returns_false(self) -> None:
        """Test that is_available returns False when sounddevice unavailable."""
        with patch("quanshnoop.audio.passthrough.AUDIO_AVAILABLE", False):
            assert AudioPassthrough.is_available() is False

    @patch("quanshnoop.audio.passthrough.AUDIO_AVAILABLE", False)
    @patch("quanshnoop.audio.passthrough.sd", None)
    def test_list_devices_returns_empty_list(self) -> None:
        """Test that list_devices returns empty list when sounddevice unavailable."""
        devices = AudioPassthrough.list_devices()
        assert devices == []
