"""Read the humidifier's reported power switch state."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import CONF_DEVICE_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SkinConfigEntry
from .entity import SkinEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: SkinConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Publish the read-only power state."""
    async_add_entities(
        [SkinPowerSensor(entry.runtime_data, entry.data[CONF_DEVICE_ID], "power")]
    )


class SkinPowerSensor(SkinEntity, BinarySensorEntity):
    """Show whether the power switch is on without implying active humidification."""

    _attr_device_class = BinarySensorDeviceClass.POWER

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.power
