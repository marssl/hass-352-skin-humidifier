"""Read-only H70 measurements and diagnostics."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, SIGNAL_STRENGTH_DECIBELS_MILLIWATT, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import NUMERIC_SENSORS
from .coordinator import H70Coordinator
from .entity import H70Entity

SENSORS = {**NUMERIC_SENSORS, "HardwareFirmwareVersion": "firmware_version"}
UNITS = {
    "CurrentTemperature": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
    "RelativeHumidity": (SensorDeviceClass.HUMIDITY, PERCENTAGE),
    "WiFI_RSSI": (SensorDeviceClass.SIGNAL_STRENGTH, SIGNAL_STRENGTH_DECIBELS_MILLIWATT),
    "FilterLifeTimeDays_1": (None, UnitOfTime.DAYS),
    "FilterLifeTimePercent_1": (None, PERCENTAGE),
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry[H70Coordinator], add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    add_entities(
        H70Sensor(coordinator, key, prop) for key in coordinator.devices for prop in SENSORS
    )


class H70Sensor(H70Entity, SensorEntity):
    """Expose a read-only property."""

    def __init__(self, coordinator: H70Coordinator, key: str, prop: str) -> None:
        super().__init__(coordinator, key, prop)
        self._attr_translation_key = SENSORS[prop]
        self._attr_device_class, self._attr_native_unit_of_measurement = UNITS.get(prop, (None, None))

    @property
    def native_value(self):
        return self.property_value()
