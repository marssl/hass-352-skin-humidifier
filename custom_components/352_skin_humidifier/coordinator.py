"""Coordinate status polls for all entities of a single device."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AuthenticationError, CloudError, DeviceStatus, SkinCloudClient
from .const import NAME, POLL_INTERVAL

_LOGGER = logging.getLogger(__name__)


class SkinCoordinator(DataUpdateCoordinator[DeviceStatus]):
    """Keep the device entities in sync with the cloud status response."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: SkinCloudClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=NAME,
            update_interval=POLL_INTERVAL,
            always_update=False,
        )
        self._client = client

    async def _async_update_data(self) -> DeviceStatus:
        try:
            return await self._client.async_get_status()
        except AuthenticationError as err:
            raise ConfigEntryAuthFailed(str(err)) from None
        except CloudError as err:
            raise UpdateFailed(str(err)) from None


type SkinConfigEntry = ConfigEntry[SkinCoordinator]
