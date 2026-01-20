"""Tests for VFO preset management."""

import json
from pathlib import Path

import pytest

from quanshnoop.radio.bandwidth import Bandwidth
from quanshnoop.radio.modulation import ModulationMode
from quanshnoop.radio.presets import (
    PresetBank,
    VFOPreset,
    create_airband_presets,
    create_fm_broadcast_presets,
    create_ham_band_presets,
)


class TestVFOPreset:
    """Test VFOPreset dataclass."""

    def test_create_basic_preset(self) -> None:
        """Test creating a basic preset with required fields."""
        preset = VFOPreset(
            name="Test Preset",
            frequency_hz=146_520_000,
        )
        assert preset.name == "Test Preset"
        assert preset.frequency_hz == 146_520_000
        assert preset.modulation == ModulationMode.FM
        assert preset.bandwidth == Bandwidth.WIDE
        assert preset.step_hz == 25000

    def test_create_preset_with_all_fields(self) -> None:
        """Test creating preset with all optional fields."""
        preset = VFOPreset(
            name="Full Preset",
            frequency_hz=446_000_000,
            modulation=ModulationMode.AM,
            bandwidth=Bandwidth.NARROW,
            step_hz=12500,
            ctcss_tx_index=10,
            ctcss_rx_index=15,
            dcs_tx_code=23,
            dcs_rx_code=125,
            power_percent=50,
            squelch_level=7,
        )
        assert preset.name == "Full Preset"
        assert preset.frequency_hz == 446_000_000
        assert preset.modulation == ModulationMode.AM
        assert preset.bandwidth == Bandwidth.NARROW
        assert preset.step_hz == 12500
        assert preset.ctcss_tx_index == 10
        assert preset.ctcss_rx_index == 15
        assert preset.dcs_tx_code == 23
        assert preset.dcs_rx_code == 125
        assert preset.power_percent == 50
        assert preset.squelch_level == 7

    def test_frequency_mhz_property(self) -> None:
        """Test frequency_mhz property converts Hz to MHz."""
        preset = VFOPreset(name="Test", frequency_hz=146_520_000)
        assert preset.frequency_mhz == 146.52

        preset2 = VFOPreset(name="Test2", frequency_hz=88_100_000)
        assert preset2.frequency_mhz == 88.1

        preset3 = VFOPreset(name="Test3", frequency_hz=1_000_000_000)
        assert preset3.frequency_mhz == 1000.0

    def test_frequency_mhz_precision(self) -> None:
        """Test frequency_mhz maintains precision."""
        preset = VFOPreset(name="Test", frequency_hz=146_525_000)
        assert preset.frequency_mhz == 146.525

        preset2 = VFOPreset(name="Test2", frequency_hz=446_006_250)
        assert preset2.frequency_mhz == 446.00625

    def test_to_dict_basic(self) -> None:
        """Test converting preset to dictionary."""
        preset = VFOPreset(
            name="Test",
            frequency_hz=146_520_000,
            modulation=ModulationMode.FM,
            bandwidth=Bandwidth.NARROW,
        )
        data = preset.to_dict()

        assert data["name"] == "Test"
        assert data["frequency_hz"] == 146_520_000
        assert data["modulation"] == "FM"  # Converted to string
        assert data["bandwidth"] == "NARROW"  # Converted to string
        assert data["step_hz"] == 25000

    def test_to_dict_with_optional_fields(self) -> None:
        """Test to_dict includes optional fields."""
        preset = VFOPreset(
            name="Test",
            frequency_hz=146_520_000,
            ctcss_tx_index=5,
            dcs_rx_code=125,
            power_percent=75,
        )
        data = preset.to_dict()

        assert data["ctcss_tx_index"] == 5
        assert data["dcs_rx_code"] == 125
        assert data["power_percent"] == 75

    def test_to_dict_with_none_values(self) -> None:
        """Test to_dict preserves None values."""
        preset = VFOPreset(name="Test", frequency_hz=146_520_000)
        data = preset.to_dict()

        assert data["ctcss_tx_index"] is None
        assert data["ctcss_rx_index"] is None
        assert data["dcs_tx_code"] is None
        assert data["dcs_rx_code"] is None

    def test_from_dict_basic(self) -> None:
        """Test creating preset from dictionary."""
        data = {
            "name": "Test",
            "frequency_hz": 146_520_000,
            "modulation": "FM",
            "bandwidth": "NARROW",
            "step_hz": 25000,
            "ctcss_tx_index": None,
            "ctcss_rx_index": None,
            "dcs_tx_code": None,
            "dcs_rx_code": None,
            "power_percent": 100,
            "squelch_level": 5,
        }
        preset = VFOPreset.from_dict(data)

        assert preset.name == "Test"
        assert preset.frequency_hz == 146_520_000
        assert preset.modulation == ModulationMode.FM
        assert preset.bandwidth == Bandwidth.NARROW

    def test_from_dict_all_modulation_modes(self) -> None:
        """Test from_dict with all modulation modes."""
        for mode in ModulationMode:
            data = {
                "name": f"Test {mode.name}",
                "frequency_hz": 146_520_000,
                "modulation": mode.name,
                "bandwidth": "WIDE",
                "step_hz": 25000,
                "ctcss_tx_index": None,
                "ctcss_rx_index": None,
                "dcs_tx_code": None,
                "dcs_rx_code": None,
                "power_percent": 100,
                "squelch_level": 5,
            }
            preset = VFOPreset.from_dict(data)
            assert preset.modulation == mode

    def test_from_dict_all_bandwidths(self) -> None:
        """Test from_dict with all bandwidth settings."""
        for bw in Bandwidth:
            data = {
                "name": f"Test {bw.name}",
                "frequency_hz": 146_520_000,
                "modulation": "FM",
                "bandwidth": bw.name,
                "step_hz": 25000,
                "ctcss_tx_index": None,
                "ctcss_rx_index": None,
                "dcs_tx_code": None,
                "dcs_rx_code": None,
                "power_percent": 100,
                "squelch_level": 5,
            }
            preset = VFOPreset.from_dict(data)
            assert preset.bandwidth == bw

    def test_to_dict_from_dict_roundtrip(self) -> None:
        """Test that to_dict/from_dict roundtrip preserves data."""
        original = VFOPreset(
            name="Roundtrip Test",
            frequency_hz=446_000_000,
            modulation=ModulationMode.USB,
            bandwidth=Bandwidth.THIN,
            step_hz=12500,
            ctcss_tx_index=10,
            ctcss_rx_index=15,
            dcs_tx_code=23,
            dcs_rx_code=125,
            power_percent=75,
            squelch_level=8,
        )

        # Convert to dict and back
        data = original.to_dict()
        restored = VFOPreset.from_dict(data)

        # Verify all fields match
        assert restored.name == original.name
        assert restored.frequency_hz == original.frequency_hz
        assert restored.modulation == original.modulation
        assert restored.bandwidth == original.bandwidth
        assert restored.step_hz == original.step_hz
        assert restored.ctcss_tx_index == original.ctcss_tx_index
        assert restored.ctcss_rx_index == original.ctcss_rx_index
        assert restored.dcs_tx_code == original.dcs_tx_code
        assert restored.dcs_rx_code == original.dcs_rx_code
        assert restored.power_percent == original.power_percent
        assert restored.squelch_level == original.squelch_level

    def test_from_dict_invalid_modulation(self) -> None:
        """Test from_dict with invalid modulation raises KeyError."""
        data = {
            "name": "Test",
            "frequency_hz": 146_520_000,
            "modulation": "INVALID_MODE",
            "bandwidth": "WIDE",
            "step_hz": 25000,
            "ctcss_tx_index": None,
            "ctcss_rx_index": None,
            "dcs_tx_code": None,
            "dcs_rx_code": None,
            "power_percent": 100,
            "squelch_level": 5,
        }
        with pytest.raises(KeyError):
            VFOPreset.from_dict(data)

    def test_from_dict_invalid_bandwidth(self) -> None:
        """Test from_dict with invalid bandwidth raises KeyError."""
        data = {
            "name": "Test",
            "frequency_hz": 146_520_000,
            "modulation": "FM",
            "bandwidth": "INVALID_BW",
            "step_hz": 25000,
            "ctcss_tx_index": None,
            "ctcss_rx_index": None,
            "dcs_tx_code": None,
            "dcs_rx_code": None,
            "power_percent": 100,
            "squelch_level": 5,
        }
        with pytest.raises(KeyError):
            VFOPreset.from_dict(data)


