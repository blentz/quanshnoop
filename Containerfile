# Quanshnoop Development Container
# Python 3.11-slim base image for minimal footprint
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    # Build tools for native extensions
    gcc \
    # For pyserial USB access
    udev \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast Python package management
# https://github.com/astral-sh/uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Set working directory
WORKDIR /app

# Copy project files
COPY pyproject.toml ./
COPY src/ ./src/

# Install dependencies using uv
# --system flag installs packages into the system Python instead of creating a venv
RUN uv pip install --system -e ".[dev]"

# Expose ports:
# - 6543: Pyramid web framework (HTTP)
# - 5006: Bokeh server (WebSocket for real-time spectrum display)
EXPOSE 6543 5006

# USB Serial Device Passthrough Notes:
# =====================================
# To access the Quansheng UV-K5 radio via USB programming cable:
#
# With Podman:
#   podman run --device=/dev/ttyUSB0:/dev/ttyUSB0 -p 6543:6543 -p 5006:5006 quanshnoop
#
# With Docker:
#   docker run --device=/dev/ttyUSB0:/dev/ttyUSB0 -p 6543:6543 -p 5006:5006 quanshnoop
#
# For CH340 USB-Serial chips, the device typically appears as /dev/ttyUSB0
# Verify with: dmesg | grep tty
#
# User inside container needs permissions - add to dialout group or run with appropriate
# capabilities if needed:
#   --group-add dialout
#
# Alternative for rootless podman with device access:
#   podman run --privileged --device=/dev/ttyUSB0 -p 6543:6543 -p 5006:5006 quanshnoop

# Default command: run development server
CMD ["pserve", "development.ini"]
