from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .coordinator import ZaptecCoordinator

from .const import (
    CONF_BATTERY_CONSUMPTION_ENTITY,
    CONF_BATTERY_SOC_ENTITY,
    CONF_CHARGER_CONSUMPTION_ENTITY,
    CONF_GRID_CONSUMPTION_ENTITY,
    MIN_SOC,
    POWER_SMOOTHING_THRESHOLD,
    SMOOTHING_RATIO,
    CHARGER_MIN_POWER,
    CHARGER_MAX_POWER,
)


class Balancer:
    def __init__(self, coordinator: ZaptecCoordinator):
        self.coordinator = coordinator
        self.eco_power = 0.0
        self._previous_power = 0.0
        self.charger_modes: dict[str, str] = {}
        self.target_powers: dict[str, float] = {}
        self._last_sent_currents: dict[str, int] = {}

    async def balance_load(self, charger_data: dict[str, Any]):
        """Balance load across chargers."""
        # 1. Identify active eco chargers (Overproduction mode and charging/connected)
        active_eco_chargers = 0
        for charger_id, data in charger_data.items():
            mode = self.charger_modes.get(charger_id, "Overproduction")
            # Operation mode 2: Connected, 3: Charging
            op_mode = data["states"].charger_operation_mode
            if mode == "Overproduction" and op_mode in (2, 3):
                active_eco_chargers += 1

        # 2. Calculate available eco power per charger
        available_eco_power_per_charger = 0.0
        if active_eco_chargers > 0:
            available_eco_power_per_charger = self.eco_power / active_eco_chargers

        # Clamp between min and max
        if available_eco_power_per_charger < CHARGER_MIN_POWER:
            available_eco_power_per_charger = CHARGER_MIN_POWER
        if available_eco_power_per_charger > CHARGER_MAX_POWER:
            available_eco_power_per_charger = CHARGER_MAX_POWER

        # 3. Calculate target power for each charger
        for charger_id, data in charger_data.items():
            op_mode = data["states"].charger_operation_mode
            if op_mode not in (2, 3):
                target_power = 0.0
            else:
                mode = self.charger_modes.get(charger_id, "Overproduction")
                if mode == "Overproduction":
                    target_power = available_eco_power_per_charger
                elif mode == "Fast":
                    target_power = self.coordinator.limits.get("fast", 12.0)
                elif mode == "Slow":
                    target_power = self.coordinator.limits.get("slow", 6.0)
                else:
                    target_power = 0.0

            self.target_powers[charger_id] = target_power

            # 4. Set output (Target Current in Amps)
            # Factor 0.69 converts kW to Amps for 3-phase 230V
            target_current = int(target_power / 0.69)

            if self._last_sent_currents.get(charger_id) != target_current:
                if await self.coordinator.hub.update_charger(charger_id, target_current):
                    self._last_sent_currents[charger_id] = target_current

    def update_eco_power(self):
        """Update eco power based on system power consumption."""
        entry_data = self.coordinator.config_entry.data
        grid_entity = entry_data[CONF_GRID_CONSUMPTION_ENTITY]
        battery_entity = entry_data.get(CONF_BATTERY_CONSUMPTION_ENTITY)
        soc_entity = entry_data.get(CONF_BATTERY_SOC_ENTITY)
        charger_entity = entry_data[CONF_CHARGER_CONSUMPTION_ENTITY]

        def get_value(entity_id: str | None) -> float:
            if not entity_id:
                return 0.0
            state = self.coordinator.hass.states.get(entity_id)
            if state is None or state.state in (None, "unknown", "unavailable"):
                return 0.0
            try:
                return float(state.state)
            except ValueError:
                return 0.0

        power = get_value(grid_entity)
        battery_power = get_value(battery_entity)
        battery_soc = get_value(soc_entity)
        chargers_power = get_value(charger_entity)

        available_power = 0.0

        # Adjust system power by subtracting chargers power
        power -= chargers_power

        # Add charging battery power as positive if SOC is above minimum
        if battery_soc > MIN_SOC:
            available_power += -battery_power

        # Add export power as positive
        if power < 0:
            available_power += -power

        # Apply smoothing if there's a sudden spike and previous power was high
        if (
                abs(self._previous_power - available_power) > POWER_SMOOTHING_THRESHOLD
                and self._previous_power >= 4
        ):
            available_power = (
                    self._previous_power * SMOOTHING_RATIO
                    + available_power * (1 - SMOOTHING_RATIO)
            )

        self.eco_power = available_power
        self._previous_power = available_power
