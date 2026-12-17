"""Gemeinsame Fixtures: Integration einrichten, Test-Plattform, englische Übersetzungen."""

from __future__ import annotations

import time
from typing import Any
from unittest.mock import patch

import pytest

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant.common import MockConfigEntry, MockEntityPlatform

from custom_components.stable_ids.const import DOMAIN
from custom_components.stable_ids.manager import StableIds

PLATFORM = "demo_plat"
EN = {
    "entity": {
        f"component.{PLATFORM}.entity.sensor.temperature.name": "Temperature",
        f"component.{PLATFORM}.entity.sensor.socket_power.name": "Socket {socket_id} power",
        f"component.{PLATFORM}.entity.sensor.poe_power.name": "PoE power",
        f"component.{PLATFORM}.entity.sensor.thermostat.name": "Thermostat",
    },
    "entity_component": {
        "component.sensor.entity_component.humidity.name": "Humidity",
        "component.sensor.entity_component.temperature.name": "Temperature",
    },
}

DE = {
    f"component.{PLATFORM}.entity.sensor.temperature.name": "Temperatur",
    f"component.{PLATFORM}.entity.sensor.socket_power.name": "Steckdose {socket_id} Leistung",
    f"component.{PLATFORM}.entity.sensor.poe_power.name": "PoE-Leistung",
    f"component.{PLATFORM}.entity.sensor.thermostat.name": "Thermostat",
}


async def _fake_translations(
    hass, language, category, integrations=None, config_flow=None
):  # noqa: ANN001
    if language != "en":  # Server-Sprache: echte Übersetzungen aus HA
        return await async_get_translations(
            hass, language, category, integrations, config_flow
        )
    return dict(EN.get(category, {}))


@pytest.fixture(autouse=True)
def en_translations():
    with patch(
        "custom_components.stable_ids.naming.async_get_translations", _fake_translations
    ):
        yield


@pytest.fixture
async def manager(hass: HomeAssistant, hass_storage) -> StableIds:
    hass.config.language = "de"
    # #5460 gilt als frisch abgerufen, sonst ginge beim Start eine Anfrage raus
    hass_storage.setdefault(
        DOMAIN,
        {"version": 1, "key": DOMAIN, "data": {"watch": {"checked": time.time()}}},
    )
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry.runtime_data


@pytest.fixture
def source_entry(hass: HomeAssistant) -> ConfigEntry:
    entry = MockConfigEntry(domain=PLATFORM, data={})
    entry.add_to_hass(hass)
    return entry


class DemoSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, uid: str, device: str, **attrs: Any) -> None:
        self._attr_unique_id = uid
        self._attr_device_info = DeviceInfo(identifiers={(PLATFORM, device)})
        self._attr_native_value = 1
        for key, value in attrs.items():
            setattr(self, f"_attr_{key}", value)


def area(hass: HomeAssistant, ascii_name: str, display: str) -> str:
    """Bereich wie bootstrap.py: englische ID, deutscher Name."""
    reg = ar.async_get(hass)
    created = reg.async_create(ascii_name)
    reg.async_update(created.id, name=display)
    return created.id


def device(
    hass: HomeAssistant,
    source: ConfigEntry,
    ident: str,
    name: str,
    area_id: str | None = None,
):
    return (
        dr.async_get(hass).async_get_or_create(
            config_entry_id=source.entry_id,
            identifiers={(PLATFORM, ident)},
            name=name,
            suggested_area=None,
        )
        if area_id is None
        else dr.async_get(hass).async_update_device(
            dr.async_get(hass)
            .async_get_or_create(
                config_entry_id=source.entry_id,
                identifiers={(PLATFORM, ident)},
                name=name,
            )
            .id,
            area_id=area_id,
        )
    )


async def add(
    hass: HomeAssistant,
    source: ConfigEntry,
    *entities: SensorEntity,
    domain: str = "sensor",
) -> None:
    platform = MockEntityPlatform(hass, domain=domain, platform_name=PLATFORM)
    platform.config_entry = source
    # wie in echt: original_name kommt in der Server-Sprache in die Registry
    await platform.platform_data.async_load_translations()
    platform.platform_data.platform_translations = DE
    await platform.async_add_entities(list(entities))
    await hass.async_block_till_done()


__all__ = ["DemoSensor", "SensorDeviceClass", "add", "area", "device"]
