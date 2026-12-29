"""H70 power, current humidity, target humidity and work mode."""

from homeassistant.components.humidifier import (
    HumidifierAction,
    HumidifierDeviceClass,
    HumidifierEntity,
    HumidifierEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MAX_HUMIDITY, MIN_HUMIDITY, MODES
from .coordinator import H70Coordinator
from .entity import H70Entity

MODE_CODES = {mode: code for code, mode in MODES.items()}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry[H70Coordinator], add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    add_entities(SkinHumidifier(coordinator, key, "PowerSwitch") for key in coordinator.devices)


class SkinHumidifier(H70Entity, HumidifierEntity):
    """Control the H70 humidifier using reported device properties."""

    _attr_name = None
    _attr_translation_key = "humidifier"
    _attr_device_class = HumidifierDeviceClass.HUMIDIFIER
    _attr_supported_features = HumidifierEntityFeature.MODES
    _attr_available_modes = list(MODES.values())
    _attr_min_humidity = MIN_HUMIDITY
    _attr_max_humidity = MAX_HUMIDITY

    @property
    def is_on(self):
        return self.property_value()

    @property
    def current_humidity(self):
        return self.property_value("RelativeHumidity")

    @property
    def target_humidity(self):
        return self.property_value("SetHumidity")

    @property
    def mode(self):
        return MODES.get(self.property_value("WorkMode"))

    @property
    def action(self):
        if self.is_on is False:
            return HumidifierAction.OFF
        if self.is_on is True:
            if self.property_value("WaterShortage") is True:
                return HumidifierAction.IDLE
            return HumidifierAction.HUMIDIFYING
        return None

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_write(self.device_key, {"PowerSwitch": 1})

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_write(self.device_key, {"PowerSwitch": 0})

    async def async_set_mode(self, mode: str) -> None:
        if mode not in MODE_CODES:
            raise HomeAssistantError(
                "Unsupported H70 work mode",
                translation_domain=DOMAIN,
                translation_key="unsupported_mode",
            )
        await self.coordinator.async_write(self.device_key, {"WorkMode": MODE_CODES[mode]})

    async def async_set_humidity(self, humidity: int) -> None:
        await self.coordinator.async_write(self.device_key, {"SetHumidity": humidity})
