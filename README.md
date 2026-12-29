# hass-352-skin-humidifier

Home Assistant integration for the 352 H70 humidifier.

## Screenshots

![dashboard](https://raw.githubusercontent.com/jzhangdev/hass-352-skin-humidifier/main/screenshots/dashboard.png)
![entity-details](https://raw.githubusercontent.com/jzhangdev/hass-352-skin-humidifier/main/screenshots/entity-details.png)

## Configure in Home Assistant

Add **352 Skin Humidifier** under **Settings → Devices & services**. Enter the
352Life mainland China phone number as 11 digits and the account password.
Remove the old `humidifier` YAML platform configuration and its device token.
Use the new temperature sensor in place of any template that read the old
humidifier's temperature attribute.

The integration signs in to 352Life with the phone number, password, area
`"86"` and client metadata, then opens a Feiyan session, lists bound H70
humidifiers and polls their properties. The phone number and password are
stored in Home Assistant's config entry for subsequent sign-ins.

Session expiry triggers one shared relogin and refreshes safe reads. Access
refusal is reported as such. Each control waits for the requested values to
appear in a device property read. Polling errors and offline status make the
corresponding device entities unavailable.

Supported H70 controls and readings include power, work mode, target humidity
30–85, wind speed 1–20, screen, child lock, air drying, standby display,
temperature, current humidity, water shortage, Wi-Fi signal and filter status.

## Offline tests

Run `python -m unittest discover -s tests -v` in a Python environment with Home
Assistant Core 2026.12.2 installed. The tests load the component in an isolated
Home Assistant instance and mock cloud responses and device updates.

## License

This project is licensed under the [MIT License](LICENSE).
