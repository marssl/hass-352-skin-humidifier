"""Offline API, config-flow and real Home Assistant Core load checks."""

import asyncio
from contextlib import asynccontextmanager
from importlib import import_module
from importlib.metadata import version
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from homeassistant import loader
from homeassistant.bootstrap import async_from_config_dict
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry, entity_registry, translation
import aiohttp

api = import_module("custom_components.352_skin_humidifier.api")
const = import_module("custom_components.352_skin_humidifier.const")
coordinator = import_module("custom_components.352_skin_humidifier.coordinator")

SYNTHETIC_LOGIN = {const.CONF_PHONE_NUMBER: "0" * 11, "password": "fixture-only"}
SYNTHETIC_ID = "fixture-iot-id"
SYNTHETIC_GRANT = {
    "access_token": "fixture-access-token-value-0000000000000001",
    "air_token": "fixture-air-token-000000000001",
    "expires_at": 6_000_000,
    "expires_in": 5_184_000,
    "refresh_token": "fixture-refresh-token-value-000000000001",
}
DIGITAL = {
    "PowerSwitch": "0",
    "ScreenSwitch": "0",
    "ChildLockSwitch": 0,
    "AirDringMode": 0,
    "StandbySensorSwitch": 0,
    "WaterShortage": "0",
    "FilterFakeError_1": "1",
}
MEASUREMENTS = {
    "CurrentTemperature": 23.4,
    "RelativeHumidity": 47.2,
    "SetHumidity": 55.5,
    "WindSpeed": 12,
    "WorkMode": 2,
    "WiFI_RSSI": -60,
    "FilterLifeTimeDays_1": 25,
    "FilterLifeTimePercent_1": 75,
    "FilterLifeTimeTotal_1": 90,
    "TotalHumidification": 19.2,
    "DeviceUsedTime": 600,
    "HardwareFirmwareVersion": "fixture-version",
}


class FakeResponse:
    def __init__(self, status, payload):
        self.status = status
        self._payload = payload if isinstance(payload, (bytes, bytearray)) else json.dumps(payload).encode()

    async def read(self):
        return self._payload

    async def json(self):
        return json.loads(self._payload)


class FakeCloud:
    """In-memory 352Life and Feiyan endpoints for offline tests."""

    def __init__(self):
        self.properties_data = DIGITAL | MEASUREMENTS
        self.events = []
        self.writes = []
        self.online = True
        self.apply_writes = True
        self.read_error = False
        self.expired_token = None
        self.session_count = 0
        self.write_expired = False
        self.bindings_error = None
        self.brand_status = 200
        self.brand_response = {"code": 0, "data": SYNTHETIC_GRANT}
        self.posts = []
        self.login_bodies = []

    def _headers(self, kwargs):
        return {key.lower(): value for key, value in (kwargs.get("headers") or {}).items()}

    def _body_bytes(self, kwargs):
        data = kwargs.get("data")
        if data is None and "json" in kwargs:
            return json.dumps(kwargs["json"]).encode()
        if isinstance(data, str):
            return data.encode()
        return data or b""

    async def handle(self, url, **kwargs):
        self.posts.append((url, kwargs))
        parsed = urlparse(url)
        path = parsed.path
        headers = self._headers(kwargs)
        body = self._body_bytes(kwargs)

        if parsed.netloc == "app.352air.com" and path == api.BRAND_LOGIN_PATH:
            payload = json.loads(body)
            self.login_bodies.append(payload)
            self.events.append(("login", payload.get("area"), "reason" in payload))
            if headers.get("sign") != api.brand_sign(path, headers.get("ts", "")):
                return FakeResponse(200, {"code": 10003})
            return FakeResponse(self.brand_status, self.brand_response)

        if parsed.netloc == "living-account.cn-shanghai.aliyuncs.com" and path == api.OA_LOGIN_PATH:
            form = parse_qs(body.decode())
            request = json.loads(form["loginByOauthRequest"][0])
            self.events.append(("loginbyoauth", request.get("authCode") == SYNTHETIC_GRANT["access_token"]))
            return FakeResponse(200, {
                "data": {"data": {"loginSuccessResult": {"sid": "fixture-oa-session-id-000001"}}}
            })

        envelope = json.loads(body)
        api_ver = envelope["c"]["apiVer"]
        params = envelope["d"]
        token = envelope["c"].get("iotToken")
        self.events.append((path, api_ver, params if path != "/thing/properties/get" else {"iotId": params.get("iotId")}))

        if path == "/living/account/region/get":
            return FakeResponse(200, {"code": 200, "data": {"regionId": "cn-shanghai"}})
        if path == "/account/createSessionByAuthCode":
            self.session_count += 1
            return FakeResponse(200, {
                "code": 200,
                "data": {
                    "iotToken": f"fixture-session-{self.session_count}",
                    "iotTokenExpire": 3600,
                    "refreshToken": "fixture-iot-refresh",
                    "refreshTokenExpire": 720000,
                    "identityId": "fixture-identity",
                },
            })
        if token == self.expired_token:
            return FakeResponse(200, {"code": 26101, "message": "session expired"})
        if path == "/uc/listBindingByAccount":
            if self.bindings_error:
                raise self.bindings_error
            return FakeResponse(200, {
                "code": 200,
                "data": {
                    "total": 2,
                    "pageNo": 1,
                    "pageSize": 50,
                    "data": [
                        {
                            "iotId": SYNTHETIC_ID,
                            "categoryKey": "Humidifier",
                            "productName": "352@H70@加湿器",
                            "productModel": "@加湿器",
                            "status": 1 if self.online else 0,
                        },
                        {
                            "iotId": "fixture-other",
                            "categoryKey": "AirPurifier",
                            "productName": "X89C",
                            "status": 1,
                        },
                    ],
                },
            })
        if path == "/thing/properties/set":
            self.writes.append(params["items"])
            if self.write_expired:
                return FakeResponse(200, {"code": 26101})
            if self.apply_writes:
                self.properties_data.update(params["items"])
            return FakeResponse(200, {"code": 200, "data": ""})
        if path == "/thing/properties/get":
            if self.read_error:
                return FakeResponse(200, {"code": 500})
            return FakeResponse(200, {
                "code": 200,
                "data": {key: {"value": value, "time": 1} for key, value in self.properties_data.items()},
            })
        return FakeResponse(404, {"code": 404})


class OfflineCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        for target in (
            "aiohttp.ClientSession._request", "socket.socket.connect", "socket.socket.connect_ex", "socket.socket.bind"
        ):
            self.enterContext(patch(target, side_effect=AssertionError("Unexpected network access")))
        self.cloud = FakeCloud()
        self.enterContext(patch.object(aiohttp.ClientSession, "post", self.fake_post))

    @asynccontextmanager
    async def fake_post(self, url, **kwargs):
        yield await self.cloud.handle(str(url), **kwargs)

    def client(self, session):
        return api.CloudClient(session, *SYNTHETIC_LOGIN.values())


class CloudTests(OfflineCase):
    async def test_signed_login_and_feiyan_order(self):
        async with api.new_session() as session:
            client = self.client(session)
            devices = await client.devices()
            self.assertEqual(len(devices), 1)
            self.assertEqual((await client.read(devices[0]))["RelativeHumidity"]["value"], 47.2)
        login_url, login_kwargs = self.cloud.posts[0]
        self.assertEqual(login_url, api.BRAND_LOGIN)
        body = json.loads(login_kwargs["data"])
        self.assertEqual(body["account"], "0" * 11)
        self.assertEqual(body["area"], "86")
        self.assertEqual(body["password"], "fixture-only")
        reason = json.loads(body["reason"])
        self.assertEqual(reason["platform"], "HomeAssistant")
        self.assertEqual(reason["logVersion"], "1.2")
        headers = {key.lower(): value for key, value in login_kwargs["headers"].items()}
        self.assertTrue(headers["authorization"].startswith("Token "))
        self.assertEqual(headers["sign"], api.brand_sign(api.BRAND_LOGIN_PATH, headers["ts"]))
        self.assertFalse(login_kwargs.get("allow_redirects", True))
        paths = [urlparse(url).path for url, _ in self.cloud.posts]
        self.assertEqual(paths[:5], [
            "/api/v1/enduser/login",
            "/living/account/region/get",
            "/api/prd/loginbyoauth.json",
            "/account/createSessionByAuthCode",
            "/uc/listBindingByAccount",
        ])
        self.assertEqual(urlparse(self.cloud.posts[1][0]).netloc, "api.link.aliyun.com")
        session_body = json.loads(self.cloud.posts[3][1]["data"])
        self.assertEqual(session_body["c"]["apiVer"], "1.0.4")
        self.assertEqual(session_body["d"]["request"]["accountType"], "OA_SESSION")
        bind_body = json.loads(self.cloud.posts[4][1]["data"])
        self.assertEqual(bind_body["c"]["apiVer"], "1.0.2")
        self.assertIn("iotToken", bind_body["c"])

    async def test_invalid_login_input_fails_before_request(self):
        async with api.new_session() as session:
            with self.assertRaises(api.InvalidAuth):
                await api.CloudClient(session, "+86" + "0" * 11, "fixture-only").devices()
        self.assertEqual(self.cloud.posts, [])

    async def test_single_flight_initial_and_expired_session(self):
        async with api.new_session() as session:
            client = self.client(session)
            await asyncio.gather(*(client.devices() for _ in range(5)))
            self.assertEqual(self.cloud.session_count, 1)
            self.cloud.expired_token = client.grant.token
            await asyncio.gather(*(client.devices() for _ in range(5)))
            self.assertEqual(self.cloud.session_count, 2)
            client.grant = api.IoTGrant(client.grant.token, 0)
            await asyncio.gather(*(client.devices() for _ in range(5)))
            self.assertEqual(self.cloud.session_count, 3)
        self.assertEqual(len(self.cloud.login_bodies), 3)

    async def test_http_forbidden_shared_and_no_fallback(self):
        self.cloud.brand_status = 403
        async with api.new_session() as session:
            client = self.client(session)
            failures = await asyncio.gather(*(client.devices() for _ in range(5)), return_exceptions=True)
        self.assertTrue(all(isinstance(error, api.AccessDenied) for error in failures))
        self.assertEqual(len(self.cloud.login_bodies), 1)
        self.assertEqual(self.cloud.session_count, 0)

    async def test_runtime_forbidden_does_not_trigger_relogin(self):
        async with api.new_session() as session:
            client = self.client(session)
            await client.devices()
            self.cloud.bindings_error = api.AccessDenied()
            with self.assertRaises(api.AccessDenied):
                await client.devices()
        self.assertEqual(len(self.cloud.login_bodies), 1)

    async def test_business_invalid_password_and_incomplete_grant(self):
        async with api.new_session() as session:
            self.cloud.brand_response = {"code": 10003}
            with self.assertRaises(api.InvalidAuth):
                await self.client(session).devices()
            self.cloud.brand_response = {"code": 0, "data": {"expires_in": 5_184_000}}
            with self.assertRaises(api.CloudError):
                await self.client(session).devices()
        self.assertEqual(self.cloud.session_count, 0)

    async def test_expired_write_is_not_replayed(self):
        async with api.new_session() as session:
            client = self.client(session)
            device = (await client.devices())[0]
            self.cloud.write_expired = True
            with self.assertRaises(api.CloudError):
                await client.write(device, {"PowerSwitch": 1})
        self.assertEqual(self.cloud.writes, [{"PowerSwitch": 1}])
        self.assertEqual(self.cloud.session_count, 1)

    async def test_property_mapping_filters_and_converts(self):
        data = coordinator.snapshot({
            "PowerSwitch": {"value": "0"},
            "WaterShortage": "1",
            "SetHumidity": "56.5",
            "RelativeHumidity": "NaN",
            "FilterSN_1": "fixture-filter-serial",
            "ResearchAllProperty": 1,
            "SetResearchAll": 1,
            "ResearchWifiRssi": 1,
        })
        self.assertEqual(data, {"PowerSwitch": False, "WaterShortage": True, "SetHumidity": 56.5})
        with self.assertRaises(api.CloudError):
            coordinator.snapshot({"WaterShortage": "unknown"})

    async def test_gzip_login_response_and_h70_match(self):
        from gzip import compress
        self.assertTrue(api.is_h70_binding({
            "categoryKey": "Humidifier", "productName": "352@H70@加湿器"
        }))
        self.assertFalse(api.is_h70_binding({
            "categoryKey": "AirPurifier", "productName": "X89C"
        }))
        payload = compress(json.dumps({"code": 0, "data": SYNTHETIC_GRANT}).encode())
        self.assertEqual(api._decode_body(payload)["data"]["expires_in"], 5_184_000)


