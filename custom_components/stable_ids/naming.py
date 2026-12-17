"""Ziel-ID berechnen: HAs Regeln, aber mit Bereichs-ID, Kurznamen und englischem Entitätsnamen."""

from __future__ import annotations

import logging
import re

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import DATA_DOMAIN_PLATFORM_ENTITIES
from homeassistant.helpers.registry import NextNamePart
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import slugify

_LOGGER = logging.getLogger(__name__)
_traceback_logged = False  # nach einem HA-Update nicht je Entität und Lauf einen Traceback

GERMAN = {
    "ä": "ae",
    "ö": "oe",
    "ü": "ue",
    "Ä": "Ae",
    "Ö": "Oe",
    "Ü": "Ue",
    "ß": "ss",
    "ẞ": "SS",
}
DEFAULT_PARTS = (
    er.EntityNamePart.AREA,
    er.EntityNamePart.PARENT_DEVICE,
    er.EntityNamePart.DEVICE,
    er.EntityNamePart.ENTITY,
)


def normalize_short_name(text: str) -> str:
    """Kurzname: deutsche Umschrift, dann HAs slugify. Leer heißt ungültig."""
    text = "".join(GERMAN.get(c, c) for c in text or "")
    slug = slugify(text)
    return "" if slug == "unknown" and "unknown" not in text.lower() else slug


def device_name(device: dr.AnyDeviceEntry) -> str:
    return device.name_by_user or device.name or ""


def umlaut_tokens(name: str) -> set[str]:
    """Wörter mit Umlaut, so wie HA sie in eine ID schreibt (Büro -> buro)."""
    out = set()
    for word in re.findall(r"\w+", name or ""):
        if any(c in GERMAN and c not in "ßẞ" for c in word):
            out.add(slugify(word))
    return out


def live_entity(hass: HomeAssistant, entry: er.RegistryEntry) -> Entity | None:
    entities = hass.data.get(DATA_DOMAIN_PLATFORM_ENTITIES, {}).get(
        (entry.domain, entry.platform), {}
    )
    return entities.get(entry.entity_id)


async def async_english_name(
    hass: HomeAssistant, entry: er.RegistryEntry, entity: Entity | None
) -> tuple[bool, str | None]:
    """Englischer Entitätsname. (True, None) heißt: Entität hat keinen eigenen Namen (Hauptentität).

    (False, None): nicht berechenbar.
    """
    domain = entry.domain
    platform_tr = await async_get_translations(hass, "en", "entity", {entry.platform})
    component_tr = await async_get_translations(
        hass, "en", "entity_component", {domain}
    )
    if entity is not None and entity.platform_data is not None:
        # shortcut: private Entity-Methoden (HA 2026.12), die HA selbst für die Objekt-ID nutzt;
        # bei HA-Updates prüfen (Tests pinnen die Version). Bricht eine, gilt: nicht berechenbar.
        try:
            return _live_name(entity, component_tr, platform_tr)
        except Exception:  # noqa: BLE001
            global _traceback_logged  # noqa: PLW0603
            _LOGGER.debug("Englischer Name für %s nicht berechenbar", entry.entity_id)
            if not _traceback_logged:
                _traceback_logged = True
                _LOGGER.exception("Englischer Name nicht berechenbar (%s)", entry.entity_id)
            return False, None
    # Ohne lebendes Objekt (deaktiviert, nach Neustart): nur aus der Registry, ohne Platzhalter.
    if entry.translation_key:
        tpl = platform_tr.get(
            f"component.{entry.platform}.entity.{domain}.{entry.translation_key}.name"
        )
        if tpl and "{" not in tpl:
            return True, tpl
        return False, None
    if entry.has_entity_name and entry.original_device_class:
        # original_name steht in der Server-Sprache; ist es der Gerätklassen-Name, englisch nehmen.
        key = f"component.{domain}.entity_component.{entry.original_device_class}.name"
        local = await async_get_translations(
            hass, hass.config.language, "entity_component", {domain}
        )
        if entry.original_name in (None, local.get(key)):
            return True, component_tr.get(key)
    return True, entry.original_name


def _library_name(entity: Entity, name: str) -> str | None:
    """Homematic(IP) Local: aiohomematic übersetzt selbst und führt den englischen Namen daneben."""
    point = getattr(entity, "_data_point", None)
    english = getattr(point, "name", None)
    if not isinstance(english, str) or not english or english == name:
        return None
    if getattr(point, "translated_name", None) != name:
        return None  # die Integration baut den Namen anders (Zeitplan-Schalter)
    if english.startswith(f"{name} ") or english.endswith(f" {name}"):
        return name  # Parameter mit leerer Übersetzung („State ch2“ heißt überall „ch2“)
    return english


