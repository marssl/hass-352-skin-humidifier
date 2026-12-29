"""Set up and reauthenticate a 352Life account."""

from uuid import uuid4

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD
from homeassistant.helpers.selector import TextSelector, TextSelectorType

from .api import AccessDenied, CloudClient, CloudError, InvalidAuth, new_session, valid_account
from .const import CONF_PHONE_NUMBER, DOMAIN, DOMAIN_HANDOFF, TITLE, TITLE_ZH

SCHEMA = vol.Schema({
    vol.Required(CONF_PHONE_NUMBER): TextSelector({"type": TextSelectorType.TEL}),
    vol.Required(CONF_PASSWORD): TextSelector({"type": TextSelectorType.PASSWORD}),
})


class SkinHumidifierConfigFlow(ConfigFlow, domain=DOMAIN):
    """Collect credentials and verify the account before creating an entry."""

    VERSION = 1

    async def _async_login(self, user_input: dict | None, *, reauth: bool = False) -> ConfigFlowResult:
        step = "reauth_confirm" if reauth else "user"
        if user_input is None:
            return self.async_show_form(step_id=step, data_schema=SCHEMA)

        account = user_input[CONF_PHONE_NUMBER].strip()
        password = user_input[CONF_PASSWORD]
        entry = self._get_reauth_entry() if reauth else None
        if not valid_account(account) or not password:
            error = "invalid_auth"
        elif entry is not None and account != entry.data[CONF_PHONE_NUMBER]:
            error = "wrong_account"
        elif entry is None and self._account_configured(account):
            return self.async_abort(reason="already_configured")
        else:
            try:
                async with new_session() as session:
                    client = CloudClient(session, account, password)
                    devices = await client.devices()
            except InvalidAuth:
                error = "invalid_auth"
            except AccessDenied:
                error = "access_denied"
            except CloudError:
                error = "cannot_connect"
            else:
                if devices:
                    return await self._async_finish_login(entry, client)
                error = "no_h70"

        return self.async_show_form(step_id=step, data_schema=SCHEMA, errors={"base": error})

    def _account_configured(self, account: str) -> bool:
        return any(
            entry.data.get(CONF_PHONE_NUMBER) == account for entry in self._async_current_entries()
        )

    async def _async_finish_login(
        self, entry: ConfigEntry | None, client: CloudClient
    ) -> ConfigFlowResult:
        data = {CONF_PHONE_NUMBER: client.account, CONF_PASSWORD: client.password}
        key = entry.unique_id if entry else uuid4().hex
        if entry is None:
            await self.async_set_unique_id(key)
            if self._account_configured(client.account):
                return self.async_abort(reason="already_configured")

        # Pass only the short-lived grant, while keeping each TLS session independently owned.
        grants = self.hass.data.setdefault(DOMAIN_HANDOFF, {})
        if previous := grants.get(key):
            previous[1].cancel()
        grants[key] = (client.grant, self.hass.loop.call_later(60, grants.pop, key, None))
        if entry is not None:
            return self.async_update_reload_and_abort(entry, data_updates=data)
        title = TITLE_ZH if self.hass.config.language.startswith("zh") else TITLE
        return self.async_create_entry(title=title, data=data)

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        return await self._async_login(user_input)

    async def async_step_reauth(self, entry_data: dict) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict | None = None) -> ConfigFlowResult:
        return await self._async_login(user_input, reauth=True)
