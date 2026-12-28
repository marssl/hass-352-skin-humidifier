"""Read 352 Skin device status through the upstream HTTPS endpoint."""

import math
import re
from dataclasses import dataclass
from urllib.parse import quote

from aiohttp import ClientError, ClientSession, ClientTimeout, ContentTypeError

from .const import MODE_BY_VALUE

DEVICE_INFO_URL = "https://app.352air.com/api/device/info/"
REQUEST_TIMEOUT = ClientTimeout(total=10)


class CloudError(Exception):
    """A cloud failure with a message safe for HA logging."""


class AuthenticationError(CloudError):
    """The cloud rejected the supplied authorization."""


class DeviceNotFound(CloudError):
    """The configured device could not be found."""


class UnexpectedResponse(CloudError):
    """The response did not contain identifiable Skin humidifier data."""


class ConnectionError(CloudError):
    """The cloud request could not be completed."""


def valid_device_id(device_id: str) -> bool:
    """Accept an opaque identifier that can be used as one URL path segment."""
    return re.fullmatch(
        r"[A-Za-z0-9._:-]{1,256}", device_id
    ) is not None and device_id not in {".", ".."}


def valid_token(token: str) -> bool:
    """Require a single nonempty HTTP authorization token."""
    return re.fullmatch(r"[!-~]{1,4096}", token) is not None


@dataclass(frozen=True)
class DeviceStatus:
    """Readings confirmed by the most recent device response."""

    power: bool
    current_humidity: float | None
    target_humidity: float | None
    temperature: float | None
    mode: str | None


def _number(properties: dict, key: str) -> float | None:
    """Return a finite reading or None if the reading cannot be used."""
    prop = properties.get(key)
    value = prop.get("value") if isinstance(prop, dict) else None
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _humidity(properties: dict, key: str) -> float | None:
    """Reject humidity readings outside the physical percentage range."""
    number = _number(properties, key)
    return number if number is not None and 0 <= number <= 100 else None


def _parse_status(payload: object) -> DeviceStatus:
    """Read the documented shape without inventing missing measurements."""
    data = payload.get("data") if isinstance(payload, dict) else None
    properties = data.get("property") if isinstance(data, dict) else None
    if not isinstance(properties, dict) or "targetHumidity" not in properties:
        raise UnexpectedResponse("352 response has no Skin humidifier properties")

    power = properties.get("PowerSwitch")
    value = power.get("value") if isinstance(power, dict) else None
    if value not in (0, 1, "0", "1"):
        raise UnexpectedResponse("352 response has no valid power reading")

    return DeviceStatus(
        power=value in (1, "1"),
        current_humidity=_humidity(properties, "RelativeHumidity"),
        target_humidity=_humidity(properties, "targetHumidity"),
        temperature=_number(properties, "CurrentTemperature"),
        mode=MODE_BY_VALUE.get(_number(properties, "WorkMode")),
    )


class SkinCloudClient:
    """Use an existing HA HTTP session with its standard TLS verification."""

    def __init__(self, session: ClientSession, device_id: str, token: str) -> None:
        self._session = session
        self._url = DEVICE_INFO_URL + quote(device_id, safe="")
        self._token = token

    async def async_get_status(self) -> DeviceStatus:
        """Fetch fresh device data without logging raw cloud payloads."""
        try:
            async with self._session.get(
                self._url,
                headers={"Authorization": f"Token {self._token}"},
                timeout=REQUEST_TIMEOUT,
                allow_redirects=False,
            ) as response:
                if response.status in (401, 403):
                    raise AuthenticationError("352 cloud rejected the token or access")
                if response.status == 404:
                    raise DeviceNotFound("352 device was not found")
                if response.status != 200:
                    raise ConnectionError(f"352 cloud returned HTTP {response.status}")
                payload = await response.json()
        except (ContentTypeError, ValueError):
            raise UnexpectedResponse(
                "352 cloud returned an unreadable response"
            ) from None
        except (ClientError, TimeoutError):
            raise ConnectionError("Unable to reach the 352 cloud") from None
        return _parse_status(payload)
