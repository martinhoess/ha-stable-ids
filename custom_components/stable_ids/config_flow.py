"""Einrichtung ohne Felder, Kurznamen über Konfigurieren."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.helpers import device_registry as dr, selector

from .const import DOMAIN
from .naming import normalize_short_name


class StableIdsConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="Stable IDs", data={})
        return self.async_show_form(step_id="user")

    @staticmethod
    def async_get_options_flow(config_entry) -> OptionsFlow:  # noqa: ANN001
        return StableIdsOptionsFlow()


class StableIdsOptionsFlow(OptionsFlow):
    """Gerät wählen, dann Kurzname setzen."""

    _device_id: str

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._device_id = user_input["device_id"]
            return await self.async_step_short_name()
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {vol.Required("device_id"): selector.DeviceSelector()}
            ),
        )

    async def async_step_short_name(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        manager = self.config_entry.runtime_data
        device = dr.async_get(self.hass).async_get(self._device_id)
        errors = {}
        if user_input is not None:
            if short := normalize_short_name(user_input["short_name"]):
                await manager.async_set_short_name(self._device_id, short)
                return self.async_create_entry(data={})
            errors["short_name"] = "invalid_short_name"
        current = manager.data["short_names"].get(self._device_id) or (
            manager.suggestion(device) if device else ""
        )
        return self.async_show_form(
            step_id="short_name",
            data_schema=vol.Schema({vol.Required("short_name", default=current): str}),
            description_placeholders={
                "device": (device.name_by_user or device.name) if device else ""
            },
            errors=errors,
        )
