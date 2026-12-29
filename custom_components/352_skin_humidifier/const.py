"""Shared configuration and H70 property identifiers."""

from homeassistant.const import Platform

DOMAIN = "352_skin_humidifier"
CONF_PHONE_NUMBER = "phone_number"
TITLE = "352 Skin Humidifier"
TITLE_ZH = "352 Skin 加湿器"
PLATFORMS = (Platform.HUMIDIFIER, Platform.NUMBER, Platform.SWITCH, Platform.SENSOR, Platform.BINARY_SENSOR)

MIN_HUMIDITY = 30
MAX_HUMIDITY = 85
MIN_WIND_SPEED = 1
MAX_WIND_SPEED = 20

MODES = {
    1: "auto",
    2: "comfort",
    3: "sleep",
    4: "humidity_first",
    5: "wind_speed_first",
}

SWITCHES = {
    "ScreenSwitch": "screen",
    "ChildLockSwitch": "child_lock",
    "AirDringMode": "air_drying",
    "StandbySensorSwitch": "standby_sensor",
}
BINARY_SENSORS = {
    "WaterShortage": "water_shortage",
    "FilterFakeError_1": "filter_authenticity_error",
}
NUMERIC_SENSORS = {
    "CurrentTemperature": "temperature",
    "RelativeHumidity": "relative_humidity",
    "WiFI_RSSI": "wifi_signal_strength",
    "FilterLifeTimeDays_1": "filter_life_remaining",
    "FilterLifeTimePercent_1": "filter_life_percentage",
    "FilterLifeTimeTotal_1": "total_filter_life",
    "TotalHumidification": "total_humidification",
    "DeviceUsedTime": "device_usage_time",
}
DOMAIN_HANDOFF = f"{DOMAIN}.setup_grants"
