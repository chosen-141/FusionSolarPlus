"""Exercise the plant sensor without importing the Home Assistant runtime."""

import ast
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture(scope="module")
def plant_sensor():
    # The release branch runs pytest without Home Assistant installed. Load the
    # actual sensor class with just the coordinator and entity ID plumbing stubbed.
    path = (
        Path(__file__).resolve().parents[1]
        / "custom_components/fusionsolarplus/devices/plant/sensor.py"
    )
    sensor = next(
        node
        for node in ast.parse(path.read_text()).body
        if isinstance(node, ast.ClassDef) and node.name == "FusionSolarPlantSensor"
    )

    class CoordinatorEntity:
        def __init__(self, coordinator):
            self.coordinator = coordinator

    scope = {
        "CoordinatorEntity": CoordinatorEntity,
        "SensorEntity": object,
        "SensorStateClass": SimpleNamespace(
            MEASUREMENT="measurement", TOTAL_INCREASING="total_increasing"
        ),
        "datetime": datetime,
        "timedelta": timedelta,
        "ENTITY_ID_FORMAT": "sensor.{}",
        "generate_entity_id": lambda fmt, name, hass: fmt.format(name),
    }
    exec(compile(ast.Module(body=[sensor], type_ignores=[]), path, "exec"), scope)
    return scope["FusionSolarPlantSensor"]


def readings(sensor_type, key, state_class, samples):
    coordinator = SimpleNamespace(data={}, hass=None)
    sensor = sensor_type(
        coordinator,
        key,
        key,
        "kW" if state_class == "measurement" else "kWh",
        {"identifiers": {("fusionsolarplus", "plant")}},
        state_class=state_class,
    )
    result = []
    for sample in samples:
        coordinator.data[key] = sample
        result.append(sensor.native_value)
    return result


@pytest.mark.parametrize(
    "key",
    ["flow_grid_power", "flow_load_power", "flow_solar_power", "flow_battery_power"],
)
def test_power_can_step_up_and_stay_high(plant_sensor, key):
    samples = [0.649, "7.2", 7.3, None, "unavailable", 7.1, 0.507, -6, 0]
    assert readings(plant_sensor, key, "measurement", samples) == [
        0.649,
        7.2,
        7.3,
        None,
        None,
        7.1,
        0.507,
        -6,
        0,
    ]


def test_energy_counter_still_rejects_spikes_and_drops(plant_sensor):
    assert readings(
        plant_sensor,
        "dailyEnergy",
        "total_increasing",
        [10, 20, 11, 5, 12, 0, 1],
    ) == [10, None, 11, None, 12, 0, 1]
