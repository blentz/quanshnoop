"""Example: Audio passthrough usage for RX/TX audio.

This example demonstrates how to use the audio passthrough feature
to route radio audio through your PC's sound card.

Requirements:
    - External audio interface (AIOC or similar)
    - sounddevice library: pip install quanshnoop[audio]
"""

import time

from quanshnoop.audio import AUDIO_AVAILABLE, AudioConfig, AudioPassthrough  # noqa: F401


def main() -> None:
    """Run audio passthrough example."""
    # Check if audio support is available
    if not AUDIO_AVAILABLE:
        print("Audio support not available!")
        print("Install with: pip install quanshnoop[audio]")
        return

    # List available audio devices
    print("Available audio devices:")
    devices = AudioPassthrough.list_devices()
    for i, device in enumerate(devices):
        print(f"  {i}: {device.get('name', 'Unknown')}")

    # Create audio passthrough with default config
    print("\nUsing default audio devices...")
    passthrough = AudioPassthrough()

    # Or create with custom config
    # config = AudioConfig(
    #     input_device=0,  # Replace with your input device index
    #     output_device=1,  # Replace with your output device index
    #     sample_rate=22050,
    #     channels=1,
    #     buffer_size=1024
    # )
    # passthrough = AudioPassthrough(config)

    # Control volume (0.0 to 2.0)
    passthrough.volume = 0.8

    # Start passthrough
    print("Starting audio passthrough...")
    print("Press Ctrl+C to stop")
    try:
        passthrough.start()
        print(f"Running: {passthrough.is_running}")

        # Keep running until interrupted
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\nStopping audio passthrough...")
    finally:
        passthrough.stop()
        print("Stopped.")


if __name__ == "__main__":
    main()