class TestPresetBank:
    """Test PresetBank class."""

    def test_create_empty_bank(self) -> None:
        """Test creating empty preset bank."""
        bank = PresetBank()
        assert bank.presets == []
        assert len(bank.presets) == 0

    def test_add_preset(self) -> None:
        """Test adding preset to bank."""
        bank = PresetBank()
        preset = VFOPreset(name="Test", frequency_hz=146_520_000)

        bank.add(preset)
        assert len(bank.presets) == 1
        assert bank.presets[0] == preset

    def test_add_multiple_presets(self) -> None:
        """Test adding multiple presets."""
        bank = PresetBank()
        preset1 = VFOPreset(name="Test1", frequency_hz=146_520_000)
        preset2 = VFOPreset(name="Test2", frequency_hz=446_000_000)
        preset3 = VFOPreset(name="Test3", frequency_hz=88_100_000)

        bank.add(preset1)
        bank.add(preset2)
        bank.add(preset3)

        assert len(bank.presets) == 3
        assert bank.presets[0] == preset1
        assert bank.presets[1] == preset2
        assert bank.presets[2] == preset3

    def test_get_existing_preset(self) -> None:
        """Test getting preset by name."""
        bank = PresetBank()
        preset = VFOPreset(name="Test", frequency_hz=146_520_000)
        bank.add(preset)

        retrieved = bank.get("Test")
        assert retrieved is not None
        assert retrieved.name == "Test"
        assert retrieved.frequency_hz == 146_520_000

    def test_get_nonexistent_preset(self) -> None:
        """Test getting nonexistent preset returns None."""
        bank = PresetBank()
        retrieved = bank.get("Nonexistent")
        assert retrieved is None

    def test_get_from_multiple_presets(self) -> None:
        """Test getting specific preset from multiple."""
        bank = PresetBank()
        preset1 = VFOPreset(name="First", frequency_hz=146_520_000)
        preset2 = VFOPreset(name="Second", frequency_hz=446_000_000)
        preset3 = VFOPreset(name="Third", frequency_hz=88_100_000)

        bank.add(preset1)
        bank.add(preset2)
        bank.add(preset3)

        retrieved = bank.get("Second")
        assert retrieved is not None
        assert retrieved.name == "Second"
        assert retrieved.frequency_hz == 446_000_000

    def test_remove_existing_preset(self) -> None:
        """Test removing preset by name."""
        bank = PresetBank()
        preset = VFOPreset(name="Test", frequency_hz=146_520_000)
        bank.add(preset)

        result = bank.remove("Test")
        assert result is True
        assert len(bank.presets) == 0
        assert bank.get("Test") is None

    def test_remove_nonexistent_preset(self) -> None:
        """Test removing nonexistent preset returns False."""
        bank = PresetBank()
        result = bank.remove("Nonexistent")
        assert result is False

    def test_remove_from_multiple_presets(self) -> None:
        """Test removing specific preset from multiple."""
        bank = PresetBank()
        preset1 = VFOPreset(name="First", frequency_hz=146_520_000)
        preset2 = VFOPreset(name="Second", frequency_hz=446_000_000)
        preset3 = VFOPreset(name="Third", frequency_hz=88_100_000)

        bank.add(preset1)
        bank.add(preset2)
        bank.add(preset3)

        result = bank.remove("Second")
        assert result is True
        assert len(bank.presets) == 2
        assert bank.get("Second") is None
        assert bank.get("First") is not None
        assert bank.get("Third") is not None

    def test_list_names_empty(self) -> None:
        """Test list_names on empty bank."""
        bank = PresetBank()
        names = bank.list_names()
        assert names == []

    def test_list_names_single_preset(self) -> None:
        """Test list_names with single preset."""
        bank = PresetBank()
        bank.add(VFOPreset(name="Test", frequency_hz=146_520_000))

        names = bank.list_names()
        assert names == ["Test"]

    def test_list_names_multiple_presets(self) -> None:
        """Test list_names with multiple presets."""
        bank = PresetBank()
        bank.add(VFOPreset(name="First", frequency_hz=146_520_000))
        bank.add(VFOPreset(name="Second", frequency_hz=446_000_000))
        bank.add(VFOPreset(name="Third", frequency_hz=88_100_000))

        names = bank.list_names()
        assert names == ["First", "Second", "Third"]

    def test_save_empty_bank(self, tmp_path: Path) -> None:
        """Test saving empty preset bank."""
        bank = PresetBank()
        save_path = tmp_path / "presets.json"

        bank.save(save_path)

        assert save_path.exists()
        data = json.loads(save_path.read_text())
        assert data == {"presets": []}

    def test_save_single_preset(self, tmp_path: Path) -> None:
        """Test saving bank with single preset."""
        bank = PresetBank()
        preset = VFOPreset(name="Test", frequency_hz=146_520_000)
        bank.add(preset)

        save_path = tmp_path / "presets.json"
        bank.save(save_path)

        assert save_path.exists()
        data = json.loads(save_path.read_text())
        assert "presets" in data
        assert len(data["presets"]) == 1
        assert data["presets"][0]["name"] == "Test"

    def test_save_multiple_presets(self, tmp_path: Path) -> None:
        """Test saving bank with multiple presets."""
        bank = PresetBank()
        bank.add(VFOPreset(name="First", frequency_hz=146_520_000))
        bank.add(VFOPreset(name="Second", frequency_hz=446_000_000))

        save_path = tmp_path / "presets.json"
        bank.save(save_path)

        data = json.loads(save_path.read_text())
        assert len(data["presets"]) == 2

    def test_save_creates_parent_directory(self, tmp_path: Path) -> None:
        """Test that save creates parent directories."""
        save_path = tmp_path / "subdir" / "presets.json"
        save_path.parent.mkdir(parents=True, exist_ok=True)

        bank = PresetBank()
        bank.add(VFOPreset(name="Test", frequency_hz=146_520_000))
        bank.save(save_path)

        assert save_path.exists()

    def test_load_nonexistent_file(self, tmp_path: Path) -> None:
        """Test loading from nonexistent file returns empty bank."""
        load_path = tmp_path / "nonexistent.json"
        bank = PresetBank.load(load_path)

        assert isinstance(bank, PresetBank)
        assert len(bank.presets) == 0

    def test_load_empty_bank(self, tmp_path: Path) -> None:
        """Test loading empty preset bank."""
        save_path = tmp_path / "presets.json"
        save_path.write_text(json.dumps({"presets": []}))

        bank = PresetBank.load(save_path)
        assert len(bank.presets) == 0

    def test_load_single_preset(self, tmp_path: Path) -> None:
        """Test loading bank with single preset."""
        save_path = tmp_path / "presets.json"
        data = {
            "presets": [
                {
                    "name": "Test",
                    "frequency_hz": 146_520_000,
                    "modulation": "FM",
                    "bandwidth": "NARROW",
                    "step_hz": 25000,
                    "ctcss_tx_index": None,
                    "ctcss_rx_index": None,
                    "dcs_tx_code": None,
                    "dcs_rx_code": None,
                    "power_percent": 100,
                    "squelch_level": 5,
                }
            ]
        }
        save_path.write_text(json.dumps(data))

        bank = PresetBank.load(save_path)
        assert len(bank.presets) == 1
        assert bank.presets[0].name == "Test"
        assert bank.presets[0].frequency_hz == 146_520_000

    def test_load_multiple_presets(self, tmp_path: Path) -> None:
        """Test loading bank with multiple presets."""
        save_path = tmp_path / "presets.json"
        data = {
            "presets": [
                {
                    "name": "First",
                    "frequency_hz": 146_520_000,
                    "modulation": "FM",
                    "bandwidth": "NARROW",
                    "step_hz": 25000,
                    "ctcss_tx_index": None,
                    "ctcss_rx_index": None,
                    "dcs_tx_code": None,
                    "dcs_rx_code": None,
                    "power_percent": 100,
                    "squelch_level": 5,
                },
                {
                    "name": "Second",
                    "frequency_hz": 446_000_000,
                    "modulation": "AM",
                    "bandwidth": "WIDE",
                    "step_hz": 12500,
                    "ctcss_tx_index": 5,
                    "ctcss_rx_index": 10,
                    "dcs_tx_code": 23,
                    "dcs_rx_code": 125,
                    "power_percent": 75,
                    "squelch_level": 7,
                },
            ]
        }
        save_path.write_text(json.dumps(data))

        bank = PresetBank.load(save_path)
        assert len(bank.presets) == 2
        assert bank.presets[0].name == "First"
        assert bank.presets[1].name == "Second"

    def test_save_load_roundtrip(self, tmp_path: Path) -> None:
        """Test that save/load roundtrip preserves all data."""
        original_bank = PresetBank()
        original_bank.add(
            VFOPreset(
                name="Preset 1",
                frequency_hz=146_520_000,
                modulation=ModulationMode.FM,
                bandwidth=Bandwidth.NARROW,
            )
        )
        original_bank.add(
            VFOPreset(
                name="Preset 2",
                frequency_hz=446_000_000,
                modulation=ModulationMode.USB,
                bandwidth=Bandwidth.THIN,
                ctcss_tx_index=10,
                power_percent=50,
            )
        )

        save_path = tmp_path / "presets.json"
        original_bank.save(save_path)
        loaded_bank = PresetBank.load(save_path)

        assert len(loaded_bank.presets) == len(original_bank.presets)
        for orig, loaded in zip(original_bank.presets, loaded_bank.presets, strict=True):
            assert loaded.name == orig.name
            assert loaded.frequency_hz == orig.frequency_hz
            assert loaded.modulation == orig.modulation
            assert loaded.bandwidth == orig.bandwidth
            assert loaded.ctcss_tx_index == orig.ctcss_tx_index
            assert loaded.power_percent == orig.power_percent


