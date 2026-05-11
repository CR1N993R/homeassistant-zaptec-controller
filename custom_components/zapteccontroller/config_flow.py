"""Config flow for Zaptec Controller integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_BATTERY_CONSUMPTION_ENTITY,
    CONF_BATTERY_SOC_ENTITY,
    CONF_CHARGER_CONSUMPTION_ENTITY,
    CONF_GRID_CONSUMPTION_ENTITY,
    CONF_HOST,
    CONF_INSTALLATION_ID,
    DOMAIN,
)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): TextSelector(),
        vol.Required(CONF_USERNAME): TextSelector(),
        vol.Required(CONF_PASSWORD): TextSelector(
            config=TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
        vol.Required(CONF_INSTALLATION_ID): TextSelector(),
        vol.Required(CONF_GRID_CONSUMPTION_ENTITY): EntitySelector(
            EntitySelectorConfig()
        ),
        vol.Optional(CONF_BATTERY_CONSUMPTION_ENTITY): EntitySelector(
            EntitySelectorConfig()
        ),
        vol.Optional(CONF_BATTERY_SOC_ENTITY): EntitySelector(EntitySelectorConfig()),
        vol.Required(CONF_CHARGER_CONSUMPTION_ENTITY): EntitySelector(
            EntitySelectorConfig()
        ),
    }
)


class ZaptecControllerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Zaptec Controller."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        errors: dict[str, str] = {}
        if user_input is not None:
            return self.async_create_entry(title="Zaptec Controller", data=user_input)

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )
