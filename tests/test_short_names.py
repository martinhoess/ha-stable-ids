"""device-short-names."""

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.setup import async_setup_component

from custom_components.stable_ids.naming import normalize_short_name

from .conftest import DemoSensor, add, device


def test_short_name_normalised() -> None:
    assert normalize_short_name("Kühlschrank Küche") == "kuehlschrank_kueche"
    assert normalize_short_name("Straße") == "strasse"
    assert normalize_short_name("USW-24-PoE") == "usw_24_poe"


def test_short_name_empty_rejected() -> None:
    assert normalize_short_name("!!! ---") == ""
    assert normalize_short_name("") == ""


async def test_repair_issue_for_new_device(
    hass: HomeAssistant, manager, source_entry
) -> None:
    dev = device(hass, source_entry, "sw", "USW-24-PoE")
    dr.async_get(hass).async_update_device(dev.id, name_by_user="Switch Büro")
    await hass.async_block_till_done()
    issue = ir.async_get(hass).async_get_issue("stable_ids", f"short_name_{dev.id}")
    assert issue is not None and issue.is_fixable
    assert issue.translation_placeholders == {
        "device": "Switch Büro",
        "suggestion": "usw_24_poe",
    }


async def _start_fix(hass, issue_id):  # noqa: ANN001, ANN202
    from homeassistant.components.repairs import DOMAIN as REPAIRS  # noqa: PLC0415

    assert await async_setup_component(hass, REPAIRS, {})
    flow_manager = (
        hass.data["repairs_flow_manager"]
        if "repairs_flow_manager" in hass.data
        else None
    )
    from homeassistant.components.repairs.issue_handler import RepairsFlowManager  # noqa: PLC0415,F401
    from homeassistant.components.repairs import repairs_flow_manager  # noqa: PLC0415

    flow_manager = repairs_flow_manager(hass)
    result = await flow_manager.async_init("stable_ids", data={"issue_id": issue_id})
    return flow_manager, result


async def test_repair_fix_flow_sets_short_name(
    hass: HomeAssistant, manager, source_entry
) -> None:
    dev = device(hass, source_entry, "sw", "Switch Büro")
    await hass.async_block_till_done()
    flows, result = await _start_fix(hass, f"short_name_{dev.id}")
    assert result["type"] is FlowResultType.FORM
    result = await flows.async_configure(result["flow_id"], {"short_name": "!!"})
    assert result["errors"] == {"short_name": "invalid_short_name"}
    result = await flows.async_configure(
        result["flow_id"], {"short_name": "Switch Office"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert manager.data["short_names"][dev.id] == "switch_office"
    assert (
        ir.async_get(hass).async_get_issue("stable_ids", f"short_name_{dev.id}") is None
    )


async def test_repair_removed_with_device(
    hass: HomeAssistant, manager, source_entry
) -> None:
    dev = device(hass, source_entry, "sw", "Switch")
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue("stable_ids", f"short_name_{dev.id}")
    dr.async_get(hass).async_remove_device(dev.id)
    await hass.async_block_till_done()
    assert (
        ir.async_get(hass).async_get_issue("stable_ids", f"short_name_{dev.id}") is None
    )


async def test_short_name_survives_removal(
    hass: HomeAssistant, manager, source_entry
) -> None:
    """HA gibt einem entfernten Gerät, das wiederkommt, dieselbe ID zurück."""
    dev = device(hass, source_entry, "sw", "Switch")
    await manager.async_set_short_name(dev.id, "switch_office")
    dr.async_get(hass).async_remove_device(dev.id)
    await hass.async_block_till_done()
    assert device(hass, source_entry, "sw", "Switch").id == dev.id
    await hass.async_block_till_done()
    assert manager.data["short_names"][dev.id] == "switch_office"
    assert (
        ir.async_get(hass).async_get_issue("stable_ids", f"short_name_{dev.id}") is None
    )


async def test_child_device_auto_short_name(
    hass: HomeAssistant, manager, source_entry
) -> None:
    parent = device(hass, source_entry, "sw", "Switch")
    child = dr.async_get(hass).async_get_or_create_child(
        config_entry_id=source_entry.entry_id,
        identifiers={("demo_plat", "p3")},
        name="Port 3 - RS1221",
        parent_device_id=parent.id,
    )
    await hass.async_block_till_done()
    assert manager.data["short_names"][child.id] == "port_3_rs1221"
    assert (
        ir.async_get(hass).async_get_issue("stable_ids", f"short_name_{child.id}")
        is None
    )


async def test_options_flow_changes_short_name(
    hass: HomeAssistant, manager, source_entry
) -> None:
    dev = device(hass, source_entry, "f1", "Kühlschrank")
    await manager.async_set_short_name(dev.id, "fridge")
    await add(hass, source_entry, DemoSensor("u1", "f1", translation_key="temperature"))
    entry = hass.config_entries.async_entries("stable_ids")[0]
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"device_id": dev.id}
    )
    assert result["step_id"] == "short_name"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"short_name": "kitchen_fridge"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert manager.data["short_names"][dev.id] == "kitchen_fridge"
    assert (
        er.async_get(hass).async_get_entity_id("sensor", "demo_plat", "u1")
        == "sensor.kitchen_fridge_temperature"
    )


async def test_short_names_persist(
    hass: HomeAssistant, manager, source_entry, hass_storage
) -> None:
    dev = device(hass, source_entry, "f1", "Kühlschrank")
    await manager.async_set_short_name(dev.id, "fridge")
    await add(hass, source_entry, DemoSensor("u1", "f1", translation_key="temperature"))
    entry = hass.config_entries.async_entries("stable_ids")[0]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    dr.async_get(hass).async_update_device(dev.id, name_by_user="Eisschrank")
    await hass.async_block_till_done()
    assert entry.runtime_data.data["short_names"][dev.id] == "fridge"
    assert hass_storage["stable_ids"]["data"]["short_names"][dev.id] == "fridge"


async def test_setup_and_unload(hass: HomeAssistant, manager) -> None:
    entry = hass.config_entries.async_entries("stable_ids")[0]
    assert hass.services.has_service("stable_ids", "check")
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not hass.services.has_service("stable_ids", "check")


async def test_config_flow(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        "stable_ids", context={"source": "user"}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
