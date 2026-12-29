"""Set up 352 Skin Humidifier from a Home Assistant config entry."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .api import CloudClient, new_session
from .const import CONF_PHONE_NUMBER, DOMAIN_HANDOFF, PLATFORMS, TITLE, TITLE_ZH
from .coordinator import H70Coordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry[H70Coordinator]) -> bool:
    """Use the grant already established by the config flow when available."""
    if hass.config.language.startswith("zh") and entry.title == TITLE:
        hass.config_entries.async_update_entry(entry, title=TITLE_ZH)
    session = new_session()
    entry.async_on_unload(session.close)
    grant = None
    if handoff := hass.data.get(DOMAIN_HANDOFF, {}).pop(entry.unique_id, None):
        grant, timeout = handoff
        timeout.cancel()
    coordinator = H70Coordinator(
        hass,
        entry,
        CloudClient(
            session, entry.data[CONF_PHONE_NUMBER], entry.data[CONF_PASSWORD],
            grant=grant,
        ),
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry[H70Coordinator]) -> bool:
    """Unload the H70 platforms; the config entry owns the TLS session."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
