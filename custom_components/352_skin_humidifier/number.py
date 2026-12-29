"""H70 wind speed."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MAX_WIND_SPEED, MIN_WIND_SPEED
from .coordinator import H70Coordinator
from .entity import H70Entity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry[H70Coordinator], add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    add_entities(WindSpeed(coordinator, key, "WindSpeed") for key in coordinator.devices)


class WindSpeed(H70Entity, NumberEntity):
    """Set the 1–20 wind speed step."""

    _attr_translation_key = "wind_speed"
    _attr_mode = NumberMode.SLIDER
    _attr_native_min_value = MIN_WIND_SPEED
    _attr_native_max_value = MAX_WIND_SPEED
    _attr_native_step = 1

    @property
    def native_value(self):
        return self.property_value()

    async def async_set_native_value(self, value: float) -> None:
        if not MIN_WIND_SPEED <= value <= MAX_WIND_SPEED or value % 1 != 0:
            raise HomeAssistantError(
                "H70 wind speed requires a whole number from 1 to 20",
                translation_domain=DOMAIN,
                translation_key="invalid_wind_speed",
            )
        await self.coordinator.async_write(self.device_key, {"WindSpeed": int(value)})
