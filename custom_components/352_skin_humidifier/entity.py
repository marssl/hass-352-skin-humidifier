"""Shared device information for the 352 Skin entities."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME
from .coordinator import SkinCoordinator


class SkinEntity(CoordinatorEntity[SkinCoordinator]):
    """Associate all status entities with the same physical device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SkinCoordinator, device_id: str, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer="352",
            name=NAME,
            model="Skin",
            translation_key="skin",
        )
