"""Set up the 352 Skin humidifier integration."""

from homeassistant.const import CONF_DEVICE_ID, CONF_TOKEN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SkinCloudClient
from .coordinator import SkinConfigEntry, SkinCoordinator

_PLATFORMS = (Platform.BINARY_SENSOR, Platform.SENSOR)


async def async_setup_entry(hass: HomeAssistant, entry: SkinConfigEntry) -> bool:
    """Load a device and publish entities after the first successful poll."""
    client = SkinCloudClient(
        async_get_clientsession(hass),
        entry.data[CONF_DEVICE_ID],
        entry.data[CONF_TOKEN],
    )
    entry.runtime_data = SkinCoordinator(hass, entry, client)
    await entry.runtime_data.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, _PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SkinConfigEntry) -> bool:
    """Remove entities and let HA clean up coordinator subscriptions."""
    return await hass.config_entries.async_unload_platforms(entry, _PLATFORMS)
