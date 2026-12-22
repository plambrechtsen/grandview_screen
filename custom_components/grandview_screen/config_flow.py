"""Config flow for the Grandview Projector Screen integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import GrandviewClient, GrandviewError, ScreenInfo
from .const import DOMAIN

SCHEMA = vol.Schema({vol.Required(CONF_HOST): str})


class GrandviewConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the IP address and check that a screen answers there."""

    VERSION = 1

    async def _async_probe(self, host: str) -> ScreenInfo | None:
        client = GrandviewClient(async_get_clientsession(self.hass), host)
        try:
            return await client.get_info()
        except GrandviewError:
            return None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a screen."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            if info := await self._async_probe(host):
                await self.async_set_unique_id(info.id)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(title=info.name, data={CONF_HOST: host})
            errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the IP address of an existing screen."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            if info := await self._async_probe(host):
                await self.async_set_unique_id(info.id)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_HOST: host}
                )
            errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )
