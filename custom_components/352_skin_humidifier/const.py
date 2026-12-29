"""Shared configuration and H70 property identifiers."""

from homeassistant.const import Platform

DOMAIN = "352_skin_humidifier"
CONF_PHONE_NUMBER = "phone_number"
TITLE = "352 Skin Humidifier"
PLATFORMS = (Platform.HUMIDIFIER, Platform.NUMBER, Platform.SWITCH, Platform.SENSOR, Platform.BINARY_SENSOR)

MIN_HUMIDITY = 30
MAX_HUMIDITY = 85
MIN_WIND_SPEED = 1
MAX_WIND_SPEED = 20

MODES = {
    1: "auto",
    2: "comfort",
    3: "sleep",
    4: "Humidity First",
    5: "Wind Speed First",
}

SWITCHES = {
    "ScreenSwitch": "Screen",
    "ChildLockSwitch": "Child lock",
    "AirDringMode": "Air drying",
    "StandbySensorSwitch": "Standby sensor",
}
BINARY_SENSORS = {
    "WaterShortage": "Water shortage",
    "FilterFakeError_1": "Filter authenticity error",
}
NUMERIC_SENSORS = {
    "CurrentTemperature": "Temperature",
    "RelativeHumidity": "Relative humidity",
    "WiFI_RSSI": "Wi-Fi signal strength",
    "FilterLifeTimeDays_1": "Filter life remaining",
    "FilterLifeTimePercent_1": "Filter life percentage",
    "FilterLifeTimeTotal_1": "Total filter life",
    "TotalHumidification": "Total humidification",
    "DeviceUsedTime": "Device usage time",
}
DOMAIN_HANDOFF = f"{DOMAIN}.setup_grants"
