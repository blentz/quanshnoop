"""
Example: Using XVFO Hardware Mode

This example demonstrates how to use the HardwareMode context manager
to enable direct BK4819 chip control on the Quansheng UV-K5 radio.

Hardware mode is required for:
- Direct register read/write operations
- Advanced spectrum scanning features
- Low-level chip control

The context manager ensures hardware mode is properly exited even if
errors occur during operation.
"""

import asyncio

from quanshnoop.radio.connection import RadioConnection
from quanshnoop.radio.hardware_mode import HardwareMode


async def example_basic_usage():
    """Basic example of entering and exiting hardware mode."""
    print("Example: Basic Hardware Mode Usage")
    print("=" * 50)

    # Connect to radio
    async with RadioConnection(port="/dev/ttyUSB0", baudrate=38400) as conn:
        print("✓ Connected to radio")

        # Enter hardware mode
        async with HardwareMode(conn) as hw:
            print(f"✓ Entered hardware mode (active: {hw.is_active})")

            # Perform direct chip operations here
            # For example: register reads/writes, advanced spectrum scans, etc.
            await asyncio.sleep(1)  # Simulate some work

            print("✓ Performing chip operations...")

        print("✓ Exited hardware mode")

    print("✓ Disconnected from radio")


async def example_manual_control():
    """Example of manual hardware mode control (not recommended)."""
    print("\nExample: Manual Hardware Mode Control")
    print("=" * 50)

    conn = RadioConnection(port="/dev/ttyUSB0")
    await conn.connect()
    print("✓ Connected to radio")

    hw_mode = HardwareMode(conn)

    try:
        await hw_mode.enter()
        print(f"✓ Entered hardware mode (active: {hw_mode.is_active})")

        # Perform operations
        await asyncio.sleep(1)

    finally:
        await hw_mode.exit()
        print(f"✓ Exited hardware mode (active: {hw_mode.is_active})")
        await conn.disconnect()
        print("✓ Disconnected from radio")


async def example_exception_handling():
    """Example showing hardware mode cleanup on exception."""
    print("\nExample: Exception Handling")
    print("=" * 50)

    async with RadioConnection(port="/dev/ttyUSB0") as conn:
        print("✓ Connected to radio")

        try:
            async with HardwareMode(conn) as hw:
                print(f"✓ Entered hardware mode (active: {hw.is_active})")

                # Simulate an error during operations
                raise ValueError("Simulated error during chip operation")

        except ValueError as e:
            print(f"✗ Error occurred: {e}")
            # Hardware mode is still properly exited
            print("✓ Hardware mode was automatically exited despite error")


async def example_custom_timeout():
    """Example with custom timeout for hardware mode operations."""
    print("\nExample: Custom Timeout")
    print("=" * 50)

    async with RadioConnection(port="/dev/ttyUSB0") as conn:
        print("✓ Connected to radio")

        # Use longer timeout if radio is slow to respond
        async with HardwareMode(conn, timeout=5.0) as hw:
            print(f"✓ Entered hardware mode with 5s timeout (active: {hw.is_active})")

            # Perform operations
            await asyncio.sleep(1)

        print("✓ Exited hardware mode")


async def main():
    """Run all examples."""
    print("XVFO Hardware Mode Examples")
    print("=" * 50)
    print("\nThese examples require a Quansheng UV-K5 radio connected via serial.")
    print("Adjust the port (/dev/ttyUSB0) as needed for your system.")
    print("\n")

    try:
        # Run the basic example
        await example_basic_usage()

        # Uncomment to run other examples:
        # await example_manual_control()
        # await example_exception_handling()
        # await example_custom_timeout()

    except Exception as e:
        print(f"\n✗ Example failed: {e}")
        print("Make sure radio is connected and port is correct.")


if __name__ == "__main__":
    # Run the examples
    asyncio.run(main())