class HomeAssistantTests(OfflineCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.assertEqual(version("homeassistant"), "2026.12.2")
        for method in ("async_bind", "start"):
            self.enterContext(patch(f"homeassistant.components.http.server.HomeAssistantHTTP.{method}"))
        temp = self.enterContext(TemporaryDirectory(dir=Path.cwd()))
        Path(temp, "custom_components").symlink_to(Path.cwd() / "custom_components")
        self.hass = HomeAssistant(temp)
        loader.async_setup(self.hass)
        self.hass.config.skip_pip = True
        self.addAsyncCleanup(self.hass.async_stop, force=True)
        self.assertIs(await async_from_config_dict({const.DOMAIN: {}}, self.hass), self.hass)
        await self.hass.async_start()

    async def submit(self, credentials=SYNTHETIC_LOGIN):
        result = await self.hass.config_entries.flow.async_init(const.DOMAIN, context={"source": "user"})
        self.assertEqual(result["type"], "form")
        self.assertEqual(set(result["data_schema"](SYNTHETIC_LOGIN)), set(SYNTHETIC_LOGIN))
        return await self.hass.config_entries.flow.async_configure(result["flow_id"], credentials)

    async def test_flow_rejects_malformed_phone(self):
        result = await self.submit(SYNTHETIC_LOGIN | {const.CONF_PHONE_NUMBER: "+86" + "0" * 11})
        self.assertEqual(result["errors"], {"base": "invalid_auth"})
        self.assertEqual(self.cloud.posts, [])

    async def test_flow_reports_business_auth_and_http_refusal(self):
        self.cloud.brand_response = {"code": 10003}
        result = await self.submit()
        self.assertEqual(result["errors"], {"base": "invalid_auth"})
        self.cloud.brand_status = 403
        self.cloud.brand_response = {"code": 0, "data": SYNTHETIC_GRANT}
        result = await self.hass.config_entries.flow.async_configure(result["flow_id"], SYNTHETIC_LOGIN)
        self.assertEqual(result["errors"], {"base": "access_denied"})
        self.assertEqual(self.hass.config_entries.async_entries(const.DOMAIN), [])

    async def load_entry(self):
        created = await self.submit()
        self.assertEqual(created["type"], "create_entry")
        entry = created["result"]
        await self.hass.async_block_till_done()
        self.assertEqual(entry.state, ConfigEntryState.LOADED)

        async def unload():
            if entry.state is ConfigEntryState.LOADED:
                await self.hass.config_entries.async_unload(entry.entry_id)

        self.addAsyncCleanup(unload)
        return entry

    async def test_core_load_mapping_writes_readback_and_unload(self):
        entry = await self.load_entry()
        self.assertEqual(entry.title, const.TITLE)
        self.assertEqual(len(self.cloud.login_bodies), 1)
        self.assertEqual((await self.submit())["reason"], "already_configured")

        entities = entity_registry.async_entries_for_config_entry(
            entity_registry.async_get(self.hass), entry.entry_id
        )
        entity_ids = {item.unique_id.split("_", 1)[1]: item.entity_id for item in entities}
        self.assertEqual(set(entity_ids), (DIGITAL.keys() | MEASUREMENTS.keys()) - {
            "SetHumidity", "WorkMode"
        })
        device, = device_registry.async_entries_for_config_entry(
            device_registry.async_get(self.hass), entry.entry_id
        )
        self.assertEqual(device.connections, set())
        self.assertIsNone(device.hw_version)
        self.assertNotIn(SYNTHETIC_ID, str(device.identifiers))

        def state(prop):
            return self.hass.states.get(entity_ids[prop])

        async def service(domain, command, prop, **kwargs):
            await self.hass.services.async_call(
                domain, command, {"entity_id": entity_ids[prop], **kwargs}, blocking=True
            )

        humidifier = state("PowerSwitch")
        self.assertEqual(humidifier.state, "off")
        self.assertEqual(humidifier.attributes["humidity"], 55.5)
        self.assertEqual(humidifier.attributes["current_humidity"], 47.2)
        self.assertEqual(humidifier.attributes["mode"], "comfort")
        self.assertEqual(humidifier.attributes["min_humidity"], 30)
        self.assertEqual(humidifier.attributes["max_humidity"], 85)
        self.assertEqual(state("WaterShortage").state, "off")
        self.assertEqual(state("FilterFakeError_1").state, "on")
        self.assertEqual(float(state("WiFI_RSSI").state), -60)

        await service("humidifier", "turn_on", "PowerSwitch")
        self.assertEqual(state("PowerSwitch").state, "on")
        for mode in const.MODES.values():
            await service("humidifier", "set_mode", "PowerSwitch", mode=mode)
            self.assertEqual(state("PowerSwitch").attributes["mode"], mode)

        for humidity in (30, 85):
            with self.subTest(humidity=humidity):
                await service("humidifier", "set_humidity", "PowerSwitch", humidity=humidity)
                self.assertEqual(self.cloud.writes[-1], {"SetHumidity": humidity})
                self.assertEqual(state("PowerSwitch").attributes["humidity"], humidity)

        wind = state("WindSpeed")
        for attribute, expected in {"min": 1, "max": 20, "step": 1, "mode": "slider"}.items():
            self.assertEqual(wind.attributes[attribute], expected)
        for speed in (1, 20):
            with self.subTest(speed=speed):
                await service("number", "set_value", "WindSpeed", value=speed)
                self.assertEqual(self.cloud.writes[-1], {"WindSpeed": speed})
                self.assertIs(type(self.cloud.writes[-1]["WindSpeed"]), int)
                self.assertEqual(float(state("WindSpeed").state), speed)

        write_count = len(self.cloud.writes)
        for humidity in (29, 86):
            with self.subTest(rejected_humidity=humidity), self.assertRaises(HomeAssistantError):
                await service("humidifier", "set_humidity", "PowerSwitch", humidity=humidity)
        for speed in (0, 21, 1.5, 19.5):
            with self.subTest(rejected_speed=speed), self.assertRaises(HomeAssistantError):
                await service("number", "set_value", "WindSpeed", value=speed)
        self.assertEqual(len(self.cloud.writes), write_count)
        self.assertEqual(state("PowerSwitch").attributes["humidity"], 85)
        self.assertEqual(float(state("WindSpeed").state), 20)

        for prop in const.SWITCHES:
            await service("switch", "turn_on", prop)
            self.assertEqual(self.cloud.writes[-1], {prop: 1})
            self.assertEqual(state(prop).state, "on")
            await service("switch", "turn_off", prop)
            self.assertEqual(self.cloud.writes[-1], {prop: 0})

        client = entry.runtime_data.client
        self.assertFalse(client.session.closed)
        self.assertTrue(await self.hass.config_entries.async_unload(entry.entry_id))
        self.assertTrue(client.session.closed)

    async def test_reauth_hands_new_grant_to_reloaded_entry(self):
        entry = await self.load_entry()
        previous = entry.runtime_data.client.session
        flow = await self.hass.config_entries.flow.async_init(
            const.DOMAIN, context={"source": "reauth", "entry_id": entry.entry_id}, data=entry.data
        )
        self.assertEqual(flow["step_id"], "reauth_confirm")
        changed = SYNTHETIC_LOGIN | {"password": "updated-fixture-only"}
        result = await self.hass.config_entries.flow.async_configure(flow["flow_id"], changed)
        self.assertEqual(result["reason"], "reauth_successful")
        await self.hass.async_block_till_done()
        self.assertEqual(entry.state, ConfigEntryState.LOADED)
        self.assertTrue(previous.closed)
        self.assertEqual(entry.data["password"], changed["password"])
        self.assertEqual(len(self.cloud.login_bodies), 2)

    async def test_core_unavailable_mismatch_and_recovery(self):
        self.cloud.online = False
        entry = await self.load_entry()
        runtime = entry.runtime_data
        key, = runtime.devices
        self.assertIsNone(runtime.data[key])
        self.cloud.online = True
        await runtime.async_refresh()
        self.assertIsNotNone(runtime.data[key])

        self.cloud.apply_writes = False
        with self.assertRaisesRegex(HomeAssistantError, "did not report"):
            await runtime.async_write(key, {"PowerSwitch": 1})
        self.assertIs(runtime.data[key]["PowerSwitch"], False)

        for unsupported in (
            {"WiFI_RSSI": 1}, {"ResearchWifiRssi": 1},
            {"SetHumidity": 29}, {"SetHumidity": 86},
            {"WindSpeed": 0}, {"WindSpeed": 21}, {"WindSpeed": 10.5},
        ):
            with self.subTest(unsupported=unsupported), self.assertRaises(HomeAssistantError):
                await runtime.async_write(key, unsupported)
        self.assertEqual(self.cloud.writes, [{"PowerSwitch": 1}])

        self.cloud.read_error = True
        await runtime.async_refresh()
        self.assertIsNone(runtime.data[key])
        self.assertTrue(all(
            self.hass.states.get(entity.entity_id).state == "unavailable"
            for entity in entity_registry.async_entries_for_config_entry(
                entity_registry.async_get(self.hass), entry.entry_id
            )
        ))
        self.cloud.read_error = False
        self.cloud.bindings_error = api.AccessDenied()
        await runtime.async_refresh()
        self.assertFalse(runtime.last_update_success)
        self.assertEqual(len(self.cloud.login_bodies), 1)
        self.cloud.bindings_error = None
        self.cloud.online = False
        await runtime.async_refresh()
        self.assertIsNone(runtime.data[key])
        self.cloud.online = True
        await runtime.async_refresh()
        self.assertIsNotNone(runtime.data[key])

    async def test_chinese_localization_for_config_controls_and_sensors(self):
        self.hass.config.language = "zh-Hans"
        entry = await self.load_entry()
        self.assertEqual(entry.title, const.TITLE_ZH)

        self.hass.config_entries.async_update_entry(entry, title=const.TITLE)
        self.assertTrue(await self.hass.config_entries.async_reload(entry.entry_id))
        await self.hass.async_block_till_done()
        self.assertEqual(entry.title, const.TITLE_ZH)

        config_tr = await translation.async_get_translations(
            self.hass, "zh-Hans", "config", {const.DOMAIN}
        )
        self.assertEqual(
            config_tr[f"component.{const.DOMAIN}.config.step.user.title"], "352Life 账号"
        )
        self.assertEqual(
            config_tr[f"component.{const.DOMAIN}.config.step.user.data.phone_number"],
            "手机号（11 位）",
        )
        self.assertEqual(
            config_tr[f"component.{const.DOMAIN}.config.step.user.data.password"], "密码"
        )
        self.assertEqual(
            config_tr[f"component.{const.DOMAIN}.config.error.invalid_auth"],
            "请检查手机号和密码是否正确。",
        )

        title_tr = await translation.async_get_translations(
            self.hass, "zh-Hans", "title", {const.DOMAIN}
        )
        self.assertEqual(title_tr[f"component.{const.DOMAIN}.title"], const.TITLE_ZH)

        entity_tr = await translation.async_get_translations(
            self.hass, "zh-Hans", "entity", {const.DOMAIN}
        )
        for mode, expected in {
            "auto": "自动",
            "comfort": "舒适",
            "sleep": "睡眠",
            "humidity_first": "湿度优先",
            "wind_speed_first": "风速优先",
        }.items():
            key = f"component.{const.DOMAIN}.entity.humidifier.humidifier.state_attributes.mode.state.{mode}"
            self.assertEqual(entity_tr[key], expected)

        entities = entity_registry.async_entries_for_config_entry(
            entity_registry.async_get(self.hass), entry.entry_id
        )
        by_prop = {item.unique_id.split("_", 1)[1]: item for item in entities}
        self.assertEqual(by_prop["WindSpeed"].entity_id, "number.352_h70_wind_speed")
        self.assertEqual(by_prop["ScreenSwitch"].entity_id, "switch.352_h70_screen")

        expected_names = {
            "PowerSwitch": "352 H70",
            "WindSpeed": "352 H70 风速",
            "ScreenSwitch": "352 H70 屏幕显示",
            "ChildLockSwitch": "352 H70 童锁",
            "AirDringMode": "352 H70 风干模式",
            "StandbySensorSwitch": "352 H70 待机感应",
            "WaterShortage": "352 H70 缺水告警",
            "FilterFakeError_1": "352 H70 滤网防伪异常",
            "CurrentTemperature": "352 H70 温度",
            "RelativeHumidity": "352 H70 相对湿度",
            "WiFI_RSSI": "352 H70 Wi-Fi 信号强度",
            "FilterLifeTimeDays_1": "352 H70 滤网剩余天数",
            "FilterLifeTimePercent_1": "352 H70 滤网剩余寿命",
            "FilterLifeTimeTotal_1": "352 H70 滤网总寿命",
            "TotalHumidification": "352 H70 累计加湿量",
            "DeviceUsedTime": "352 H70 累计使用时长",
            "HardwareFirmwareVersion": "352 H70 固件版本",
        }
        for prop, expected_friendly in expected_names.items():
            state = self.hass.states.get(by_prop[prop].entity_id)
            self.assertIsNotNone(state)
            self.assertEqual(state.attributes["friendly_name"], expected_friendly)

        exc_tr = await translation.async_get_translations(
            self.hass, "zh-Hans", "exceptions", {const.DOMAIN}
        )
        self.assertEqual(
            exc_tr[f"component.{const.DOMAIN}.exceptions.write_mismatch.message"],
            "H70 未上报预期的目标状态。",
        )
