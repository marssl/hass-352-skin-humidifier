"""Configure one Skin humidifier with an authorized 352 cloud token."""

from typing import Any

import probatio as pr
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_DEVICE_ID, CONF_TOKEN
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorType

from .api import (
    AuthenticationError,
    ConnectionError,
    DeviceNotFound,
    SkinCloudClient,
    UnexpectedResponse,
    valid_device_id,
    valid_token,
)
from .const import DOMAIN, NAME

_TOKEN = TextSelector({"type": TextSelectorType.PASSWORD})


class SkinConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add or refresh credentials for a known device."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Check the submitted device ID and token."""
        return await self._async_token_form("user", user_input)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Request a fresh token when the cloud rejects the current one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Validate the new token against the same device."""
        return await self._async_token_form(
            "reauth_confirm", user_input, self._get_reauth_entry()
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow replacing a token before it expires."""
        return await self._async_token_form(
            "reconfigure", user_input, self._get_reconfigure_entry()
        )

    async def _async_token_form(
        self,
        step_id: str,
        user_input: dict[str, Any] | None,
        entry: ConfigEntry | None = None,
    ) -> ConfigFlowResult:
        fields = {pr.Required(CONF_TOKEN): _TOKEN}
        if entry is None:
            fields = {pr.Required(CONF_DEVICE_ID): TextSelector(), **fields}

        errors: dict[str, str] = {}
        suggested_values: dict[str, str] = {}
        if user_input is not None:
            device_id = (
                entry.data[CONF_DEVICE_ID]
                if entry
                else user_input[CONF_DEVICE_ID].strip()
            )
            token = user_input[CONF_TOKEN].strip()
            if entry is None:
                suggested_values[CONF_DEVICE_ID] = device_id
            if not valid_device_id(device_id):
                errors[CONF_DEVICE_ID] = "invalid_device_id"
            if not valid_token(token):
                errors[CONF_TOKEN] = "invalid_token"
            if not errors:
                if entry is None:
                    await self.async_set_unique_id(device_id)
                    self._abort_if_unique_id_configured()
                client = SkinCloudClient(
                    async_get_clientsession(self.hass), device_id, token
                )
                try:
                    await client.async_get_status()
                except AuthenticationError:
                    errors["base"] = "invalid_auth"
                except ConnectionError:
                    errors["base"] = "cannot_connect"
                except DeviceNotFound:
                    errors["base"] = "device_not_found"
                except UnexpectedResponse:
                    errors["base"] = "unexpected_response"
                else:
                    if entry is not None:
                        return self.async_update_reload_and_abort(
                            entry, data_updates={CONF_TOKEN: token}
                        )
                    return self.async_create_entry(
                        title=NAME, data={CONF_DEVICE_ID: device_id, CONF_TOKEN: token}
                    )

        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(
                pr.Schema(fields), suggested_values
            ),
            errors=errors,
        )
