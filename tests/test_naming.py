"""entity-id-naming: Ziel-ID und Umbenennen."""

from types import SimpleNamespace

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .conftest import DemoSensor, SensorDeviceClass, add, area, device


async def test_new_entity_renamed(hass: HomeAssistant, manager, source_entry) -> None:
    office = area(hass, "Office", "Büro")
    dev = device(hass, source_entry, "t1", "Thermostat Schreibtisch", office)
    await manager.async_set_short_name(dev.id, "desk_thermostat")
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    entry = er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
    assert entry == "sensor.office_desk_thermostat_temperature"
    assert hass.states.get(entry).name.startswith("Thermostat Schreibtisch")


async def test_no_short_name_no_rename(
    hass: HomeAssistant, manager, source_entry
) -> None:
    device(hass, source_entry, "t1", "Thermostat")
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    entity_id = er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
    assert not manager.data["log"]
    assert entity_id.startswith("sensor.thermostat")


async def test_device_without_area(hass: HomeAssistant, manager, source_entry) -> None:
    dev = device(hass, source_entry, "t1", "Kühlschrank")
    await manager.async_set_short_name(dev.id, "fridge")
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    assert (
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.fridge_temperature"
    )


async def test_format_parts_respected(
    hass: HomeAssistant, manager, source_entry
) -> None:
    reg = er.async_get(hass)
    reg.async_update_settings(
        entity_id_parts=(er.EntityNamePart.DEVICE, er.EntityNamePart.ENTITY)
    )
    office = area(hass, "Office", "Büro")
    dev = device(hass, source_entry, "t1", "Thermostat", office)
    await manager.async_set_short_name(dev.id, "thermo")
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    assert (
        reg.async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.thermo_temperature"
    )


async def test_translation_placeholders(
    hass: HomeAssistant, manager, source_entry
) -> None:
    dev = device(hass, source_entry, "s1", "Steckdosenleiste")
    await manager.async_set_short_name(dev.id, "strip")
    await add(
        hass,
        source_entry,
        DemoSensor(
            "u1",
            "s1",
            translation_key="socket_power",
            translation_placeholders={"socket_id": "2"},
        ),
    )
    assert (
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.strip_socket_2_power"
    )


async def test_device_class_name(hass: HomeAssistant, manager, source_entry) -> None:
    dev = device(hass, source_entry, "h1", "Bad Sensor")
    await manager.async_set_short_name(dev.id, "bath_sensor")
    await add(
        hass,
        source_entry,
        DemoSensor("u1", "h1", device_class=SensorDeviceClass.HUMIDITY),
    )
    assert (
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.bath_sensor_humidity"
    )


async def test_main_entity_without_name(
    hass: HomeAssistant, manager, source_entry
) -> None:
    dev = device(hass, source_entry, "l1", "Stehlampe")
    await manager.async_set_short_name(dev.id, "floor_lamp")
    await add(hass, source_entry, DemoSensor("u1", "l1", name=None))
    assert (
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.floor_lamp"
    )


async def test_entity_without_device_untouched(hass: HomeAssistant, manager) -> None:
    reg = er.async_get(hass)
    entry = reg.async_get_or_create(
        "input_boolean", "input_boolean", "kuche", suggested_object_id="kuche_licht_aus"
    )
    hass.states.async_set(entry.entity_id, "off")
    await hass.async_block_till_done()
    assert reg.async_get(entry.id).entity_id == "input_boolean.kuche_licht_aus"
    assert not manager.data["log"]


async def test_manual_id_kept(hass: HomeAssistant, manager, source_entry) -> None:
    dev = device(hass, source_entry, "t1", "Thermostat")
    await manager.async_set_short_name(dev.id, "thermo")
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    reg = er.async_get(hass)
    reg.async_update_entity(
        "sensor.thermo_temperature", new_entity_id="sensor.mein_thermometer"
    )
    await hass.async_block_till_done()
    await manager.async_set_short_name(dev.id, "thermostat")
    await hass.async_block_till_done()
    assert (
        reg.async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.mein_thermometer"
    )


async def test_collision_reported(hass: HomeAssistant, manager, source_entry) -> None:
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    dev = device(hass, source_entry, "t1", "Thermostat")
    await manager.async_set_short_name(dev.id, "thermo")
    hass.states.async_set("sensor.thermo_temperature", "1")  # vergeben ohne Registry
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    entity_id = er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
    assert entity_id != "sensor.thermo_temperature"
    issue = ir.async_get(hass).async_get_issue(
        "stable_ids", f"finding_collision_{entity_id}"
    )
    assert issue is not None
    assert issue.translation_placeholders["expected"] == "sensor.thermo_temperature"


