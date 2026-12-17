"""rename-log."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .conftest import DemoSensor, SensorDeviceClass, add, area, device


async def _three(hass, manager, source_entry):  # noqa: ANN001, ANN202
    dev = device(hass, source_entry, "t1", "Thermostat")
    await add(
        hass,
        source_entry,
        DemoSensor("u1", "t1", translation_key="temperature"),
        DemoSensor("u2", "t1", device_class=SensorDeviceClass.HUMIDITY),
        DemoSensor("u3", "t1", translation_key="poe_power"),
    )
    before = [
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", u)
        for u in ("u1", "u2", "u3")
    ]
    await manager.async_set_short_name(dev.id, "thermo")
    return dev, before


async def test_log_entry_written(hass: HomeAssistant, manager, source_entry) -> None:
    dev = device(hass, source_entry, "t1", "Thermostat")
    await manager.async_set_short_name(dev.id, "thermo")
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    (item,) = manager.data["log"]
    assert item["new"] == "sensor.thermo_temperature"
    assert item["old"] != item["new"] and item["reason"] == "new" and item["at"]


async def test_undo_all(hass: HomeAssistant, manager, source_entry) -> None:
    _dev, before = await _three(hass, manager, source_entry)
    result = await hass.services.async_call(
        "stable_ids", "undo", {}, blocking=True, return_response=True
    )
    await hass.async_block_till_done()
    now = [
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", u)
        for u in ("u1", "u2", "u3")
    ]
    assert now == before
    assert sorted(r["entity_id"] for r in result["renamed"]) == sorted(before)
    assert manager.data["log"] == []


async def test_undo_skips_taken(hass: HomeAssistant, manager, source_entry) -> None:
    _dev, before = await _three(hass, manager, source_entry)
    hass.states.async_set(before[0], "fremd")
    result = await manager.async_undo(None)
    assert {
        "entity_id": "sensor.thermo_temperature",
        "old": before[0],
        "reason": "taken",
    } in result["skipped"]
    assert (
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.thermo_temperature"
    )


async def test_undo_not_reapplied(hass: HomeAssistant, manager, source_entry) -> None:
    dev, before = await _three(hass, manager, source_entry)
    await manager.async_undo(dev.id)
    await hass.async_block_till_done()
    assert (
        await manager.async_check() == []
    )  # Stillhalten: keine Befunde, keine Umbenennung
    assert [
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", u)
        for u in ("u1", "u2", "u3")
    ] == before
    await manager.async_set_short_name(
        dev.id, "thermostat"
    )  # Kurzname geändert: wieder aktiv
    assert (
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.thermostat_temperature"
    )


async def test_undo_keeps_chain(hass: HomeAssistant, manager, source_entry) -> None:
    """Geht der spätere Schritt nicht zurück, bleibt auch der frühere im Protokoll."""
    kitchen = area(hass, "Kitchen", "Küche")
    hall = area(hass, "Hall", "Flur")
    dev = device(hass, source_entry, "f1", "Kühlschrank", kitchen)
    await manager.async_set_short_name(dev.id, "fridge")
    await add(hass, source_entry, DemoSensor("u1", "f1", translation_key="temperature"))
    first = manager.data["log"][0]["old"]
    dr.async_get(hass).async_update_device(dev.id, area_id=hall)
    await hass.async_block_till_done()
    assert len(manager.data["log"]) == 2
    hass.states.async_set("sensor.kitchen_fridge_temperature", "fremd")
    await manager.async_undo(None)
    assert len(manager.data["log"]) == 2
    hass.states.async_remove("sensor.kitchen_fridge_temperature")
    await manager.async_undo(None)
    assert er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1") == first
    assert manager.data["log"] == []
