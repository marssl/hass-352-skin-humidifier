"""352Life and Feiyan cloud client for the H70 humidifier."""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import formatdate
from gzip import decompress as gzip_decompress
from hashlib import md5, sha1, sha256
import hmac
import json
import re
from time import monotonic, time
from typing import Any
from urllib.parse import quote
from uuid import uuid4

import aiohttp

BRAND_HOST = "https://app.352air.com"
BRAND_LOGIN_PATH = "/api/v1/enduser/login"
BRAND_LOGIN = f"{BRAND_HOST}{BRAND_LOGIN_PATH}"
ACCOUNT_HOST = "https://living-account.cn-shanghai.aliyuncs.com"
LINK_HOST = "https://api.link.aliyun.com"
OA_LOGIN_PATH = "/api/prd/loginbyoauth.json"
API_VERSION = "1.0.2"
SESSION_API_VERSION = "1.0.4"
AREA = "86"
COUNTRY = "CN"

# Application identity used by the official 352Life client and public HA adapters.
APP_ID_352 = "8d5018f2bc0f11ea8e6388e9fe5ac5b6"
ALI_APP_KEY = "27554844"
ALI_APP_SECRET = "b66d2c9767cd15a7c5a088341055d134"

JSON_ACCEPT = "application/json; charset=utf-8"
BRAND_CONTENT_TYPE = "application/json; charset=UTF-8"
GATEWAY_CONTENT_TYPE = "application/octet-stream; charset=utf-8"
OA_CONTENT_TYPE = "application/x-www-form-urlencoded; charset=utf-8"
SIGNED_CA_HEADERS = ("x-ca-nonce", "x-ca-timestamp", "x-ca-key", "x-ca-signature-method")
SESSION_EXPIRED_CODES = {401, 2001, 2002, 2459, 26101, 26102}
H70_NAME = re.compile(r"H70", re.IGNORECASE)


class CloudError(Exception):
    """Cloud operation failed. Error text must contain no request or response data."""


class InvalidAuth(CloudError):
    """The account credentials were rejected."""


class AccessDenied(CloudError):
    """The service refused this application or operation."""


class SessionExpired(CloudError):
    """The Feiyan IoT session is no longer valid."""


@dataclass(frozen=True, repr=False)
class BrandGrant:
    """The five fields returned by the brand-account login."""

    access_token: str
    air_token: str
    expires_at: str | int | float
    expires_in: int
    refresh_token: str


@dataclass(frozen=True, repr=False)
class Device:
    """A bound H70 humidifier."""

    iot_id: str
    model: str
    online: bool

    @property
    def registry_id(self) -> str:
        return sha256(self.iot_id.encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class IoTGrant:
    """Device API session and its expiry on the monotonic clock."""

    token: str
    renew_at: float


def new_session() -> aiohttp.ClientSession:
    """Create a dedicated TLS session with a bounded timeout."""
    return aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=15), cookie_jar=aiohttp.DummyCookieJar()
    )


def valid_account(account: str) -> bool:
    """Accept the brand's mainland China account format."""
    return re.fullmatch(r"[0-9]{11}", account) is not None


def brand_sign(path: str, timestamp: str) -> str:
    """Return the 352Life request signature for one path and timestamp."""
    return md5(f"{APP_ID_352}{path}{timestamp}".encode()).hexdigest()


def brand_headers(path: str, token: str = "") -> dict[str, str]:
    """Build the signed 352Life headers used by the official app."""
    timestamp = str(int(time()))
    return {
        "authorization": f"Token {token}",
        "ts": timestamp,
        "sign": brand_sign(path, timestamp),
        "content-type": BRAND_CONTENT_TYPE,
        "accept-encoding": "gzip",
    }


