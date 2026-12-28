"""Read the humidifier's environment, humidity target and mode."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import CONF_DEVICE_ID, PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import MODE_BY_VALUE
from .coordinator import SkinConfigEntry, SkinCoordinator
from .entity import SkinEntity

_SENSORS = (
    SensorEntityDescription(
        key="current_humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="target_humidity",
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:water-percent",
    ),
    SensorEntityDescription(
        key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="mode",
        device_class=SensorDeviceClass.ENUM,
        options=list(MODE_BY_VALUE.values()),
        icon="mdi:air-humidifier",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: SkinConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up sensors for the reported fields."""
    async_add_entities(
        SkinSensor(entry.runtime_data, entry.data[CONF_DEVICE_ID], description)
        for description in _SENSORS
    )


class SkinSensor(SkinEntity, SensorEntity):
    """Expose a single measurement or reported setting."""

    def __init__(
        self,
        coordinator: SkinCoordinator,
        device_id: str,
        description: SensorEntityDescription,
    ) -> None:
        super().__init__(coordinator, device_id, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | str | None:
        return getattr(self.coordinator.data, self.entity_description.key)
