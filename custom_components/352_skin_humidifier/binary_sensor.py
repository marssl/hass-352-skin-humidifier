"""Read-only H70 water and filter warnings."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import BINARY_SENSORS
from .coordinator import H70Coordinator
from .entity import H70Entity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry[H70Coordinator], add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    add_entities(
        H70BinarySensor(coordinator, key, prop)
        for key in coordinator.devices
        for prop in BINARY_SENSORS
    )


class H70BinarySensor(H70Entity, BinarySensorEntity):
    """Expose an independent device warning."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: H70Coordinator, key: str, prop: str) -> None:
        super().__init__(coordinator, key, prop)
        self._attr_translation_key = BINARY_SENSORS[prop]

    @property
    def is_on(self):
        return self.property_value()
