"""Independently controlled H70 switches."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import SWITCHES
from .coordinator import H70Coordinator
from .entity import H70Entity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry[H70Coordinator], add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    add_entities(
        H70Switch(coordinator, key, prop) for key in coordinator.devices for prop in SWITCHES
    )


class H70Switch(H70Entity, SwitchEntity):
    """Read and write one binary property."""

    def __init__(self, coordinator: H70Coordinator, key: str, prop: str) -> None:
        super().__init__(coordinator, key, prop)
        self._attr_translation_key = SWITCHES[prop]

    @property
    def is_on(self):
        return self.property_value()

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_write(self.device_key, {self.property_key: 1})

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_write(self.device_key, {self.property_key: 0})
