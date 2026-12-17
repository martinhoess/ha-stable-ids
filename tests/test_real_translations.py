"""Englische Namen mit HAs echtem Übersetzungs-Loader statt dem Test-Wörterbuch."""

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .conftest import DemoSensor, SensorDeviceClass, add, device


@pytest.fixture(autouse=True)
def en_translations():
    """Überschreibt die Patch-Fixture aus conftest: hier lädt HA selbst."""
    yield


async def test_device_class_name_real_loader(
    hass: HomeAssistant, manager, source_entry
) -> None:
    dev = device(hass, source_entry, "h1", "Bad Sensor")
    await manager.async_set_short_name(dev.id, "bath_sensor")
    await add(
        hass,
        source_entry,
        DemoSensor("u1", "h1", device_class=SensorDeviceClass.HUMIDITY),
        DemoSensor(
            "u2",
            "h1",
            device_class=SensorDeviceClass.SIGNAL_STRENGTH,
            entity_registry_enabled_default=False,
        ),
    )
    reg = er.async_get(hass)
    assert reg.async_get_entity_id("sensor", "demo_plat", "u1") == "sensor.bath_sensor_humidity"
    assert (
        reg.async_get_entity_id("sensor", "demo_plat", "u2")
        == "sensor.bath_sensor_signal_strength"
    )
