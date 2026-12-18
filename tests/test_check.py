"""id-check."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir

from custom_components.stable_ids.const import WATCH_URL

from .conftest import DemoSensor, add, device


async def test_check_clean(hass: HomeAssistant, manager, source_entry) -> None:
    dev = device(hass, source_entry, "t1", "Thermostat")
    await manager.async_set_short_name(dev.id, "thermo")
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    result = await hass.services.async_call(
        "stable_ids", "check", {}, blocking=True, return_response=True
    )
    assert result == {"findings": []}


async def test_check_no_short_name(hass: HomeAssistant, manager, source_entry) -> None:
    dev = device(hass, source_entry, "t1", "Thermostat")
    findings = await manager.async_check()
    assert findings == [
        {"kind": "no_short_name", "device_id": dev.id, "device": "Thermostat"}
    ]


async def test_check_helper_umlaut(hass: HomeAssistant, manager) -> None:
    reg = er.async_get(hass)
    reg.async_get_or_create(
        "input_boolean",
        "input_boolean",
        "k1",
        suggested_object_id="kuche_licht_aus",
        original_name="Küche Licht aus",
    )
    findings = await manager.async_check()
    assert {
        "kind": "helper_umlaut",
        "entity_id": "input_boolean.kuche_licht_aus",
    } in findings


async def test_repairs_follow_findings(hass: HomeAssistant, manager) -> None:
    reg = er.async_get(hass)
    entry = reg.async_get_or_create(
        "input_boolean",
        "input_boolean",
        "k1",
        suggested_object_id="kuche_licht_aus",
        original_name="Küche Licht aus",
    )
    await manager.async_check()
    issues = ir.async_get(hass)
    assert issues.async_get_issue(
        "stable_ids", "finding_helper_umlaut_input_boolean.kuche_licht_aus"
    )
    reg.async_update_entity(
        entry.entity_id, new_entity_id="input_boolean.kitchen_light_off"
    )
    await manager.async_check()
    assert (
        issues.async_get_issue(
            "stable_ids", "finding_helper_umlaut_input_boolean.kuche_licht_aus"
        )
        is None
    )


async def test_watch_5460_new_comment(
    hass: HomeAssistant, manager, aioclient_mock
) -> None:
    aioclient_mock.get(WATCH_URL, json={"comments": 3, "state": "open"})
    await manager.async_watch()
    # erster Abruf: nur Stand merken
    assert not [i for (d, i) in ir.async_get(hass).issues if i.startswith("watch_")]
    aioclient_mock.clear_requests()
    aioclient_mock.get(WATCH_URL, json={"comments": 4, "state": "open"})
    await manager.async_watch()
    issue = ir.async_get(hass).async_get_issue("stable_ids", "watch_5460_4_open")
    assert issue is not None and issue.learn_more_url.endswith("/5460")
    assert issue.is_persistent  # übersteht den Neustart
    assert issue.config_entry_id == manager.entry_id
    assert manager.data["watch"]["comments"] == 4
    # ignoriert, dann neuer Kommentar: neue Meldung, alte weg
    ir.async_ignore_issue(hass, "stable_ids", "watch_5460_4_open", True)
    aioclient_mock.clear_requests()
    aioclient_mock.get(WATCH_URL, json={"comments": 5, "state": "open"})
    await manager.async_watch()
    issues = ir.async_get(hass)
    assert issues.async_get_issue("stable_ids", "watch_5460_4_open") is None
    assert issues.async_get_issue("stable_ids", "watch_5460_5_open").dismissed_version is None


async def test_watch_5460_offline(hass: HomeAssistant, manager, aioclient_mock) -> None:
    manager.data["watch"].update(comments=3, state="open")
    aioclient_mock.get(WATCH_URL, status=503)
    await manager.async_watch()
    assert not [i for (d, i) in ir.async_get(hass).issues if i.startswith("watch_")]
    assert manager.data["watch"]["comments"] == 3


async def test_check_mismatch_not_used(hass: HomeAssistant, manager, source_entry) -> None:
    """Abweichende ID, die nichts nutzt, ist kein Befund „verwendet“."""
    dev = device(hass, source_entry, "t1", "Thermostat")
    await manager.async_set_short_name(dev.id, "thermo")
    hass.states.async_set("sensor.thermo_temperature", "1")
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    hass.states.async_remove("sensor.thermo_temperature")
    entity_id = er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
    assert await manager.async_check() == [
        {"kind": "mismatch", "entity_id": entity_id, "expected": "sensor.thermo_temperature"}
    ]
    issue = ir.async_get(hass).async_get_issue("stable_ids", f"finding_mismatch_{entity_id}")
    assert issue.config_entry_id == manager.entry_id


async def test_check_disabled_no_english_name_skipped(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """Deaktiviert fehlt nur der englische Name: kein Befund, beim Aktivieren wird neu berechnet."""
    dev = device(hass, source_entry, "t1", "Thermostat")
    await manager.async_set_short_name(dev.id, "thermo")
    # Platzhalter im Übersetzungstext: ohne lebendes Objekt nicht berechenbar (wie Homematic-Systemvariablen)
    await add(
        hass,
        source_entry,
        DemoSensor(
            "u1",
            "t1",
            translation_key="socket_power",
            translation_placeholders={"socket_id": "1"},
            entity_registry_enabled_default=False,
        ),
    )
    reg = er.async_get(hass)
    entity_id = reg.async_get_entity_id("sensor", "demo_plat", "u1")
    assert reg.async_get(entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    findings = await manager.async_check()
    assert all(f.get("entity_id") != entity_id for f in findings), findings
    assert not ir.async_get(hass).async_get_issue(
        "stable_ids", f"finding_no_english_name_{entity_id}"
    )


async def test_check_disabled_mismatch_reported(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """Auch deaktiviert soll die ID stimmen: eine Abweichung bleibt ein Befund."""
    dev = device(hass, source_entry, "t1", "Thermostat")
    await manager.async_set_short_name(dev.id, "thermo")
    hass.states.async_set("sensor.thermo_temperature", "1")
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    hass.states.async_remove("sensor.thermo_temperature")
    reg = er.async_get(hass)
    entity_id = reg.async_get_entity_id("sensor", "demo_plat", "u1")
    reg.async_update_entity(entity_id, disabled_by=er.RegistryEntryDisabler.USER)
    assert {
        "kind": "mismatch", "entity_id": entity_id, "expected": "sensor.thermo_temperature"
    } in await manager.async_check()


async def test_check_disabled_umlaut_id_reported(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """Deaktiviert, aber mit deutschem Umlaut-Wort in der ID: der Befund bleibt."""
    dev = device(hass, source_entry, "t1", "Thermostat")
    await manager.async_set_short_name(dev.id, "thermo")
    await add(
        hass,
        source_entry,
        DemoSensor(
            "u1",
            "t1",
            translation_key="socket_power",
            translation_placeholders={"socket_id": "1"},
            entity_registry_enabled_default=False,
        ),
    )
    reg = er.async_get(hass)
    entity_id = reg.async_get_entity_id("sensor", "demo_plat", "u1")
    reg.async_update_entity(entity_id, original_name="Zähler", new_entity_id="sensor.thermo_zahler")
    manager._entry(reg.async_get("sensor.thermo_zahler").id).pop("manual", None)
    assert {"kind": "no_english_name", "entity_id": "sensor.thermo_zahler"} in await manager.async_check()
