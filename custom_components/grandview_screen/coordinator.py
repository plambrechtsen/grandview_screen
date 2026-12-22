"""Polling for the Grandview Projector Screen integration."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import GrandviewClient, GrandviewError, ScreenInfo
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type GrandviewConfigEntry = ConfigEntry[GrandviewCoordinator]


class GrandviewCoordinator(DataUpdateCoordinator[ScreenInfo]):
    """Keep the screen's status up to date."""

    config_entry: GrandviewConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: GrandviewConfigEntry,
        client: GrandviewClient,
    ) -> None:
        """Initialise the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> ScreenInfo:
        try:
            info = await self.client.get_info()
        except GrandviewError as err:
            raise UpdateFailed(str(err)) from err
        if info.id != self.config_entry.unique_id:
            raise UpdateFailed("A different screen is answering at this address")
        return info

    async def async_command(self, command: Callable[[], Awaitable[str]]) -> None:
        """Send a command and publish the status the screen answers with."""
        try:
            status = await command()
        except GrandviewError as err:
            raise HomeAssistantError(str(err)) from err
        self.async_set_updated_data(replace(self.data, status=status))
