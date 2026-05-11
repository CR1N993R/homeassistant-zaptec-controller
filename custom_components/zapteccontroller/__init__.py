"""The Zaptec Controller integration."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_INSTALLATION_ID, DOMAIN
from .coordinator import ZaptecCoordinator
from .hub import ZaptecHub

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.SELECT, Platform.NUMBER]


@dataclass
class ZaptecControllerData:
    """Data for the Zaptec Controller integration."""

    coordinator: ZaptecCoordinator


type ZaptecConfigEntry = ConfigEntry[ZaptecControllerData]


async def async_setup_entry(hass: HomeAssistant, entry: ZaptecConfigEntry) -> bool:
    """Set up Zaptec Controller from a config entry."""
    hub = ZaptecHub(
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
        host=entry.data[CONF_HOST],
        session=async_get_clientsession(hass),
    )

    coordinator = ZaptecCoordinator(
        hass,
        hub,
        entry.data[CONF_INSTALLATION_ID],
        entry,
    )

    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as ex:
        raise ConfigEntryNotReady(
            f"Failed to initialize Zaptec Controller: {ex}"
        ) from ex

    entry.runtime_data = ZaptecControllerData(coordinator=coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZaptecConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
