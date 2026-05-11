"""Constants for the Zaptec Controller integration."""

DOMAIN = "zapteccontroller"

CONF_INSTALLATION_ID = "installation_id"
CONF_HOST = "host"
CONF_GRID_CONSUMPTION_ENTITY = "grid_consumption_entity"
CONF_BATTERY_CONSUMPTION_ENTITY = "battery_consumption_entity"
CONF_BATTERY_SOC_ENTITY = "battery_soc_entity"
CONF_CHARGER_CONSUMPTION_ENTITY = "charger_consumption_entity"

MIN_SOC = 20.0
POWER_SMOOTHING_THRESHOLD = 2.0
SMOOTHING_RATIO = 0.5
POWER_LIMIT = 28

CHARGER_MIN_POWER = 6.0
CHARGER_MAX_POWER = 12.0
