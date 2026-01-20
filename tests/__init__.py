"""
Test suite for Quanshnoop.

This package contains unit tests, integration tests, and test fixtures
for all components of the Quanshnoop application.

Test Organization:
    - test_protocol.py: Radio protocol packet framing and encryption
    - test_commands.py: Command encoding and decoding
    - test_scanner.py: Spectrum scanning logic
    - test_models.py: Database models and queries
    - conftest.py: Shared pytest fixtures

Markers:
    - integration: Tests requiring hardware (radio connected)
    - slow: Long-running tests

Usage:
    # Run all tests
    pytest

    # Skip integration tests (no hardware required)
    pytest -m "not integration"

    # Run with coverage
    pytest --cov=quanshnoop --cov-report=html
"""
