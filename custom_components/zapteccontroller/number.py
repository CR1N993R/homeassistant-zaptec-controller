from __future__ import annotations

from homeassistant.components.number import RestoreNumber
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ZaptecConfigEntry
from .const import DOMAIN
from .coordinator import ZaptecCoordinator


async def async_setup_entry(
    hass,
    entry: ZaptecConfigEntry,
    async_add_entities,
) -> None:
    """Set up the Zaptec number entities."""
    coordinator = entry.runtime_data.coordinator

    async_add_entities(
        [
            ZaptecLimitNumber(coordinator, "slow", 6.0),
            ZaptecLimitNumber(coordinator, "fast", 12.0),
        ]
    )


class ZaptecLimitNumber(CoordinatorEntity[ZaptecCoordinator], RestoreNumber):
    """Representation of a Zaptec limit configuration number."""

    _attr_has_entity_name = True
    _attr_native_min_value = 6
    _attr_native_max_value = 22
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "kW"

    def __init__(
        self,
        coordinator: ZaptecCoordinator,
        limit_type: str,
        default_value: float,
    ) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator)
        self.limit_type = limit_type
        self._attr_translation_key = f"{limit_type}_limit"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.installation_id)},
            name="Zaptec Hub",
            manufacturer="Zaptec",
            model="Zaptec Controller",
        )
        self._attr_unique_id = f"{coordinator.installation_id}_{limit_type}_limit"
        self._default_value = default_value

    async def async_added_to_hass(self) -> None:
        """Restore previous state."""
        await super().async_added_to_hass()
        if (last_number_data := await self.async_get_last_number_data()) is not None:
            self._attr_native_value = last_number_data.native_value
        else:
            self._attr_native_value = self._default_value

        # Initialize coordinator limits
        self.coordinator.limits[self.limit_type] = self._attr_native_value

    async def async_set_native_value(self, value: float) -> None:
        """Update the current value."""
        self._attr_native_value = value
        self.coordinator.limits[self.limit_type] = value
        self.async_write_ha_state()
