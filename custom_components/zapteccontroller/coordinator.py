from __future__ import annotations

from datetime import datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .balancer import Balancer
from .const import DOMAIN
from .hub import ZaptecHub

_LOGGER = logging.getLogger(__name__)


class ZaptecCoordinator(DataUpdateCoordinator):
    """Zaptec Data Update Coordinator."""

    def __init__(
        self,
        hass: HomeAssistant,
        hub: ZaptecHub,
        installation_id: str,
        entry: ConfigEntry,
    ) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=10),
        )
        self.hub = hub
        self.installation_id = installation_id
        self.last_auth: datetime | None = None
        self.chargers: list = []
        self.last_chargers_update: datetime | None = None
        self.limits: dict[str, float] = {}

        self.balancer: Balancer = Balancer(self)

    async def _async_update_data(self):
        """Update data via library."""
        try:
            # Re-authenticate every 6 hours
            now = dt_util.utcnow()
            if self.last_auth is None or (now - self.last_auth) > timedelta(hours=6):
                _LOGGER.debug("Authenticating with Zaptec API")
                await self.hub.authenticate()
                self.last_auth = now

            # Refresh chargers every 10 minutes
            if self.last_chargers_update is None or (
                now - self.last_chargers_update
            ) > timedelta(minutes=10):
                _LOGGER.debug("Refreshing Zaptec chargers list")
                self.chargers = await self.hub.get_chargers(self.installation_id)
                self.last_chargers_update = now

            data = {}
            for charger in self.chargers:
                states = await self.hub.get_charger_observations(charger.id)
                data[charger.id] = {
                    "charger": charger,
                    "states": states,
                }
            self.balancer.update_eco_power()
            await self.balancer.balance_load(data)
            return data
        except Exception as e:
            raise UpdateFailed(f"Error communicating with API: {e}") from e
