"""The Grandview Projector Screen integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import GrandviewClient
from .coordinator import GrandviewConfigEntry, GrandviewCoordinator

PLATFORMS = [Platform.COVER]


async def async_setup_entry(hass: HomeAssistant, entry: GrandviewConfigEntry) -> bool:
    """Set up a screen from a config entry."""
    client = GrandviewClient(async_get_clientsession(hass), entry.data[CONF_HOST])
    coordinator = GrandviewCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GrandviewConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
