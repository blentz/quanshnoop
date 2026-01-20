"""VFO preset management for UV-K5 radio."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from quanshnoop.radio.bandwidth import Bandwidth
from quanshnoop.radio.modulation import ModulationMode


@dataclass
class VFOPreset:
    """
    A complete VFO configuration.

    This represents a saved radio configuration including frequency,
    modulation, bandwidth, and optional tone/squelch settings.

    Attributes:
        name: Descriptive name for this preset
        frequency_hz: Center frequency in Hz
        modulation: Modulation mode (FM, AM, USB, LSB, etc.)
        bandwidth: Receiver bandwidth setting
        step_hz: Tuning step size in Hz
        ctcss_tx_index: TX CTCSS tone index (into CTCSS_TONES), None if disabled
        ctcss_rx_index: RX CTCSS tone index (into CTCSS_TONES), None if disabled
        dcs_tx_code: TX DCS code (octal format), None if disabled
        dcs_rx_code: RX DCS code (octal format), None if disabled
        power_percent: TX power level (0-100%)
        squelch_level: Squelch threshold (0-9)

    Example:
        >>> preset = VFOPreset(
        ...     name="2m Simplex",
        ...     frequency_hz=146_520_000,
        ...     modulation=ModulationMode.FM,
        ...     bandwidth=Bandwidth.NARROW,
        ... )
        >>> preset.frequency_mhz
        146.52
    """

    name: str
    frequency_hz: int
    modulation: ModulationMode = ModulationMode.FM
    bandwidth: Bandwidth = Bandwidth.WIDE
    step_hz: int = 25000
    ctcss_tx_index: int | None = None
    ctcss_rx_index: int | None = None
    dcs_tx_code: int | None = None
    dcs_rx_code: int | None = None
    power_percent: int = 100
    squelch_level: int = 5

    @property
    def frequency_mhz(self) -> float:
        """Get frequency in MHz."""
        return self.frequency_hz / 1_000_000

    def to_dict(self) -> dict[str, Any]:
        """
        Convert preset to dictionary for JSON serialization.

        Converts enum types to their string names for human-readable JSON.

        Returns:
            Dictionary representation of preset
        """
        data = asdict(self)
        # Convert enums to names for JSON serialization
        data["modulation"] = self.modulation.name
        data["bandwidth"] = self.bandwidth.name
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VFOPreset:
        """
        Create preset from dictionary.

        Converts string enum names back to enum instances.

        Args:
            data: Dictionary from JSON deserialization

        Returns:
            VFOPreset instance

        Raises:
            KeyError: If modulation or bandwidth name is invalid
            ValueError: If required fields are missing
        """
        # Convert string names back to enums
        data_copy = data.copy()
        if "modulation" in data_copy and isinstance(data_copy["modulation"], str):
            data_copy["modulation"] = ModulationMode[data_copy["modulation"]]
        if "bandwidth" in data_copy and isinstance(data_copy["bandwidth"], str):
            data_copy["bandwidth"] = Bandwidth[data_copy["bandwidth"]]
        return cls(**data_copy)


@dataclass
class PresetBank:
    """
    Collection of VFO presets.

    Manages saving/loading a group of presets to/from JSON files.

    Attributes:
        presets: List of VFOPreset instances

    Example:
        >>> bank = PresetBank()
        >>> bank.add(VFOPreset("FM Low", 88_100_000))
        >>> bank.save(Path("presets.json"))
        >>> loaded = PresetBank.load(Path("presets.json"))
        >>> loaded.get("FM Low").frequency_mhz
        88.1
    """

    presets: list[VFOPreset] = field(default_factory=list)

    def add(self, preset: VFOPreset) -> None:
        """
        Add a preset to the bank.

        Args:
            preset: VFOPreset to add
        """
        self.presets.append(preset)

    def remove(self, name: str) -> bool:
        """
        Remove a preset by name.

        Args:
            name: Name of preset to remove

        Returns:
            True if preset was found and removed, False otherwise
        """
        for i, p in enumerate(self.presets):
            if p.name == name:
                del self.presets[i]
                return True
        return False

    def get(self, name: str) -> VFOPreset | None:
        """
        Get a preset by name.

        Args:
            name: Name of preset to retrieve

        Returns:
            VFOPreset if found, None otherwise
        """
        for p in self.presets:
            if p.name == name:
                return p
        return None

    def list_names(self) -> list[str]:
        """
        Get list of all preset names.

        Returns:
            List of preset names in order
        """
        return [p.name for p in self.presets]

    def save(self, path: Path) -> None:
        """
        Save presets to JSON file.

        Args:
            path: Path to save JSON file

        Raises:
            OSError: If file cannot be written
        """
        data = {"presets": [p.to_dict() for p in self.presets]}
        path.write_text(json.dumps(data, indent=2))

    @classmethod
    def load(cls, path: Path) -> PresetBank:
        """
        Load presets from JSON file.

        Args:
            path: Path to JSON file

        Returns:
            PresetBank instance (empty if file doesn't exist)

        Raises:
            json.JSONDecodeError: If file contains invalid JSON
        """
        if not path.exists():
            return cls()
        data = json.loads(path.read_text())
        presets = [VFOPreset.from_dict(p) for p in data.get("presets", [])]
        return cls(presets=presets)


# Preset factory functions for common frequencies


def create_fm_broadcast_presets() -> list[VFOPreset]:
    """
    Create presets for FM broadcast band (88-108 MHz).

    Returns:
        List of FM broadcast presets covering low/mid/high band
    """
    return [
        VFOPreset(
            name="FM Low",
            frequency_hz=88_100_000,
            modulation=ModulationMode.FM,
            bandwidth=Bandwidth.WIDE,
        ),
        VFOPreset(
            name="FM Mid",
            frequency_hz=98_000_000,
            modulation=ModulationMode.FM,
            bandwidth=Bandwidth.WIDE,
        ),
        VFOPreset(
            name="FM High",
            frequency_hz=107_900_000,
            modulation=ModulationMode.FM,
            bandwidth=Bandwidth.WIDE,
        ),
    ]


def create_ham_band_presets() -> list[VFOPreset]:
    """
    Create presets for common amateur radio frequencies.

    Returns:
        List of ham radio presets for popular calling frequencies
    """
    return [
        VFOPreset(
            name="2m Call",
            frequency_hz=146_520_000,
            modulation=ModulationMode.FM,
            bandwidth=Bandwidth.NARROW,
        ),
        VFOPreset(
            name="70cm Call",
            frequency_hz=446_000_000,
            modulation=ModulationMode.FM,
            bandwidth=Bandwidth.NARROW,
        ),
        VFOPreset(
            name="10m FM",
            frequency_hz=29_600_000,
            modulation=ModulationMode.FM,
            bandwidth=Bandwidth.NARROW,
        ),
    ]


def create_airband_presets() -> list[VFOPreset]:
    """
    Create presets for aviation band (118-137 MHz).

    Returns:
        List of airband presets for common frequencies
    """
    return [
        VFOPreset(
            name="Tower",
            frequency_hz=118_100_000,
            modulation=ModulationMode.AM,
            bandwidth=Bandwidth.NARROW,
        ),
        VFOPreset(
            name="Ground",
            frequency_hz=121_900_000,
            modulation=ModulationMode.AM,
            bandwidth=Bandwidth.NARROW,
        ),
        VFOPreset(
            name="Emergency",
            frequency_hz=121_500_000,
            modulation=ModulationMode.AM,
            bandwidth=Bandwidth.NARROW,
        ),
    ]
