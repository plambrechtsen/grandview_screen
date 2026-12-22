"""Cover that raises, lowers and stops the screen.

Home Assistant's up arrow is always "open" and its down arrow always "close". The
screen uses the words the other way round: its "Open" lowers it. So, like a blind,
the cover is closed when the screen is down and open when it is up. The labels in
translations/ turn this back into the screen's own words for display.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.cover import CoverEntity, CoverEntityFeature
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GrandviewConfigEntry, GrandviewCoordinator

KNOWN_STATUSES = {"opened", "opening", "closed", "closing"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GrandviewConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the cover."""
    async_add_entities([GrandviewCover(entry.runtime_data)])


class GrandviewCover(CoordinatorEntity[GrandviewCoordinator], CoverEntity):
    """A projector screen. Closed means down, open means up."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_translation_key = "screen"
    _attr_is_closed: bool | None = None
    _attr_supported_features = (
        CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP
    )

    def __init__(self, coordinator: GrandviewCoordinator) -> None:
        """Initialise the cover."""
        super().__init__(coordinator)
        info = coordinator.data
        self._attr_unique_id = f"{info.id}_screen"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, info.id)},
            name=info.name,
            manufacturer="Grandview",
            model="Projector screen",
            sw_version=info.version,
            configuration_url=f"http://{coordinator.config_entry.data[CONF_HOST]}/",
        )
        self._update_from_status()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_from_status()
        super()._handle_coordinator_update()

    def _update_from_status(self) -> None:
        raw = self.coordinator.data.status
        status = raw.lower()
        known = status in KNOWN_STATUSES
        self._attr_is_opening = status == "closing"
        self._attr_is_closing = status == "opening"
        if known:
            self._attr_is_closed = status == "opened"
        # Any other status, such as after a stop, does not say where the screen
        # is, so keep the last known answer: a screen stopped part-way is open.
        # State keeps both the open and close buttons usable.
        self._attr_assumed_state = not known
        self._attr_extra_state_attributes = {"status": raw}

    async def async_open_cover(self, **kwargs: Any) -> None:
        """Raise the screen."""
        await self.coordinator.async_command(self.coordinator.client.close)

    async def async_close_cover(self, **kwargs: Any) -> None:
        """Lower the screen."""
        await self.coordinator.async_command(self.coordinator.client.open)

    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop the screen where it is."""
        await self.coordinator.async_command(self.coordinator.client.stop)
