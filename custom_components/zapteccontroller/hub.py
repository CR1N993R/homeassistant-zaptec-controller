from dataclasses import dataclass
import json
import logging
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

BASE_URL = "http://{host}"
OAUTH_ENDPOINT = "/oauth/token"
CHARGERS_ENDPOINT = "/api/chargers"
INSTALLATION_CHARGERS_ENDPOINT = CHARGERS_ENDPOINT + "?InstallationId={installation_id}"
CHARGER_STATE_ENDPOINT = "/api/chargers/{charger_id}/state"
CHARGER_UPDATE_ENDPOINT = "/api/chargers/{charger_id}/update"

# Observation State IDs
STATE_ID_TOTAL_CHARGE_POWER = 513
STATE_ID_SIGNED_METER_VALUE = 554
STATE_ID_CHARGER_OPERATION_MODE = 710


@dataclass
class ZaptecCharger:
    """Zaptec Charger."""

    id: str
    name: str
    device_id: str


@dataclass
class ZaptecChargerStates:
    """Zaptec Charger States."""

    signed_meter_value: str | None = None
    total_charge_power: float | None = None
    charger_operation_mode: int | None = None
    meter_reading: float | None = None
    meter_unit: str | None = None


class ZaptecHub:
    """Zaptec Hub."""

    def __init__(
        self, username: str, password: str, host: str, session: aiohttp.ClientSession
    ):
        self._access_token = None
        self.username = username
        self.password = password
        self._host = host
        self._session = session

    async def authenticate(self):
        """Authenticate with the Zaptec API using provided credentials."""
        data = await self.__make_request(
            "POST",
            OAUTH_ENDPOINT,
            data={
                "grant_type": "password",
                "username": self.username,
                "password": self.password,
            },
        )
        self._access_token = data["access_token"]

    async def get_chargers(self, installation_id: str) -> list[ZaptecCharger]:
        """Get a list of chargers from the hub."""
        url = INSTALLATION_CHARGERS_ENDPOINT.format(installation_id=installation_id)
        result = await self.__make_authenticated_request("GET", url)
        if result and "Data" in result:
            return [
                ZaptecCharger(
                    id=charger["Id"],
                    name=charger["Name"],
                    device_id=charger["DeviceId"],
                )
                for charger in result["Data"]
            ]
        return []

    async def get_charger_state(self, charger_id: str) -> dict[int, str]:
        """Get the state of a charger from the hub."""
        url = CHARGER_STATE_ENDPOINT.format(charger_id=charger_id)
        result = await self.__make_authenticated_request("GET", url)
        if result:
            return {
                state["StateId"]: state.get("ValueAsString")
                for state in result
                if "StateId" in state
            }
        return {}

    async def get_charger_observations(self, charger_id: str) -> ZaptecChargerStates:
        """Get specific charger observations."""
        states = await self.get_charger_state(charger_id)

        signed_meter_value = states.get(STATE_ID_SIGNED_METER_VALUE)

        total_charge_power_str = states.get(STATE_ID_TOTAL_CHARGE_POWER)
        total_charge_power = (
            float(total_charge_power_str)
            if total_charge_power_str is not None
            else None
        )

        charger_op_mode_str = states.get(STATE_ID_CHARGER_OPERATION_MODE)
        charger_op_mode = (
            int(charger_op_mode_str) if charger_op_mode_str is not None else None
        )

        meter_reading = None
        meter_unit = None

        if signed_meter_value and signed_meter_value.startswith("OCMF|"):
            try:
                # OCMF format: OCMF|<json_data>|<signature>
                parts = signed_meter_value.split("|")
                if len(parts) >= 2:
                    data = json.loads(parts[1])
                    if "RD" in data and len(data["RD"]) > 0:
                        reading = data["RD"][0]
                        meter_reading = float(reading.get("RV"))
                        meter_unit = reading.get("RU")
            except (json.JSONDecodeError, ValueError, KeyError, IndexError) as ex:
                _LOGGER.warning("Failed to parse OCMF data: %s", ex)

        return ZaptecChargerStates(
            signed_meter_value=signed_meter_value,
            total_charge_power=total_charge_power,
            charger_operation_mode=charger_op_mode,
            meter_reading=meter_reading,
            meter_unit=meter_unit,
        )

    async def update_charger(self, charger_id: str, max_current: int) -> bool:
        """Update the charger's max current."""
        url = CHARGER_UPDATE_ENDPOINT.format(charger_id=charger_id)
        body = {"maxChargeCurrent": max_current, "maxChargePhases": 3}
        result = await self.__make_authenticated_request("POST", url, json=body)
        return result is not None

    async def __make_authenticated_request(
        self, method: str, endpoint: str, **kwargs
    ) -> Any:
        """Make an authenticated HTTP request to the hub and return the JSON response."""
        kwargs["headers"] = {"Authorization": f"Bearer {self._access_token}"}
        return await self.__make_request(method, endpoint, **kwargs)

    async def __make_request(self, method: str, endpoint: str, **kwargs) -> Any:
        """Make an HTTP request to the hub and return the JSON response."""
        url = BASE_URL.format(host=self._host) + endpoint
        try:
            async with self._session.request(method, url, **kwargs) as response:
                if response.status in (200, 302):
                    try:
                        return await response.json(content_type=None)
                    except (aiohttp.ContentTypeError, json.JSONDecodeError):
                        return {}
                error_text = await response.text()
                _LOGGER.error(
                    "HTTP %s Error for %s: %s", response.status, url, error_text
                )
        except aiohttp.ClientError as e:
            _LOGGER.error("Client error during request to %s: %s", url, e)
        except TimeoutError:
            _LOGGER.warning("Request to %s timed out", url)
        except Exception:
            _LOGGER.exception("Unexpected error during request to %s", url)
        return None