async def test_confirm_renames_device_entities(
    hass: HomeAssistant, manager, source_entry
) -> None:
    dev = device(hass, source_entry, "t1", "Thermostat")
    await add(
        hass,
        source_entry,
        DemoSensor("u1", "t1", translation_key="temperature"),
        DemoSensor("u2", "t1", device_class=SensorDeviceClass.HUMIDITY),
        DemoSensor("u3", "t1", translation_key="poe_power"),
    )
    await manager.async_set_short_name(dev.id, "thermo")
    reg = er.async_get(hass)
    assert [
        reg.async_get_entity_id("sensor", "demo_plat", u) for u in ("u1", "u2", "u3")
    ] == [
        "sensor.thermo_temperature",
        "sensor.thermo_humidity",
        "sensor.thermo_poe_power",
    ]


async def test_area_change_renames(hass: HomeAssistant, manager, source_entry) -> None:
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415

    kitchen = area(hass, "Kitchen", "Küche")
    hall = area(hass, "Hall", "Flur")
    dev = device(hass, source_entry, "f1", "Kühlschrank", kitchen)
    await manager.async_set_short_name(dev.id, "fridge")
    await add(hass, source_entry, DemoSensor("u1", "f1", translation_key="temperature"))
    reg = er.async_get(hass)
    assert (
        reg.async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.kitchen_fridge_temperature"
    )
    dr.async_get(hass).async_update_device(dev.id, area_id=hall)
    await hass.async_block_till_done()
    assert (
        reg.async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.hall_fridge_temperature"
    )


async def test_used_in_automation_kept(
    hass: HomeAssistant, manager, source_entry
) -> None:
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415
    from homeassistant.setup import async_setup_component  # noqa: PLC0415

    kitchen = area(hass, "Kitchen", "Küche")
    hall = area(hass, "Hall", "Flur")
    dev = device(hass, source_entry, "f1", "Kühlschrank", kitchen)
    await manager.async_set_short_name(dev.id, "fridge")
    await add(hass, source_entry, DemoSensor("u1", "f1", translation_key="temperature"))
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "id": "a1",
                "triggers": {
                    "trigger": "state",
                    "entity_id": "sensor.kitchen_fridge_temperature",
                },
                "actions": [],
            }
        },
    )
    await hass.async_block_till_done()
    dr.async_get(hass).async_update_device(dev.id, area_id=hall)
    await hass.async_block_till_done()
    assert (
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.kitchen_fridge_temperature"
    )
    findings = await manager.async_check()
    assert {
        "kind": "used",
        "entity_id": "sensor.kitchen_fridge_temperature",
        "expected": "sensor.hall_fridge_temperature",
    } in findings


async def test_used_in_dashboard_kept(
    hass: HomeAssistant, manager, source_entry
) -> None:
    from homeassistant.components.lovelace.const import LOVELACE_DATA  # noqa: PLC0415
    from homeassistant.setup import async_setup_component  # noqa: PLC0415

    assert await async_setup_component(hass, "lovelace", {})
    dev = device(hass, source_entry, "f1", "Kühlschrank")
    await manager.async_set_short_name(dev.id, "fridge")
    await add(hass, source_entry, DemoSensor("u1", "f1", translation_key="temperature"))
    await (
        hass.data[LOVELACE_DATA]
        .dashboards[None]
        .async_save(
            {
                "views": [
                    {
                        "cards": [
                            {
                                "type": "markdown",
                                "content": "{{ states.sensor.fridge_temperature.state }}",
                            }
                        ]
                    }
                ]
            }
        )
    )
    await manager.async_set_short_name(dev.id, "kitchen_fridge")
    assert (
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.fridge_temperature"
    )


async def _child_entity(hass, source_entry, parent, uid: str):  # noqa: ANN001, ANN202
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415

    child = dr.async_get(hass).async_get_or_create_child(
        config_entry_id=source_entry.entry_id,
        identifiers={("demo_plat", f"port_{uid}")},
        name="Port 3 - RS1221",
        parent_device_id=parent.id,
    )
    await hass.async_block_till_done()
    entry = er.async_get(hass).async_get_or_create(
        "sensor",
        "demo_plat",
        uid,
        device_id=child.id,
        translation_key="poe_power",
        has_entity_name=True,
        config_entry=source_entry,
    )
    hass.states.async_set(entry.entity_id, "3")
    await hass.async_block_till_done()
    return child, er.async_get(hass).async_get(entry.id)


