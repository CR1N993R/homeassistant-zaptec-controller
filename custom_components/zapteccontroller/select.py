from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ZaptecConfigEntry
from .const import DOMAIN
from .coordinator import ZaptecCoordinator
from .hub import ZaptecCharger


async def async_setup_entry(
    hass,
    entry: ZaptecConfigEntry,
    async_add_entities,
) -> None:
    """Set up the Zaptec select entities."""
    coordinator = entry.runtime_data.coordinator

    added_chargers = set()

    def add_entities():
        """Add new entities when discovered."""
        new_entities = []
        for charger_id in coordinator.data:
            if charger_id not in added_chargers:
                charger = coordinator.data[charger_id]["charger"]
                new_entities.append(ZaptecModeSelect(coordinator, charger))
                added_chargers.add(charger_id)
        if new_entities:
            async_add_entities(new_entities)

    add_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_entities))


class ZaptecModeSelect(CoordinatorEntity[ZaptecCoordinator], SelectEntity, RestoreEntity):
    """Representation of a Zaptec max kW select entity."""

    _attr_has_entity_name = True
    _attr_options = ["Slow", "Fast", "Overproduction"]
    _attr_translation_key = "charge_mode"

    def __init__(self, coordinator: ZaptecCoordinator, charger: ZaptecCharger) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator)
        self.charger = charger
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, charger.device_id)},
            name=charger.name,
            manufacturer="Zaptec",
            model="Zaptec Charger",
        )
        self._attr_unique_id = f"{charger.id}_charge_mode"
        self._attr_current_option = "Overproduction"

    async def async_added_to_hass(self) -> None:
        """Restore previous state."""
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            if last_state.state in self._attr_options:
                self._attr_current_option = last_state.state

        # Initialize balancer mode
        self.coordinator.balancer.charger_modes[self.charger.id] = (
            self._attr_current_option
        )

    async def async_select_option(self, option: str) -> None:
        """Change the selected option."""
        self._attr_current_option = option
        self.coordinator.balancer.charger_modes[self.charger.id] = option
        # Trigger immediate balancing if data is available
        if self.coordinator.data:
            await self.coordinator.balancer.balance_load(self.coordinator.data)
        self.async_write_ha_state()
