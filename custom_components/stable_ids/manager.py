"""Kern: Kurznamen, Umbenennen, Protokoll, Prüfen."""

from __future__ import annotations

from datetime import datetime
import json
import logging
import re
from typing import Any

from homeassistant.components.search import ItemType, Searcher
from homeassistant.const import ATTR_RESTORED, EVENT_STATE_CHANGED
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity import entity_sources as get_entity_sources
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CHECK_INTERVAL,
    DOMAIN,
    ISSUE_SHORT_NAME,
    ISSUE_WATCH,
    REASON_AREA,
    REASON_NEW,
    REASON_SHORT_NAME,
    REASON_UNDO,
    STORAGE_KEY,
    STORAGE_VERSION,
    WATCH_INTERVAL,
    WATCH_LINK,
    WATCH_URL,
)
from .naming import (
    async_english_name,
    device_name,
    live_entity,
    normalize_short_name,
    target_entity_id,
    umlaut_tokens,
)

_LOGGER = logging.getLogger(__name__)
USED_BY = ("automation", "script", "scene", "group", "person")


class StableIds:
    """Alles, was die Integration tut, an einer Stelle."""

    def __init__(self, hass: HomeAssistant, version: str, entry_id: str) -> None:
        self.hass = hass
        self.version = version
        self.entry_id = entry_id  # Meldungen hängen am Eintrag: HA räumt sie mit ihm ab
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        # short_names: device_id -> Kurzname; entries: Registry-ID -> {manual, hold, en}
        self.data: dict[str, Any] = {
            "short_names": {},
            "entries": {},
            "log": [],
            "watch": {},
        }
        self._pending: dict[
            str, bool
        ] = {}  # entity_id -> Verwendung prüfen, warten auf ersten Zustand
        self._own: set[tuple[str, str]] = set()  # eigene Umbenennungen (alt, neu)
        self._unsub: list[CALLBACK_TYPE] = []
        self._finding_issues: set[str] = set()

    # --- Lebenszyklus -----------------------------------------------------

    async def async_start(self) -> None:
        if stored := await self._store.async_load():
            self.data.update(stored)
        bus = self.hass.bus
        self._unsub += [
            bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_entity_registry
            ),
            bus.async_listen(
                dr.EVENT_DEVICE_REGISTRY_UPDATED, self._on_device_registry
            ),
            bus.async_listen(
                EVENT_STATE_CHANGED, self._on_state_changed, self._state_filter
            ),
            async_track_time_interval(self.hass, self._interval_check, CHECK_INTERVAL),
            async_track_time_interval(self.hass, self._interval_watch, WATCH_INTERVAL),
        ]
        self._finding_issues = {
            issue_id
            for (domain, issue_id) in ir.async_get(self.hass).issues
            if domain == DOMAIN and issue_id.startswith("finding_")
        }
        # Erst nach dem Start prüfen: vorher kennt die Suche nicht alle Automationen und Skripte.
        self._unsub.append(async_at_started(self.hass, self._started))
        last = self.data["watch"].get("checked", 0)
        if dt_util.utcnow().timestamp() - last > WATCH_INTERVAL.total_seconds():
            self.hass.async_create_background_task(
                self.async_watch(), f"{DOMAIN}_watch"
            )

    async def async_stop(self) -> None:
        for unsub in self._unsub:
            unsub()
        self._unsub.clear()
        await self._store.async_save(self.data)

    def _save(self) -> None:
        self._store.async_delay_save(lambda: self.data, 1)

    async def _started(self, _hass: HomeAssistant) -> None:
        await self.async_check()

    async def _interval_check(self, _now: datetime) -> None:
        await self.async_check()

    async def _interval_watch(self, _now: datetime) -> None:
        await self.async_watch()

    # --- Ereignisse -------------------------------------------------------

    @callback
    def _state_filter(self, event_data: dict[str, Any]) -> bool:
        return (
            event_data["entity_id"] in self._pending
            and event_data.get("new_state") is not None
        )

    @callback
    def _on_state_changed(self, event: Event) -> None:
        entity_id = event.data["entity_id"]
        if event.data["new_state"].attributes.get(ATTR_RESTORED):
            return  # Platzhalter von HA, die Entität selbst fehlt noch
        check_used = self._pending.pop(entity_id)
        self.hass.async_create_task(
            self._async_rename_entity(entity_id, REASON_NEW, check_used=check_used)
        )

    @callback
    def _on_entity_registry(self, event: Event) -> None:
        data = event.data
        if data["action"] == "create":
            entry = er.async_get(self.hass).async_get(data["entity_id"])
            if entry is None or entry.device_id is None:
                return
            if entry.disabled_by is not None:  # bekommt keinen Zustand
                self.hass.async_create_task(
                    self._async_rename_entity(
                        entry.entity_id, REASON_NEW, check_used=False
                    )
                )
            else:
                self._pending[entry.entity_id] = False
        elif data["action"] == "remove":
            self._pending.pop(data["entity_id"], None)
        elif data["action"] == "update" and "old_entity_id" in data:
            old, new = data["old_entity_id"], data["entity_id"]
            if old in self._pending:
                self._pending[new] = self._pending.pop(old)
            if (old, new) in self._own:
                self._own.discard((old, new))
                return
            entry = er.async_get(self.hass).async_get(new)
            if entry is not None and entry.device_id is not None:
                self._entry(entry.id)["manual"] = True
                self._save()
        elif data["action"] == "update" and "disabled_by" in data["changes"]:
            # Deaktiviert angelegt kannte sie nur den Namen aus der Registry, jetzt neu berechnen.
            entry = er.async_get(self.hass).async_get(data["entity_id"])
            if entry is not None and entry.device_id and entry.disabled_by is None:
                self._pending[entry.entity_id] = True

    @callback
    def _on_device_registry(self, event: Event) -> None:
        data = event.data
        device_id = data["device_id"]
        if data["action"] == "remove":
            # Der Kurzname bleibt: Kommt das Gerät wieder, gibt HA ihm dieselbe ID.
            # shortcut: Namen endgültig entfernter Geräte bleiben für immer liegen, das sind ein paar Bytes je Gerät und stört niemanden
            ir.async_delete_issue(self.hass, DOMAIN, f"{ISSUE_SHORT_NAME}_{device_id}")
            return
        device = dr.async_get(self.hass).async_get(device_id)
        if device is None:
            return
        if data["action"] == "create":
            self._ensure_short_name_or_issue(device)
        elif data["action"] == "update":
            changes = data.get("changes", {})
            if "area_id" in changes:
                self.hass.async_create_task(
                    self.async_resync_devices([device_id], REASON_AREA)
                )
            elif "name_by_user" in changes or "name" in changes:
                self._ensure_short_name_or_issue(
                    device
                )  # Vorschlag in der Meldung aktuell halten

    # --- Kurznamen --------------------------------------------------------

    def suggestion(self, device: dr.AnyDeviceEntry) -> str:
        return normalize_short_name(device.name or device_name(device)) or "device"

    @callback
    def _ensure_short_name_or_issue(self, device: dr.AnyDeviceEntry) -> None:
        if device.id in self.data["short_names"]:
            ir.async_delete_issue(self.hass, DOMAIN, f"{ISSUE_SHORT_NAME}_{device.id}")
            return
        if isinstance(device, dr.ChildDeviceEntry):
            if short := normalize_short_name(device_name(device)):
                self.data["short_names"][device.id] = short
                self._save()
            return
        if device.disabled_by is not None:
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"{ISSUE_SHORT_NAME}_{device.id}",
            config_entry_id=self.entry_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_SHORT_NAME,
            translation_placeholders={
                "device": device_name(device),
                "suggestion": self.suggestion(device),
            },
            data={"device_id": device.id},
        )

    async def async_set_short_name(self, device_id: str, short_name: str) -> None:
        self.data["short_names"][device_id] = short_name
        self._save()
        ir.async_delete_issue(self.hass, DOMAIN, f"{ISSUE_SHORT_NAME}_{device_id}")
        await self.async_resync_devices([device_id], REASON_SHORT_NAME)

    # --- Umbenennen -------------------------------------------------------

    def _entry(self, registry_id: str) -> dict[str, Any]:
        return self.data["entries"].setdefault(registry_id, {})

    async def _async_target(self, entry: er.RegistryEntry) -> tuple[str | None, bool]:
        """Ziel-ID und ob der englische Name berechenbar war."""
        stored = self._entry(entry.id)
        entity = live_entity(self.hass, entry)
        ok, name = await async_english_name(self.hass, entry, entity)
        if entity is not None:
            if ok:
                stored["en"] = name
        elif "en" in stored:  # ohne lebendes Objekt gilt der zuletzt berechnete Name
            ok, name = True, stored["en"]
        if not ok:
            return None, False
        return target_entity_id(self.hass, entry, name, self.data["short_names"]), True

    def _taken(self, entity_id: str, own: str) -> bool:
        return entity_id != own and (
            er.async_get(self.hass).async_is_registered(entity_id)
            or self.hass.states.get(entity_id) is not None
        )

    async def async_is_used(self, entity_id: str) -> bool:
        searcher = Searcher(
            self.hass, get_entity_sources(self.hass), include_disabled_entities=True
        )
        found = searcher.async_search(ItemType.ENTITY, entity_id)
        if any(found.get(kind) for kind in USED_BY):
            return True
        return await self._async_in_dashboard(entity_id)

    async def _async_in_dashboard(self, entity_id: str) -> bool:
        from homeassistant.components.lovelace.const import (  # noqa: PLC0415
            LOVELACE_DATA,
            ConfigNotFound,
        )

        if (lovelace := self.hass.data.get(LOVELACE_DATA)) is None:
            return False
        pattern = re.compile(rf"(?<!\w){re.escape(entity_id)}(?!\w)")
        for config in list(lovelace.dashboards.values()):
            try:
                dump = json.dumps(await config.async_load(False))
            except ConfigNotFound:  # automatische Übersicht ohne gespeicherte Karten
                continue
            except Exception:  # noqa: BLE001
                _LOGGER.warning("Dashboard nicht lesbar, %s gilt als verwendet", entity_id)
                return True
            if pattern.search(dump):
                return True
        return False

    async def _async_rename_entity(
        self, entity_id: str, reason: str, *, check_used: bool
    ) -> None:
        registry = er.async_get(self.hass)
        entry = registry.async_get(entity_id)
        if entry is None or entry.device_id is None:
            return
        stored = self._entry(entry.id)
        if stored.get("manual") or (stored.get("hold") and reason == REASON_NEW):
            return
        target, _ok = await self._async_target(entry)
        self._save()
        if target is None or target == entry.entity_id:
            return
        if self._taken(target, entry.entity_id):
            self._report(
                {"kind": "collision", "entity_id": entry.entity_id, "expected": target}
            )
            return
        if check_used and await self.async_is_used(entry.entity_id):
            return
        self._rename(entry, target, reason)

    @callback
    def _rename(self, entry: er.RegistryEntry, new: str, reason: str) -> None:
        old = entry.entity_id
        self._own.add((old, new))
        er.async_get(self.hass).async_update_entity(old, new_entity_id=new)
        if reason != REASON_UNDO:
            self.data["log"].append(
                {
                    "entry": entry.id,
                    "device_id": entry.device_id,
                    "old": old,
                    "new": new,
                    "at": dt_util.utcnow().isoformat(),
                    "reason": reason,
                }
            )
        self._save()
        _LOGGER.info("%s -> %s (%s)", old, new, reason)

    async def async_resync_devices(self, device_ids: list[str], reason: str) -> None:
        devices = dr.async_get(self.hass)
        registry = er.async_get(self.hass)
        todo = set(device_ids)
        for device_id in device_ids:  # Kind-Geräte erben Bereich und Eltern-Kurznamen
            todo.update(
                child.id
                for child in dr.async_entries_for_parent_device(devices, device_id)
            )
        for device_id in todo:
            for entry in er.async_entries_for_device(
                registry, device_id, include_disabled_entities=True
            ):
                self._entry(entry.id).pop("hold", None)
                await self._async_rename_entity(
                    entry.entity_id, reason, check_used=True
                )

    # --- Rückgängig ---------------------------------------------------------

    async def async_undo(
        self, device_id: str | None
    ) -> dict[str, list[dict[str, str]]]:
        registry = er.async_get(self.hass)
        renamed, skipped, keep = [], [], []
        blocked: set[str] = set()  # Entitäten, deren späterer Schritt nicht zurückging
        family = None
        if device_id is not None:  # wie beim Nachziehen: Kind-Geräte gehören dazu
            family = {device_id} | {
                child.id
                for child in dr.async_entries_for_parent_device(
                    dr.async_get(self.hass), device_id
                )
            }
        for item in reversed(self.data["log"]):
            if (
                family is not None and item["device_id"] not in family
            ) or item["entry"] in blocked:
                keep.append(item)
                continue
            entry = registry.async_get(item["entry"])
            if entry is None or entry.entity_id != item["new"]:
                continue  # Entität weg oder inzwischen anders benannt: Eintrag erledigt
            if self._taken(item["old"], entry.entity_id):
                skipped.append(
                    {
                        "entity_id": entry.entity_id,
                        "old": item["old"],
                        "reason": "taken",
                    }
                )
                keep.append(item)
                blocked.add(item["entry"])
                continue
            if await self.async_is_used(entry.entity_id):
                skipped.append(
                    {"entity_id": entry.entity_id, "old": item["old"], "reason": "used"}
                )
                keep.append(item)
                blocked.add(item["entry"])
                continue
            self._rename(entry, item["old"], REASON_UNDO)
            self._entry(entry.id)["hold"] = True
            renamed.append({"entity_id": item["old"], "was": item["new"]})
        self.data["log"] = list(reversed(keep))
        self._save()
        return {"renamed": renamed, "skipped": skipped}

    # --- Prüfen -----------------------------------------------------------

    async def async_findings(self) -> list[dict[str, str]]:
        findings: list[dict[str, str]] = []
        devices = dr.async_get(self.hass)
        registry = er.async_get(self.hass)
        for device in [*devices.devices, *devices.child_devices]:
            self._ensure_short_name_or_issue(device)
            if device.id not in self.data["short_names"] and not isinstance(
                device, dr.ChildDeviceEntry
            ):
                if device.disabled_by is None:
                    findings.append(
                        {
                            "kind": "no_short_name",
                            "device_id": device.id,
                            "device": device_name(device),
                        }
                    )
        for entry in list(registry.entities.values()):
            if entry.device_id is None:
                if entry.domain.startswith("input_") or entry.platform in (
                    "template",
                    "group",
                    "counter",
                    "timer",
                ):
                    name = entry.name or entry.original_name or ""
                    object_id = entry.entity_id.split(".", 1)[1]
                    if umlaut_tokens(name) & set(object_id.split("_")):
                        findings.append(
                            {"kind": "helper_umlaut", "entity_id": entry.entity_id}
                        )
                continue
            stored = self._entry(entry.id)
            if stored.get("hold"):
                continue
            if entry.device_id not in self.data["short_names"]:
                continue  # als no_short_name gemeldet
            target, ok = await self._async_target(entry)
            if stored.get("manual"):
                if target == entry.entity_id:  # folgt dem Schema, also wieder mitziehen
                    del stored["manual"]
                continue
            if not ok:
                # Deaktiviert kennt sie nur den Namen aus der Registry, beim Aktivieren wird neu berechnet.
                # Steckt ein deutsches Wort mit Umlaut in der ID, trotzdem melden: auch ausgeschaltet soll sie stimmen.
                object_id = entry.entity_id.split(".", 1)[1]
                german_id = umlaut_tokens(entry.original_name or "") & set(object_id.split("_"))
                if entry.disabled_by is None or german_id:
                    findings.append(
                        {"kind": "no_english_name", "entity_id": entry.entity_id}
                    )
                continue
            if target is None or target == entry.entity_id:
                continue
            if self._taken(target, entry.entity_id):
                findings.append(
                    {
                        "kind": "collision",
                        "entity_id": entry.entity_id,
                        "expected": target,
                    }
                )
            else:
                used = await self.async_is_used(entry.entity_id)
                findings.append(
                    {
                        "kind": "used" if used else "mismatch",
                        "entity_id": entry.entity_id,
                        "expected": target,
                    }
                )
        self._save()
        return findings

    async def async_check(self) -> list[dict[str, str]]:
        findings = await self.async_findings()
        current = {
            self._report(finding)
            for finding in findings
            if finding["kind"] != "no_short_name"
        }
        for issue_id in self._finding_issues - current:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        self._finding_issues = current
        return findings

    @callback
    def _report(self, finding: dict[str, str]) -> str:
        issue_id = f"finding_{finding['kind']}_{finding['entity_id']}"
        self._finding_issues.add(issue_id)
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            config_entry_id=self.entry_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=f"finding_{finding['kind']}",
            translation_placeholders={
                "entity_id": finding["entity_id"],
                "expected": finding.get("expected", ""),
            },
        )
        return issue_id

    # --- #5460 ------------------------------------------------------------

    async def async_watch(self) -> None:
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(
                WATCH_URL,
                headers={
                    "User-Agent": f"stable-ids/{self.version}",
                    "Accept": "application/vnd.github+json",
                },
                timeout=30,
            ) as resp:
                resp.raise_for_status()
                info = await resp.json()
            state = {"comments": int(info["comments"]), "state": str(info["state"])}
        except Exception as err:  # noqa: BLE001
            _LOGGER.info("#5460 nicht abrufbar: %s", err)
            return
        watch = self.data["watch"]
        before = {"comments": watch.get("comments"), "state": watch.get("state")}
        if before["comments"] is not None and before != state:
            # Eigene ID je Stand: eine ignorierte Meldung verdeckt nicht die nächste Änderung.
            ir.async_delete_issue(self.hass, DOMAIN, self._watch_issue(before))
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._watch_issue(state),
                config_entry_id=self.entry_id,
                is_fixable=False,
                is_persistent=True,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_WATCH,
                translation_placeholders={
                    "comments": str(state["comments"]),
                    "state": state["state"],
                },
                learn_more_url=WATCH_LINK,
            )
        watch.update(state, checked=dt_util.utcnow().timestamp())
        self._save()

    @staticmethod
    def _watch_issue(state: dict[str, Any]) -> str:
        return f"{ISSUE_WATCH}_{state['comments']}_{state['state']}"
