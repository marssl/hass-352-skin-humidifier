"""Constants for the 352 Skin humidifier."""

from datetime import timedelta

DOMAIN = "352_skin_humidifier"
NAME = "352 Skin Humidifier"
POLL_INTERVAL = timedelta(seconds=30)

MODE_BY_VALUE = {
    1: "auto",
    2: "comfort",
    3: "sleep",
    4: "humidity_first",
    5: "wind_speed_first",
}
