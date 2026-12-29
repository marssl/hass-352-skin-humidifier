"""Shared H70 entity behavior."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import H70Coordinator


class H70Entity(CoordinatorEntity[H70Coordinator]):
    """A property or control backed by the H70 snapshot."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: H70Coordinator, key: str, property_key: str) -> None:
        super().__init__(coordinator)
        self.device_key = key
        self.property_key = property_key
        self._attr_unique_id = f"{key}_{property_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, key)},
            manufacturer="352",
            model="H70",
            name="352 H70",
        )

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data.get(self.device_key) is not None

    def property_value(self, property_key: str | None = None):
        data = self.coordinator.data.get(self.device_key)
        return data.get(property_key or self.property_key) if data is not None else None
