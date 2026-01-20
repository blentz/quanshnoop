"""
Pytest configuration and shared fixtures.

This module provides reusable test fixtures for mocking radio hardware,
database connections, and web application contexts.
"""

import pytest
from pyramid import testing
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from quanshnoop.models import Base


@pytest.fixture
def pyramid_config() -> testing.DummyRequest:
    """
    Create a Pyramid test configuration.

    Yields:
        Pyramid Configurator for testing
    """
    config = testing.setUp()
    yield config
    testing.tearDown()


@pytest.fixture
def pyramid_request(pyramid_config: testing.Configurator) -> testing.DummyRequest:
    """
    Create a Pyramid test request.

    Args:
        pyramid_config: Pyramid test configuration

    Returns:
        Dummy request object for testing
    """
    return testing.DummyRequest()


@pytest.fixture
def db_engine():
    """
    Create an in-memory SQLite database engine for testing.

    Yields:
        SQLAlchemy engine for testing

    Note:
        The engine is properly disposed after the test to avoid ResourceWarning
        about unclosed database connections.
    """
    engine = create_engine("sqlite:///:memory:")
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine) -> sessionmaker:
    """
    Create an in-memory SQLite database session for testing.

    Yields:
        SQLAlchemy session for testing
    """
    Base.metadata.create_all(db_engine)
    Session = sessionmaker(bind=db_engine)
    session = Session()

    yield session

    session.close()
    Base.metadata.drop_all(db_engine)


@pytest.fixture
def mock_serial_streams():
    """
    Mock serial port streams for testing radio communication without hardware.

    Provides mock StreamReader and StreamWriter objects that simulate serial
    communication for testing RadioConnection without actual hardware.

    Returns:
        Tuple of (mock_reader, mock_writer) with testing helper methods
    """
    import asyncio
    from unittest.mock import AsyncMock, Mock

    # Create mock reader with buffer for simulating received data
    mock_reader = AsyncMock(spec=asyncio.StreamReader)
    mock_reader._buffer = bytearray()
    mock_reader._closed = False

    async def mock_read(n: int = -1) -> bytes:
        """Simulate reading from serial port."""
        if mock_reader._closed:
            return b""
        if not mock_reader._buffer:
            # On first read with empty buffer, wait a tiny bit to simulate I/O
            # Then return empty bytes to allow timeout handling
            await asyncio.sleep(0.001)
            return b""
        # Return available data
        if n == -1 or n >= len(mock_reader._buffer):
            data = bytes(mock_reader._buffer)
            mock_reader._buffer.clear()
        else:
            data = bytes(mock_reader._buffer[:n])
            mock_reader._buffer = mock_reader._buffer[n:]

        return data

    mock_reader.read = mock_read

    def feed_data(data: bytes) -> None:
        """Helper to feed data into the mock reader."""
        mock_reader._buffer.extend(data)

    mock_reader.feed_data = feed_data

    def close_reader() -> None:
        """Helper to simulate connection closure."""
        mock_reader._closed = True
        mock_reader._buffer.clear()

    mock_reader.close_connection = close_reader

    # Create mock writer
    from unittest.mock import MagicMock

    mock_writer = MagicMock(spec=asyncio.StreamWriter)
    mock_writer._buffer = bytearray()
    mock_writer._closing = False

    # Keep track of close state through side_effect
    def close_side_effect() -> None:
        """Side effect for close() to update state."""
        mock_writer._closing = True
        mock_writer._buffer.clear()

    mock_writer.close.side_effect = close_side_effect

    def write(data: bytes) -> None:
        """Simulate writing to serial port."""
        mock_writer._buffer.extend(data)

    mock_writer.write = write

    async def mock_drain() -> None:
        """Simulate draining write buffer."""
        await asyncio.sleep(0.001)

    mock_writer.drain = mock_drain

    def is_closing() -> bool:
        """Check if writer is closing."""
        return mock_writer._closing

    mock_writer.is_closing = is_closing

    async def wait_closed() -> None:
        """Wait for writer to close."""
        await asyncio.sleep(0.001)

    mock_writer.wait_closed = wait_closed

    def get_written_data() -> bytes:
        """Helper to get data written to the mock writer."""
        return bytes(mock_writer._buffer)

    mock_writer.get_written_data = get_written_data

    return mock_reader, mock_writer