async def test_child_device_parts(hass: HomeAssistant, manager, source_entry) -> None:
    office = area(hass, "Office", "Büro")
    dev = device(hass, source_entry, "sw", "Switch Büro", office)
    await manager.async_set_short_name(dev.id, "switch_office")
    child, entry = await _child_entity(hass, source_entry, dev, "p3")
    assert manager.data["short_names"][child.id] == "port_3_rs1221"
    assert entry.entity_id == "sensor.office_switch_office_port_3_rs1221_poe_power"
    # Undo für den Switch nimmt die Port-Kindgeräte mit, wie das Nachziehen
    (item,) = [i for i in manager.data["log"] if i["entry"] == entry.id]
    hass.states.async_remove(item["old"])  # Zustand vom Helfer, ohne Plattform bleibt er hängen
    await manager.async_undo(dev.id)
    assert er.async_get(hass).async_get(entry.id).entity_id == item["old"]


async def test_structure_matches_ha(hass: HomeAssistant, manager, source_entry) -> None:
    """Sind Kurznamen und Bereichs-ID gleich den Namen, liefert HA dieselben Teile in derselben Reihenfolge.

    Die Test-Plattform hat keine echten Übersetzungen, HA lässt den Entitätsteil deshalb weg.
    """
    office = area(hass, "Office", "Office")
    dev = device(hass, source_entry, "sw", "Switch", office)
    await manager.async_set_short_name(dev.id, "switch")
    _child, entry = await _child_entity(hass, source_entry, dev, "p3")
    hass.states.async_remove(
        "sensor.office_switch_port_3_rs1221"
    )  # Zustand von Hand gesetzt, nicht mitgewandert
    ha_id = er.async_get(hass).async_regenerate_entity_id(entry)
    assert ha_id == "sensor.office_switch_port_3_rs1221"
    assert entry.entity_id == f"{ha_id}_poe_power"