def _live_name(
    entity: Entity, component_tr: dict[str, str], platform_tr: dict[str, str]
) -> tuple[bool, str | None]:
    if type.__getattribute__(type(entity), "name") is not type.__getattribute__(
        Entity, "name"
    ) and entity.name != entity._name_internal(  # noqa: SLF001
        entity._device_class_name,  # noqa: SLF001
        entity.platform_data.platform_translations,
    ):
        # Eigene name-Property, die den Namen wirklich ändert (reicht sie nur weiter wie
        # bei ZHA, gilt der englische Weg unten).
        name = entity.name
        if not isinstance(name, str):  # Hauptentität, in jeder Sprache ohne Namen
            return True, None
        if name == entity._device_class_name:  # noqa: SLF001
            return True, entity._device_class_name_helper(component_tr)  # noqa: SLF001
        if (english := _library_name(entity, name)) is not None:
            return True, english
        # Übersetzter Name mit Zusatz („Helligkeit ch1“, Matter „Temperatur (2)“): den übersetzten
        # Teil tauschen.
        local = entity._name_internal(  # noqa: SLF001
            entity._device_class_name,  # noqa: SLF001
            entity.platform_data.platform_translations,
        )
        english = entity._name_internal(  # noqa: SLF001
            entity._device_class_name_helper(component_tr),  # noqa: SLF001
            platform_tr,
        )
        if isinstance(local, str) and local and isinstance(english, str):
            swapped, hits = re.subn(rf"(?<!\w){re.escape(local)}(?!\w)", lambda _: english, name)
            if hits:
                return True, swapped
        if entity.translation_key is None:  # Text der Integration
            return True, name
        return False, None  # Sprache unklar
    name = entity._name_internal(  # noqa: SLF001
        entity._device_class_name_helper(component_tr),  # noqa: SLF001
        platform_tr,
    )
    return True, name if isinstance(name, str) else None  # UNDEFINED: kein Name


def target_entity_id(
    hass: HomeAssistant,
    entry: er.RegistryEntry,
    english_name: str | None,
    short_names: dict[str, str],
) -> str | None:
    """Englische Ziel-ID nach HAs _async_get_full_entity_name. None: nicht berechenbar."""
    if entry.device_id is None or (
        entry.name is None and entry.suggested_object_id is not None
    ):
        return None  # ohne Gerät, oder die Integration gibt die ID selbst vor
    devices = dr.async_get(hass)
    device = devices.async_get(entry.device_id)
    if device is None:
        return None
    parts = er.async_get(hass).settings.entity_id_parts or DEFAULT_PARTS

    device_part = parent_part = None
    if entry.area_id is None:  # next_name_part DEVICE
        device_part = short_names.get(device.id)
        if device_part is None:
            return None
        if (
            er.EntityNamePart.PARENT_DEVICE in parts
            and isinstance(device, dr.ChildDeviceEntry)
            and device.next_name_part is NextNamePart.PARENT_DEVICE
            and (
                parent := devices.async_get(
                    device.parent_device_id, include_child_devices=False
                )
            )
        ):
            parent_part = short_names.get(parent.id)
            if parent_part is None:
                return None
    area_id = entry.area_id or dr.async_get_effective_area_id(hass, device)

    area_part = floor_part = None
    if area_id is not None and (
        er.EntityNamePart.AREA in parts or er.EntityNamePart.FLOOR in parts
    ):
        from homeassistant.helpers import area_registry as ar  # noqa: PLC0415

        if (area := ar.async_get(hass).async_get_area(area_id)) is not None:
            area_part = area.id if er.EntityNamePart.AREA in parts else None
            floor_part = area.floor_id if er.EntityNamePart.FLOOR in parts else None

    entity_part = english_name if er.EntityNamePart.ENTITY in parts else None
    if english_name and not entry.has_entity_name and device_part:
        # Altes Namensschema: Gerätename steckt im Namen, HA streicht ihn vorn weg.
        entity_part = (
            re.sub(rf"^{re.escape(device_name(device))}\s*", "", english_name) or None
        )

    values = {
        er.EntityNamePart.AREA: area_part,
        er.EntityNamePart.DEVICE: device_part,
        er.EntityNamePart.ENTITY: entity_part,
        er.EntityNamePart.FLOOR: floor_part,
        er.EntityNamePart.PARENT_DEVICE: parent_part,
    }
    object_id = slugify(" ".join(v for p in parts if (v := values[p])))
    if not object_id or object_id == "unknown":
        return None
    return f"{entry.domain}.{object_id}"
