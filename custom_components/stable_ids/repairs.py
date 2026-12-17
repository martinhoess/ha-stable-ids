"""Reparaturmeldung „Kurzname festlegen“ mit Formular."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN
from .naming import device_name, normalize_short_name


class ShortNameFlow(RepairsFlow):
    def __init__(self, device_id: str) -> None:
        self._device_id = device_id

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        return (
            await self.async_step_confirm()
        )  # init bekommt die Meldungsdaten, nicht das Formular

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        entries = self.hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            return self.async_abort(reason="not_loaded")
        manager = entries[0].runtime_data
        device = dr.async_get(self.hass).async_get(self._device_id)
        if device is None:
            return self.async_abort(reason="device_gone")
        errors = {}
        if user_input is not None:
            if short := normalize_short_name(user_input["short_name"]):
                await manager.async_set_short_name(self._device_id, short)
                return self.async_create_entry(data={})
            errors["short_name"] = "invalid_short_name"
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema(
                {vol.Required("short_name", default=manager.suggestion(device)): str}
            ),
            description_placeholders={"device": device_name(device)},
            errors=errors,
        )


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    return ShortNameFlow(str((data or {})["device_id"]))