async def test_disabled_device_class_english(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """Deaktiviert angelegt: original_name ist deutsch, die ID trotzdem englisch."""
    dev = device(hass, source_entry, "h1", "Bad Sensor")
    await manager.async_set_short_name(dev.id, "bath_sensor")
    await add(
        hass,
        source_entry,
        DemoSensor(
            "u1",
            "h1",
            device_class=SensorDeviceClass.HUMIDITY,
            entity_registry_enabled_default=False,
        ),
    )
    reg = er.async_get(hass)
    entry = reg.async_get(reg.async_get_entity_id("sensor", "demo_plat", "u1"))
    assert entry.disabled_by is not None
    assert entry.original_name == "Luftfeuchtigkeit"
    assert entry.entity_id == "sensor.bath_sensor_humidity"


class NamedByProperty(DemoSensor):
    @property
    def name(self) -> str:
        return f"Power {self.unique_id[-1]}"


async def test_name_property_used(hass: HomeAssistant, manager, source_entry) -> None:
    """Überschriebene name-Property (Tasmota, Matter …) gilt wie bei HA selbst."""
    dev = device(hass, source_entry, "s1", "Leiste")
    await manager.async_set_short_name(dev.id, "strip")
    await add(hass, source_entry, NamedByProperty("u1", "s1"), NamedByProperty("u2", "s1"))
    reg = er.async_get(hass)
    assert reg.async_get_entity_id("sensor", "demo_plat", "u1") == "sensor.strip_power_1"
    assert reg.async_get_entity_id("sensor", "demo_plat", "u2") == "sensor.strip_power_2"


async def test_name_property_with_translation_key_not_guessed(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """Property plus Übersetzung: Sprache unklar, also keine Umbenennung, sondern Befund."""
    dev = device(hass, source_entry, "s1", "Leiste")
    await manager.async_set_short_name(dev.id, "strip")
    await add(hass, source_entry, NamedByProperty("u1", "s1", translation_key="temperature"))
    entity_id = er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
    assert not manager.data["log"]
    assert {"kind": "no_english_name", "entity_id": entity_id} in await manager.async_check()


class PassThroughName(DemoSensor):
    """Wie ZHA/Matter: Property reicht nur an HA weiter."""

    @property
    def name(self):  # noqa: ANN201
        return super().name


class LibraryNamed(DemoSensor):
    """Wie Homematic(IP) Local: Die Bibliothek übersetzt, der englische Name liegt am Datenpunkt."""

    def __init__(self, uid: str, device: str, english: str, local: str | None, **attrs) -> None:
        super().__init__(uid, device, **attrs)
        self._data_point = SimpleNamespace(name=english, translated_name=local or "")
        self._local = local

    @property
    def name(self) -> str | None:
        return self._local


async def test_name_from_library(hass: HomeAssistant, manager, source_entry) -> None:
    dev = device(hass, source_entry, "h1", "Steckdose Trockner")
    await manager.async_set_short_name(dev.id, "dryer")
    await add(
        hass,
        source_entry,
        LibraryNamed("main", "h1", "State", None, translation_key="state"),
        LibraryNamed("cls", "h1", "Low Bat", "Luftfeuchtigkeit", device_class=SensorDeviceClass.HUMIDITY),
        LibraryNamed("cnt", "h1", "Energy Counter", "Energiezähler"),
        LibraryNamed("key", "h1", "Brightness", "Helligkeit", translation_key="brightness"),
        LibraryNamed("ch", "h1", "State ch2", "ch2", translation_key="state"),
        LibraryNamed("suffix", "h1", "Level ch1", "Temperatur ch1", translation_key="temperature"),
    )
    reg = er.async_get(hass)
    ids = {
        u: reg.async_get_entity_id("sensor", "demo_plat", u)
        for u in ("main", "cls", "cnt", "key", "ch", "suffix")
    }
    assert ids == {
        "main": "sensor.dryer",
        "cls": "sensor.dryer_humidity",
        "cnt": "sensor.dryer_energy_counter",
        "key": "sensor.dryer_brightness",
        "ch": "sensor.dryer_ch2",
        "suffix": "sensor.dryer_level_ch1",
    }
    assert await manager.async_check() == []


async def test_translated_name_with_suffix(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """Datenpunkt ohne eigene Übersetzung, Property hängt einen Kanal an HAs Namen."""
    dev = device(hass, source_entry, "h1", "Dimmer")
    await manager.async_set_short_name(dev.id, "dimmer")
    entity = LibraryNamed("u1", "h1", "Level ch1", "Temperatur ch1", translation_key="temperature")
    entity._data_point.translated_name = "Level ch1"
    own = LibraryNamed("u2", "h1", "channel_4_schedule_lock", "Zeitplan 4")
    own._data_point.translated_name = "channel_4_schedule_lock"
    await add(hass, source_entry, entity, own)
    reg = er.async_get(hass)
    assert reg.async_get_entity_id("sensor", "demo_plat", "u1") == "sensor.dimmer_temperature_ch1"
    assert reg.async_get_entity_id("sensor", "demo_plat", "u2") == "sensor.dimmer_zeitplan_4"


class PostfixedName(DemoSensor):
    """Wie Matter: HAs Name plus Postfix."""

    @property
    def name(self) -> str | None:
        return f"{super().name} (2)"


async def test_name_with_postfix(hass: HomeAssistant, manager, source_entry) -> None:
    """Auch ohne Übersetzungsschlüssel (Gerätklasse) und bei gleichem Wort in beiden Sprachen."""
    dev = device(hass, source_entry, "m1", "Matter-Gerät")
    await manager.async_set_short_name(dev.id, "matter")
    await add(
        hass,
        source_entry,
        PostfixedName("cls", "m1", device_class=SensorDeviceClass.HUMIDITY),
        PostfixedName("same", "m1", translation_key="thermostat"),
    )
    reg = er.async_get(hass)
    assert reg.async_get_entity_id("sensor", "demo_plat", "cls") == "sensor.matter_humidity_2"
    assert reg.async_get_entity_id("sensor", "demo_plat", "same") == "sensor.matter_thermostat_2"


async def test_short_name_changed_before_enabled_entity_reports(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """HA lädt erst 30 s nach dem Aktivieren neu; benennen wir dazwischen um, gilt die Vormerkung weiter."""
    dev = device(hass, source_entry, "h1", "Steckdose")
    await manager.async_set_short_name(dev.id, "plug")
    sensor = {"english": "Operating Voltage", "local": "Betriebsspannung"}
    await add(
        hass,
        source_entry,
        LibraryNamed("u1", "h1", **sensor, entity_registry_enabled_default=False),
    )
    reg = er.async_get(hass)
    reg.async_update_entity("sensor.plug_betriebsspannung", disabled_by=None)
    await hass.async_block_till_done()
    await manager.async_set_short_name(dev.id, "socket")
    await hass.async_block_till_done()
    await add(hass, source_entry, LibraryNamed("u1", "h1", **sensor))
    assert (
        reg.async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.socket_operating_voltage"
    )


async def test_enabled_later_gets_english_name(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """Deaktiviert angelegt gilt nur der Name aus der Registry, nach dem Aktivieren der englische."""
    dev = device(hass, source_entry, "h1", "Steckdose")
    await manager.async_set_short_name(dev.id, "plug")
    sensor = {"english": "Operating Voltage", "local": "Betriebsspannung"}
    await add(
        hass,
        source_entry,
        LibraryNamed("u1", "h1", **sensor, entity_registry_enabled_default=False),
    )
    reg = er.async_get(hass)
    old = reg.async_get_entity_id("sensor", "demo_plat", "u1")
    assert old == "sensor.plug_betriebsspannung"
    reg.async_update_entity(old, disabled_by=None)
    await hass.async_block_till_done()
    await add(hass, source_entry, LibraryNamed("u1", "h1", **sensor))
    assert (
        reg.async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.plug_operating_voltage"
    )


async def test_manual_id_matching_schema_follows(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """Von Hand auf genau die Ziel-ID gesetzt: nach der nächsten Prüfung zieht sie wieder mit."""
    dev = device(hass, source_entry, "t1", "Thermostat")
    await manager.async_set_short_name(dev.id, "thermo")
    await add(hass, source_entry, DemoSensor("u1", "t1", translation_key="temperature"))
    reg = er.async_get(hass)
    for new in ("sensor.mein_thermometer", "sensor.thermo_temperature"):
        reg.async_update_entity(
            reg.async_get_entity_id("sensor", "demo_plat", "u1"), new_entity_id=new
        )
        await hass.async_block_till_done()
    await manager.async_check()
    await manager.async_set_short_name(dev.id, "thermostat")
    assert (
        reg.async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.thermostat_temperature"
    )


async def test_name_property_pass_through(
    hass: HomeAssistant, manager, source_entry
) -> None:
    dev = device(hass, source_entry, "z1", "Zigbee Sensor")
    await manager.async_set_short_name(dev.id, "zig")
    await add(
        hass,
        source_entry,
        PassThroughName("u1", "z1", device_class=SensorDeviceClass.HUMIDITY),
        PassThroughName("u2", "z1", translation_key="temperature"),
    )
    reg = er.async_get(hass)
    assert reg.async_get_entity_id("sensor", "demo_plat", "u1") == "sensor.zig_humidity"
    assert reg.async_get_entity_id("sensor", "demo_plat", "u2") == "sensor.zig_temperature"


async def test_dashboard_unreadable_counts_as_used(
    hass: HomeAssistant, manager, source_entry
) -> None:
    from unittest.mock import patch  # noqa: PLC0415

    from homeassistant.components.lovelace.const import LOVELACE_DATA  # noqa: PLC0415
    from homeassistant.setup import async_setup_component  # noqa: PLC0415

    assert await async_setup_component(hass, "lovelace", {})
    dev = device(hass, source_entry, "f1", "Kühlschrank")
    await manager.async_set_short_name(dev.id, "fridge")
    await add(hass, source_entry, DemoSensor("u1", "f1", translation_key="temperature"))
    dashboard = hass.data[LOVELACE_DATA].dashboards[None]
    with patch.object(dashboard, "async_load", side_effect=ValueError("kaputt")):
        await manager.async_set_short_name(dev.id, "kitchen_fridge")
    assert (
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.fridge_temperature"
    )


async def test_broken_private_api_reported(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """Bricht HAs private Namens-API nach einem Update, meldet check das, statt den alten Namen zu nehmen."""
    from unittest.mock import patch  # noqa: PLC0415

    from homeassistant.helpers.entity import Entity  # noqa: PLC0415

    dev = device(hass, source_entry, "t1", "Thermostat")
    await manager.async_set_short_name(dev.id, "thermo")
    await add(
        hass,
        source_entry,
        DemoSensor("u1", "t1", translation_key="temperature"),
        NamedByProperty("u2", "t1"),
    )
    reg = er.async_get(hass)
    ids = [reg.async_get_entity_id("sensor", "demo_plat", u) for u in ("u1", "u2")]
    with patch.object(Entity, "_name_internal", side_effect=AttributeError("weg")):
        findings = await manager.async_check()
    for entity_id in ids:
        assert {"kind": "no_english_name", "entity_id": entity_id} in findings
