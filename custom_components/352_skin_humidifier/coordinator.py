"""Poll H70 snapshots and verify writes against device readback."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import timedelta
import logging
from math import isfinite
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import CloudClient, CloudError, Device, InvalidAuth
from .const import (
    BINARY_SENSORS,
    DOMAIN,
    MAX_HUMIDITY,
    MAX_WIND_SPEED,
    MIN_HUMIDITY,
    MIN_WIND_SPEED,
    MODES,
    NUMERIC_SENSORS,
    SWITCHES,
    TITLE,
)

_LOGGER = logging.getLogger(__name__)
BINARY_PROPERTIES = {"PowerSwitch", *SWITCHES, *BINARY_SENSORS}
WRITE_RANGES = {
    "PowerSwitch": (0, 1),
    "WorkMode": (min(MODES), max(MODES)),
    "SetHumidity": (MIN_HUMIDITY, MAX_HUMIDITY),
    "WindSpeed": (MIN_WIND_SPEED, MAX_WIND_SPEED),
    **dict.fromkeys(SWITCHES, (0, 1)),
}
Snapshot = dict[str, bool | int | float | str]


def binary_value(value: Any) -> bool | None:
    """Interpret the binary representations used by the device."""
    if value in (True, 1, "1"):
        return True
    if value in (False, 0, "0"):
        return False
    return None


def numeric_value(value: Any) -> int | float | None:
    """Return only finite numbers, including string and float readings."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    if not isfinite(number):
        return None
    return int(number) if number.is_integer() else number


def snapshot(properties: Mapping[str, Any]) -> Snapshot:
    """Keep only supported properties and parse values from the device snapshot."""
    if not isinstance(properties, Mapping):
        raise CloudError("Invalid H70 property snapshot")
    clean: Snapshot = {}
    numeric_keys = {"SetHumidity", "RelativeHumidity", "WorkMode", "WindSpeed", *NUMERIC_SENSORS}
    for key in BINARY_PROPERTIES | numeric_keys | {"HardwareFirmwareVersion"}:
        raw = properties.get(key)
        value = raw.get("value") if isinstance(raw, Mapping) else raw
        if key in BINARY_PROPERTIES:
            parsed = binary_value(value)
        elif key in numeric_keys:
            parsed = numeric_value(value)
        else:
            parsed = value if isinstance(value, str) and value else None
        if parsed is not None:
            clean[key] = parsed
    if not clean:
        raise CloudError("H70 returned no supported property values")
    return clean


class H70Coordinator(DataUpdateCoordinator[dict[str, Snapshot | None]]):
    """Track online status and the latest successful read per device."""

    config_entry: ConfigEntry[H70Coordinator]

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: CloudClient) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=TITLE, update_interval=timedelta(seconds=45)
        )
        self.client = client
        self.devices: dict[str, Device] = {}
        self._operations = asyncio.Lock()

    async def _async_update_data(self) -> dict[str, Snapshot | None]:
        async with self._operations:
            try:
                bindings = await self.client.devices()
                latest = {device.registry_id: device for device in bindings}
                if not self.devices:
                    self.devices = latest
                    if not self.devices:
                        raise UpdateFailed("No bound H70 humidifier found")
                self.devices.update(
                    {key: latest[key] for key in self.devices.keys() & latest.keys()}
                )
                return {
                    key: await self._read_device(latest.get(key))
                    for key in self.devices
                }
            except InvalidAuth:
                raise ConfigEntryAuthFailed("352Life credentials rejected") from None
            except CloudError:
                raise UpdateFailed("Unable to read 352Life device bindings") from None

    async def _read_device(self, device: Device | None) -> Snapshot | None:
        if device is None or device.online is not True:
            return None
        try:
            return snapshot(await self.client.read(device))
        except InvalidAuth:
            raise
        except CloudError:
            return None

    async def async_write(self, key: str, items: Mapping[str, int]) -> None:
        """Send supported commands, then publish only the device's reported values."""
        async with self._operations:
            if not items or any(
                name not in WRITE_RANGES or type(value) is not int
                or not WRITE_RANGES[name][0] <= value <= WRITE_RANGES[name][1]
                for name, value in items.items()
            ):
                raise HomeAssistantError(
                    "Unsupported H70 property or value",
                    translation_domain=DOMAIN,
                    translation_key="unsupported_write",
                )
            if not self.last_update_success or self.data.get(key) is None:
                raise HomeAssistantError(
                    "H70 is unavailable",
                    translation_domain=DOMAIN,
                    translation_key="device_unavailable",
                )

            device = self.devices[key]
            readback = None
            try:
                await self.client.write(device, items)
                for attempt in range(3):
                    if attempt:
                        await asyncio.sleep(0.75)
                    readback = await self._read_device(device)
                    if readback is not None and all(
                        readback.get(prop) == value for prop, value in items.items()
                    ):
                        self.async_set_updated_data({**self.data, key: readback})
                        return
            except CloudError:
                self.async_set_updated_data({**self.data, key: None})
                raise HomeAssistantError(
                    "H70 write could not be confirmed",
                    translation_domain=DOMAIN,
                    translation_key="write_unconfirmed",
                ) from None
            self.async_set_updated_data({**self.data, key: readback})
            raise HomeAssistantError(
                "H70 did not report the requested values",
                translation_domain=DOMAIN,
                translation_key="write_mismatch",
            )
