from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy, UnitOfPower
from homeassistant.helpers.device_registry import DeviceInfo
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
    """Set up the Zaptec sensors."""
    coordinator = entry.runtime_data.coordinator

    async_add_entities([ZaptecEcoPowerSensor(coordinator)])

    added_chargers = set()

    def add_entities():
        """Add new entities when discovered."""
        new_entities = []
        for charger_id in coordinator.data:
            if charger_id not in added_chargers:
                charger = coordinator.data[charger_id]["charger"]
                new_entities.append(ZaptecPowerSensor(coordinator, charger))
                new_entities.append(ZaptecMeterSensor(coordinator, charger))
                new_entities.append(ZaptecModeSensor(coordinator, charger))
                new_entities.append(ZaptecTargetPowerSensor(coordinator, charger))
                added_chargers.add(charger_id)
        if new_entities:
            async_add_entities(new_entities)

    add_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_entities))


class ZaptecSensor(CoordinatorEntity[ZaptecCoordinator], SensorEntity):
    """Base class for Zaptec sensors."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ZaptecCoordinator, charger: ZaptecCharger) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.charger = charger
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, charger.device_id)},
            name=charger.name,
            manufacturer="Zaptec",
            model="Zaptec Charger",
        )
        self._attr_unique_id = f"{charger.id}_{self.sensor_type}"

    @property
    def sensor_type(self) -> str:
        """Return the sensor type."""
        raise NotImplementedError


class ZaptecPowerSensor(ZaptecSensor):
    """Zaptec Power Sensor."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    sensor_type = "power"
    _attr_translation_key = "power"

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
        return self.coordinator.data[self.charger.id]["states"].total_charge_power


class ZaptecMeterSensor(ZaptecSensor):
    """Zaptec Meter Sensor."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    sensor_type = "meter"
    _attr_translation_key = "meter"

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
        return self.coordinator.data[self.charger.id]["states"].meter_reading

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Return the unit of measurement."""
        unit = self.coordinator.data[self.charger.id]["states"].meter_unit
        if unit == "kWh":
            return UnitOfEnergy.KILO_WATT_HOUR
        return unit

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Return the state attributes."""
        signed_value = self.coordinator.data[self.charger.id][
            "states"
        ].signed_meter_value
        if signed_value:
            return {"signed_meter_value": signed_value}
        return None


class ZaptecModeSensor(ZaptecSensor):
    """Zaptec Mode Sensor."""

    sensor_type = "mode"
    _attr_translation_key = "mode"

    @property
    def native_value(self) -> int | None:
        """Return the state of the sensor."""
        return self.coordinator.data[self.charger.id]["states"].charger_operation_mode


class ZaptecTargetPowerSensor(ZaptecSensor):
    """Zaptec Target Power Sensor."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    sensor_type = "target_power"
    _attr_translation_key = "target_power"

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
        return self.coordinator.balancer.target_powers.get(self.charger.id)


class ZaptecEcoPowerSensor(CoordinatorEntity[ZaptecCoordinator], SensorEntity):
    """Zaptec Eco Power Sensor."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_translation_key = "eco_power"

    def __init__(self, coordinator: ZaptecCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.installation_id}_eco_power"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.installation_id)},
            name="Zaptec Installation",
            manufacturer="Zaptec",
            model="Installation Balancer",
        )

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
        return self.coordinator.balancer.eco_power