def login_reason() -> str:
    """Return client metadata matching the official login reason shape."""
    return json.dumps(
        {
            "devices": "[]",
            "logVersion": "1.2",
            "logout": [],
            "pages": "[]",
            "platform": "HomeAssistant",
            "version": "0.2.0",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )


def _ca_signature(string_to_sign: str) -> str:
    digest = hmac.new(ALI_APP_SECRET.encode(), string_to_sign.encode(), sha1).digest()
    return base64.b64encode(digest).decode()


def gateway_headers(
    path_and_query: str,
    body: bytes,
    *,
    content_type: str = GATEWAY_CONTENT_TYPE,
    date_header: str | None = None,
    nonce: str | None = None,
    timestamp: str | None = None,
) -> dict[str, str]:
    """Sign one Feiyan gateway request the same way the official app does."""
    moment = datetime.now(UTC)
    date_header = date_header or formatdate(moment.timestamp(), usegmt=True)
    nonce = nonce or str(uuid4())
    timestamp = timestamp or str(int(moment.timestamp() * 1000))
    content_md5 = base64.b64encode(md5(body).digest()).decode() if body else ""
    signed = {
        "x-ca-key": ALI_APP_KEY,
        "x-ca-nonce": nonce,
        "x-ca-signature-method": "HmacSHA1",
        "x-ca-timestamp": timestamp,
    }
    canonical = "".join(f"{key}:{signed[key]}\n" for key in sorted(signed))
    signature = _ca_signature(
        f"POST\n{JSON_ACCEPT}\n{content_md5}\n{content_type}\n{date_header}\n{canonical}{path_and_query}"
    )
    headers = {
        "date": date_header,
        "x-ca-signature": signature,
        "x-ca-nonce": nonce,
        "x-ca-key": ALI_APP_KEY,
        "ca_version": "1",
        "accept": JSON_ACCEPT,
        "x-ca-timestamp": timestamp,
        "x-ca-signature-headers": ",".join(SIGNED_CA_HEADERS),
        "x-ca-signature-method": "HmacSHA1",
        "user-agent": "ALIYUN-ANDROID-DEMO",
        "content-type": content_type,
        "accept-encoding": "gzip",
    }
    if content_md5:
        headers["content-md5"] = content_md5
    return headers


def oa_headers(
    decoded_query: str,
    *,
    date_header: str | None = None,
    nonce: str | None = None,
    timestamp: str | None = None,
) -> dict[str, str]:
    """Sign the OpenAccount login form, including the decoded query string."""
    return gateway_headers(
        f"{OA_LOGIN_PATH}?loginByOauthRequest={decoded_query}",
        b"",
        content_type=OA_CONTENT_TYPE,
        date_header=date_header,
        nonce=nonce,
        timestamp=timestamp,
    )


def _decode_body(raw: bytes) -> Any:
    if raw[:2] == b"\x1f\x8b":
        raw = gzip_decompress(raw)
    try:
        return json.loads(raw.decode())
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise CloudError("Invalid cloud response") from None


async def _read_json(response: aiohttp.ClientResponse) -> Any:
    return _decode_body(await response.read())


def _raise_http(status: int, refused: str, failed: str) -> None:
    if status in (401, 403):
        raise AccessDenied(refused)
    if status != 200:
        raise CloudError(failed)


def is_h70_binding(item: Mapping[str, Any]) -> bool:
    """Match the captured H70 humidifier binding."""
    category = str(item.get("categoryKey") or "")
    names = " ".join(
        str(item.get(key) or "")
        for key in ("productName", "productModel", "categoryName", "name")
    )
    return category.lower() == "humidifier" and H70_NAME.search(names) is not None


def binding_online(item: Mapping[str, Any]) -> bool:
    """Treat the captured online status value as available."""
    return item.get("status") in (1, "1", True)


async def brand_login(
    session: aiohttp.ClientSession, account: str, password: str
) -> BrandGrant:
    """Log in with area, reason and the official 352Life signature headers."""
    if not valid_account(account) or not password:
        raise InvalidAuth("Invalid 352Life login input")

    body = {
        "account": account,
        "area": AREA,
        "password": password,
        "reason": login_reason(),
    }
    payload = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
    async with session.post(
        BRAND_LOGIN,
        data=payload,
        headers=brand_headers(BRAND_LOGIN_PATH),
        allow_redirects=False,
    ) as response:
        _raise_http(response.status, "352Life refused the login request", "352Life login HTTP failure")
        result = await _read_json(response)

    if not isinstance(result, dict):
        raise CloudError("Invalid 352Life response")
    if result.get("code") in (10003, "10003"):
        raise InvalidAuth("352Life reported invalid credentials")
    if result.get("code") not in (0, "0") or result.get("code") is False:
        raise CloudError("352Life login failed")
    data = result.get("data")
    if not isinstance(data, dict):
        raise CloudError("Invalid 352Life login grant")
    tokens = ("access_token", "air_token", "refresh_token")
    if any(not isinstance(data.get(key), str) or not data[key] for key in tokens):
        raise CloudError("Incomplete 352Life login grant")
    try:
        lifetime = int(data["expires_in"])
        expiry = data["expires_at"]
    except (TypeError, ValueError, KeyError):
        raise CloudError("Invalid 352Life login expiry") from None
    if lifetime <= 0 or not isinstance(expiry, (int, float, str)) or not expiry:
        raise CloudError("Invalid 352Life login expiry")
    return BrandGrant(data["access_token"], data["air_token"], expiry, lifetime, data["refresh_token"])


@dataclass(eq=False, repr=False)
class CloudClient:
    """Serialize authentication and reuse sessions across device operations."""

    session: aiohttp.ClientSession
    account: str
    password: str
    grant: IoTGrant | None = None
    access_token: str = ""
    _auth_lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False)
    _retry_after: float = field(default=0, init=False)
    _last_failure: type[CloudError] = field(default=CloudError, init=False)

    async def _link(
        self, path: str, params: Mapping[str, Any], api_ver: str, iot_token: str | None = None
    ) -> dict[str, Any]:
        request_id = str(uuid4())
        envelope: dict[str, Any] = {
            "a": request_id,
            "b": "1.0",
            "c": {"apiVer": api_ver, "language": "zh-CN"},
            "d": dict(params),
            "id": request_id,
            "params": {"$ref": "$.d"},
            "request": {"$ref": "$.c"},
            "version": "1.0",
        }
        if iot_token:
            envelope["c"]["iotToken"] = iot_token
        body = json.dumps(envelope, ensure_ascii=False, separators=(",", ":")).encode()
        query = f"x-ca-request-id={request_id}"
        url = f"{LINK_HOST}{path}?{query}"
        async with self.session.post(
            url,
            data=body,
            headers=gateway_headers(f"{path}?{query}", body),
            allow_redirects=False,
        ) as response:
            _raise_http(response.status, "Feiyan refused the request", "Feiyan HTTP failure")
            result = await _read_json(response)
        if not isinstance(result, dict):
            raise CloudError("Invalid Feiyan response")
        code = result.get("code")
        if code in SESSION_EXPIRED_CODES or str(code) in {str(item) for item in SESSION_EXPIRED_CODES}:
            raise SessionExpired("Feiyan session expired")
        if code not in (200, "200"):
            raise CloudError("Feiyan request failed")
        return result

    async def _loginbyoauth(self, access_token: str) -> str:
        payload = {
            "country": COUNTRY,
            "authCode": access_token,
            "oauthPlateform": 23,
            "oauthAppKey": ALI_APP_KEY,
            "riskControlInfo": {
                "appVersion": "1080003",
                "USE_OA_PWD_ENCRYPT": "true",
                "utdid": "ffffffffffffffffffffffff",
                "netType": "wifi",
                "umidToken": "",
                "locale": "zh_CN",
                "appVersionName": "1.8.3",
                "deviceId": str(uuid4()),
                "routerMac": "02:00:00:00:00:00",
                "platformVersion": "33",
                "appAuthToken": "",
                "appID": "com.mxchip.project352",
                "signType": "RSA",
                "sdkVersion": "3.4.2",
                "model": "HomeAssistant",
                "USE_H5_NC": "true",
                "platformName": "android",
                "brand": "HomeAssistant",
                "yunOSId": "",
            },
        }
        decoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        body = f"loginByOauthRequest={quote(decoded, safe='')}".encode()
        async with self.session.post(
            f"{ACCOUNT_HOST}{OA_LOGIN_PATH}",
            data=body,
            headers=oa_headers(decoded),
            allow_redirects=False,
        ) as response:
            _raise_http(response.status, "Feiyan refused the login request", "Feiyan login HTTP failure")
            result = await _read_json(response)
        try:
            sid = result["data"]["data"]["loginSuccessResult"]["sid"]
        except (KeyError, TypeError):
            raise CloudError("Feiyan auth code unavailable") from None
        if not isinstance(sid, str) or not sid:
            raise CloudError("Feiyan auth code unavailable")
        return sid

    async def _authenticate(self) -> IoTGrant:
        brand = await brand_login(self.session, self.account, self.password)
        self.access_token = brand.access_token
        await self._link(
            "/living/account/region/get",
            {"authCode": brand.access_token, "type": "THIRD_AUTHCODE", "countryCode": COUNTRY},
            API_VERSION,
        )
        sid = await self._loginbyoauth(brand.access_token)
        result = await self._link(
            "/account/createSessionByAuthCode",
            {"request": {"authCode": sid, "accountType": "OA_SESSION", "appKey": ALI_APP_KEY}},
            SESSION_API_VERSION,
        )
        data = result.get("data")
        if not isinstance(data, dict):
            raise CloudError("Invalid Feiyan session")
        token = data.get("iotToken")
        try:
            lifetime = int(data.get("iotTokenExpire") or 0)
        except (TypeError, ValueError):
            raise CloudError("Invalid Feiyan session") from None
        if not isinstance(token, str) or not token or lifetime <= 0:
            raise CloudError("Invalid Feiyan session")
        return IoTGrant(token, monotonic() + lifetime - min(60, lifetime / 10))

    async def _session_grant(self) -> IoTGrant:
        async with self._auth_lock:
            if self.grant is not None and monotonic() < self.grant.renew_at:
                return self.grant
            if monotonic() < self._retry_after:
                raise self._last_failure("Cloud authentication failed")
            try:
                self.grant = await self._authenticate()
            except (CloudError, aiohttp.ClientError, TimeoutError) as err:
                self._last_failure = type(err) if isinstance(err, CloudError) else CloudError
                self._retry_after = monotonic() + 5
                raise self._last_failure("Cloud authentication failed") from None
            return self.grant

    async def _request(self, call, *, write: bool = False):
        grant = await self._session_grant()
        try:
            return await call(grant.token)
        except SessionExpired:
            if self.grant is grant:
                self.grant = None
            if write:
                raise CloudError("Feiyan session expired during the write") from None
        except (aiohttp.ClientError, TimeoutError):
            raise CloudError("Feiyan request failed") from None
        grant = await self._session_grant()
        try:
            return await call(grant.token)
        except SessionExpired:
            if self.grant is grant:
                self.grant = None
            raise CloudError("Feiyan session rejected after renewal") from None
        except (aiohttp.ClientError, TimeoutError):
            raise CloudError("Feiyan request failed after renewal") from None

    async def devices(self) -> list[Device]:
        async def load(token: str) -> list[Device]:
            found: list[Device] = []
            page = 1
            while page <= 10:
                result = await self._link(
                    "/uc/listBindingByAccount",
                    {"pageNo": page, "pageSize": 50},
                    API_VERSION,
                    token,
                )
                data = result.get("data")
                records = data.get("data") if isinstance(data, dict) else None
                if not isinstance(records, list):
                    raise CloudError("Invalid Feiyan binding list")
                for item in records:
                    if not isinstance(item, dict) or not is_h70_binding(item):
                        continue
                    iot_id = item.get("iotId")
                    if not isinstance(iot_id, str) or not iot_id:
                        continue
                    model = str(item.get("productName") or item.get("productModel") or "H70")
                    found.append(Device(iot_id, model, binding_online(item)))
                total = data.get("total") if isinstance(data, dict) else None
                if not records or (isinstance(total, int) and page * 50 >= total) or len(records) < 50:
                    break
                page += 1
            return found

        return await self._request(load)

    async def read(self, device: Device) -> Mapping[str, Any]:
        async def load(token: str) -> Mapping[str, Any]:
            result = await self._link(
                "/thing/properties/get", {"iotId": device.iot_id}, API_VERSION, token
            )
            data = result.get("data")
            if not isinstance(data, dict):
                raise CloudError("Invalid H70 property snapshot")
            return data

        return await self._request(load)

    async def write(self, device: Device, items: Mapping[str, int]) -> None:
        async def send(token: str) -> None:
            await self._link(
                "/thing/properties/set",
                {"iotId": device.iot_id, "items": dict(items)},
                API_VERSION,
                token,
            )

        await self._request(send, write=True)
