"""Synthetic coverage for the upstream response contract."""

import unittest
from importlib import import_module
from unittest.mock import AsyncMock, MagicMock

from aiohttp import ClientConnectionError, ContentTypeError

api = import_module("custom_components.352_skin_humidifier.api")


def build_payload(**values):
    """Build one status response without any real device identifiers."""
    return {
        "code": 200,
        "data": {"property": {k: {"value": v, "time": 1} for k, v in values.items()}},
    }


class TestSkinCloudClient(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = MagicMock()
        context = self.session.get.return_value
        self.response = context.__aenter__.return_value
        self.response.status = 200
        self.response.json = AsyncMock()
        self.client = api.SkinCloudClient(
            self.session, "synthetic:skin", "synthetic-token"
        )

    async def test_status_and_request(self):
        self.response.json.return_value = build_payload(
            PowerSwitch="0",
            RelativeHumidity="48.5",
            targetHumidity=55,
            WorkMode=4,
            CurrentTemperature=21.5,
        )
        status = await self.client.async_get_status()
        self.assertEqual(
            status, api.DeviceStatus(False, 48.5, 55, 21.5, "humidity_first")
        )
        self.session.get.assert_called_once_with(
            "https://app.352air.com/api/device/info/synthetic%3Askin",
            headers={"Authorization": "Token synthetic-token"},
            timeout=api.REQUEST_TIMEOUT,
            allow_redirects=False,
        )

    async def test_invalid_measurements_are_unknown(self):
        self.response.json.return_value = build_payload(
            PowerSwitch=1,
            RelativeHumidity=120,
            targetHumidity=None,
            WorkMode=-1,
            CurrentTemperature="nan",
        )
        self.assertEqual(
            await self.client.async_get_status(),
            api.DeviceStatus(True, None, None, None, None),
        )

    async def test_invalid_payloads_make_the_device_unavailable(self):
        for payload in [
            None,
            [],
            {"data": {"property": {}}},
            build_payload(PowerSwitch=0),
            build_payload(PowerSwitch="off", targetHumidity=55),
        ]:
            with (
                self.subTest(payload=payload),
                self.assertRaises(api.UnexpectedResponse),
            ):
                self.response.json.return_value = payload
                await self.client.async_get_status()

    async def test_http_statuses_are_classified(self):
        for status, error in [
            (302, api.ConnectionError),
            (401, api.AuthenticationError),
            (403, api.AuthenticationError),
            (404, api.DeviceNotFound),
            (429, api.ConnectionError),
            (503, api.ConnectionError),
        ]:
            with self.subTest(status=status), self.assertRaises(error):
                self.response.status = status
                await self.client.async_get_status()
        self.response.json.assert_not_awaited()

    async def test_transport_exceptions_do_not_expose_credentials(self):
        for error in (ClientConnectionError("synthetic-token"), TimeoutError()):
            with (
                self.subTest(error=type(error)),
                self.assertRaisesRegex(
                    api.ConnectionError, "^Unable to reach the 352 cloud$"
                ),
            ):
                self.session.get.side_effect = error
                await self.client.async_get_status()

    async def test_invalid_media_type_is_classified_as_bad_payload(self):
        self.response.json.side_effect = ContentTypeError(None, ())
        with self.assertRaises(api.UnexpectedResponse):
            await self.client.async_get_status()

    def test_input_validation(self):
        self.assertTrue(api.valid_device_id("synthetic:skin-1"))
        self.assertTrue(api.valid_token("synthetic.Token_-1"))
        for path in ("", "a/b", "../a", ".", "..", "a?b", "a\nb"):
            self.assertFalse(api.valid_device_id(path))
        for token in ("", "Token abc", "token\r\ninjection", "令牌"):
            self.assertFalse(api.valid_token(token))
