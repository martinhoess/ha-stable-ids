"""stable_ids: englische Entity-IDs bei deutschen Namen."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.loader import async_get_integration

from .const import DOMAIN
from .manager import StableIds

type StableIdsConfigEntry = ConfigEntry[StableIds]


async def async_setup_entry(hass: HomeAssistant, entry: StableIdsConfigEntry) -> bool:
    integration = await async_get_integration(hass, DOMAIN)
    manager = StableIds(hass, str(integration.version), entry.entry_id)
    entry.runtime_data = manager
    await manager.async_start()

    async def check(_call: ServiceCall) -> ServiceResponse:
        return {"findings": await manager.async_check()}

    async def undo(call: ServiceCall) -> ServiceResponse:
        return await manager.async_undo(call.data.get("device_id"))

    hass.services.async_register(
        DOMAIN, "check", check, supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN,
        "undo",
        undo,
        schema=vol.Schema({vol.Optional("device_id"): cv.string}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: StableIdsConfigEntry) -> bool:
    hass.services.async_remove(DOMAIN, "check")
    hass.services.async_remove(DOMAIN, "undo")
    await entry.runtime_data.async_stop()
    return True
