"""Example: Direct frequency control using BK4819 registers.

This example demonstrates how to use the frequency control module to calculate
register values for the BK4819 chip and set frequencies on the UV-K5 radio.
"""

from quanshnoop.radio.commands import build_write_registers
from quanshnoop.radio.connection import RadioConnection
from quanshnoop.radio.frequency import calculate_frequency_settings
from quanshnoop.radio.hardware_mode import HardwareMode
from quanshnoop.radio.registers import BK4819Registers


async def set_frequency(conn: RadioConnection, freq_hz: int) -> None:
    """Set radio frequency using direct register control.

    Args:
        conn: Connected RadioConnection instance
        freq_hz: Desired frequency in Hz (18 MHz - 1300 MHz)

    Example:
        >>> conn = RadioConnection()
        >>> await conn.connect()
        >>> await set_frequency(conn, 146_520_000)  # 2m calling freq
    """
    # Calculate frequency settings
    settings = calculate_frequency_settings(freq_hz)

    print(f"Setting frequency to {freq_hz / 1_000_000:.6f} MHz")
    print(f"  Band: {settings.band.name}")
    print(f"  Freq word: 0x{settings.freq_word:08X}")
    print(f"  Register 0x38 (low):  0x{settings.freq_low:04X}")
    print(f"  Register 0x39 (high): 0x{settings.freq_high:04X}")

    # Enter hardware mode for direct chip control
    async with HardwareMode(conn):
        # Write frequency to registers 0x38 and 0x39
        cmd_id, payload = build_write_registers(BK4819Registers.FREQ_LOW, settings.freq_low)
        await conn.send_and_receive(cmd_id, payload)

        cmd_id, payload = build_write_registers(BK4819Registers.FREQ_HIGH, settings.freq_high)
        await conn.send_and_receive(cmd_id, payload)

        # Optionally write band select to register 0x33
        # Note: This may not be necessary on all firmware versions
        # cmd_id, payload = build_write_registers(BK4819Registers.BAND_SELECT, settings.band)
        # await conn.send_and_receive(cmd_id, payload)

    print("Frequency set successfully!\n")


async def main() -> None:
    """Main example demonstrating frequency control."""
    # Connect to radio
    conn = RadioConnection()
    await conn.connect()

    try:
        # Example 1: Set 2-meter calling frequency
        await set_frequency(conn, 146_520_000)

        # Example 2: Set FM broadcast frequency
        await set_frequency(conn, 100_000_000)

        # Example 3: Set 70cm calling frequency
        await set_frequency(conn, 446_000_000)

        # Example 4: Demonstrate frequency calculations without setting
        print("Frequency calculation examples:")
        print("-" * 60)

        test_frequencies = [
            (144_000_000, "2m band start"),
            (148_000_000, "2m band end"),
            (430_000_000, "70cm band start"),
            (450_000_000, "70cm band end"),
            (462_562_500, "FRS Channel 1"),
            (467_562_500, "GMRS Channel 1"),
        ]

        for freq, description in test_frequencies:
            settings = calculate_frequency_settings(freq)
            print(
                f"{freq / 1_000_000:9.6f} MHz ({description:20s}): "
                f"Band={settings.band.name:15s} Word=0x{settings.freq_word:08X}"
            )

    finally:
        await conn.disconnect()


if __name__ == "__main__":
    # Note: This example requires a connected UV-K5 radio with QuanshengDock firmware
    # Uncomment to run:
    # asyncio.run(main())

    # For demonstration without hardware, just show calculations
    from quanshnoop.radio.frequency import calculate_frequency_settings

    print("Frequency Control Module - Calculation Examples")
    print("=" * 60)

    test_frequencies = [
        (146_520_000, "2m calling frequency"),
        (446_000_000, "70cm calling frequency (PMR446)"),
        (100_000_000, "FM broadcast"),
        (462_562_500, "FRS Channel 1"),
        (467_562_500, "GMRS Channel 1"),
    ]

    for freq, description in test_frequencies:
        settings = calculate_frequency_settings(freq)
        print(f"\n{description}:")
        print(f"  Frequency:  {freq / 1_000_000:.6f} MHz ({freq:,} Hz)")
        print(f"  Band:       {settings.band.name} ({settings.band.value})")
        print(f"  Freq Word:  0x{settings.freq_word:08X} ({settings.freq_word:,})")
        print(f"  Reg 0x38:   0x{settings.freq_low:04X}")
        print(f"  Reg 0x39:   0x{settings.freq_high:04X}")