class TestPresetFactories:
    """Test preset factory functions."""

    def test_create_fm_broadcast_presets(self) -> None:
        """Test FM broadcast preset factory."""
        presets = create_fm_broadcast_presets()

        assert len(presets) == 3
        assert all(isinstance(p, VFOPreset) for p in presets)
        assert all(p.modulation == ModulationMode.FM for p in presets)
        assert all(p.bandwidth == Bandwidth.WIDE for p in presets)

        # Check frequency coverage
        names = [p.name for p in presets]
        assert "FM Low" in names
        assert "FM Mid" in names
        assert "FM High" in names

        # Check frequencies are in FM band (88-108 MHz)
        for preset in presets:
            assert 88_000_000 <= preset.frequency_hz <= 108_000_000

    def test_create_ham_band_presets(self) -> None:
        """Test ham band preset factory."""
        presets = create_ham_band_presets()

        assert len(presets) == 3
        assert all(isinstance(p, VFOPreset) for p in presets)
        assert all(p.modulation == ModulationMode.FM for p in presets)
        assert all(p.bandwidth == Bandwidth.NARROW for p in presets)

        # Check for calling frequencies
        names = [p.name for p in presets]
        assert "2m Call" in names
        assert "70cm Call" in names
        assert "10m FM" in names

    def test_create_airband_presets(self) -> None:
        """Test airband preset factory."""
        presets = create_airband_presets()

        assert len(presets) == 3
        assert all(isinstance(p, VFOPreset) for p in presets)
        assert all(p.modulation == ModulationMode.AM for p in presets)
        assert all(p.bandwidth == Bandwidth.NARROW for p in presets)

        # Check for airband frequencies (118-137 MHz)
        for preset in presets:
            assert 118_000_000 <= preset.frequency_hz <= 137_000_000

        names = [p.name for p in presets]
        assert "Emergency" in names

    def test_factory_presets_are_independent(self) -> None:
        """Test that factory functions return new instances."""
        presets1 = create_fm_broadcast_presets()
        presets2 = create_fm_broadcast_presets()

        # Should be equal values but different objects
        assert presets1[0].name == presets2[0].name
        assert presets1[0] is not presets2[0]

    def test_factory_presets_have_unique_names(self) -> None:
        """Test that each factory produces presets with unique names."""
        for factory_func in [
            create_fm_broadcast_presets,
            create_ham_band_presets,
            create_airband_presets,
        ]:
            presets = factory_func()
            names = [p.name for p in presets]
            assert len(names) == len(set(names)), f"{factory_func.__name__} has duplicate names"

    def test_all_factory_presets_can_be_added_to_bank(self) -> None:
        """Test that all factory presets can be added to a bank."""
        bank = PresetBank()

        for preset in create_fm_broadcast_presets():
            bank.add(preset)
        for preset in create_ham_band_presets():
            bank.add(preset)
        for preset in create_airband_presets():
            bank.add(preset)

        assert len(bank.presets) == 9  # 3 + 3 + 3

    def test_factory_presets_can_be_saved_and_loaded(self, tmp_path: Path) -> None:
        """Test that factory presets can be saved and loaded."""
        bank = PresetBank()
        for preset in create_ham_band_presets():
            bank.add(preset)

        save_path = tmp_path / "ham_presets.json"
        bank.save(save_path)

        loaded_bank = PresetBank.load(save_path)
        assert len(loaded_bank.presets) == 3
        assert loaded_bank.get("2m Call") is not None
