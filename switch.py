import logging
from typing import Callable, List
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity import Entity
import homeassistant.core
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .coordinator import UpdateCoordinator
from homeassistant.helpers.entity import DeviceInfo, async_generate_entity_id
from .const import (
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


async def async_setup_entry(
        hass: homeassistant.core.HomeAssistant,
        entry: ConfigEntry,
        async_add_entities: Callable[[List[Entity], bool], None],
) -> None:
    """Set up Dolphin switch based on a config entry."""
    coordinator: UpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    switches = []

    for device in coordinator.data.keys():
        switches.append(ShabbatSwitch(hass=hass, coordinator=coordinator, device=device))
        switches.append(FixedTemperature(hass=hass, coordinator=coordinator, device=device))
        for switch in range(1, 7):
            switches.append(DropSwitch(hass=hass, coordinator=coordinator, index=switch, device=device))

    async_add_entities(switches)


class DropSwitch(CoordinatorEntity, SwitchEntity):

    def __init__(self, hass, coordinator, index, device):
        CoordinatorEntity.__init__(self, coordinator)
        self._hass = hass
        self._id = index
        self._coordinator = coordinator
        self._device = device
        self._is_on = False
        self._estimated_time = None
        self.entity_id = async_generate_entity_id(DOMAIN + ".{}", None or f"{device}_drop{index}", hass=hass)

    def _shower_temperature(self):
        """Return the configured temperature for this shower switch."""
        shower_temperatures = self._coordinator.data[self._device].showerTemperature
        if shower_temperatures is None or len(shower_temperatures) <= self._id - 1:
            return None
        return shower_temperatures[self._id - 1]["temp"]

    @property
    def unique_id(self):
        return self.entity_id

    @property
    def name(self):
        shower_temperature = self._shower_temperature()
        return f"{self._id} Shower - {shower_temperature}°C" if self._id == 1 else f"{self._id} Showers - {shower_temperature}°C"

    @property
    def icon(self):
        return "mdi:shower"

    @property
    def available(self):
        """Return availability."""
        if self._coordinator.data[self._device].shabbat:
            return False
        if self._coordinator.data[self._device].fixedTemperature:
            return False
        return self._shower_temperature() is not None

    @property
    def is_on(self):
        if not self._coordinator.data[self._device].power:
            return False

        target_temperature = self._coordinator.data[self._device].targetTemperature
        shower_temperature = self._shower_temperature()
        if target_temperature is None or shower_temperature is None:
            return self._is_on

        # The API may report the target one degree above the selected preset.
        return abs(target_temperature - shower_temperature) <= 1

    @property
    def extra_state_attributes(self):
        """Return the estimated target-temperature completion time."""
        if self._estimated_time is not None:
            return {"estimated_time": self._estimated_time}
        return {}

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device info."""
        return DeviceInfo(
            identifiers={
                (DOMAIN, self._device)
            },
        )

    async def async_turn_on(self):

        current_temp = self._coordinator.data[self._device].temperature
        drop_temperature = self._shower_temperature()
        target_temperature = self._coordinator.data[self._device].targetTemperature
        target_matches = (
            drop_temperature is not None
            and target_temperature is not None
            and abs(target_temperature - drop_temperature) <= 1
        )

        if (
            (current_temp is None or current_temp <= drop_temperature)
            and (not self._coordinator.data[self._device].power or not target_matches)
        ):
            response = await self._coordinator.dolphin.turnOnManually(
                self._coordinator.dolphin._user, drop_temperature, self._device
            )
            self._estimated_time = self._extract_estimated_time(response)
            self._coordinator.data[self._device].estimatedTime = (
                self._estimated_time
                if self._estimated_time is not None
                else response
            )
            self._is_on = True
            await self.coordinator.async_request_refresh()
            self.async_write_ha_state()

    async def async_turn_off(self):

        await self._coordinator.dolphin.turnOffManually(self._coordinator.dolphin._user, self._device)
        self._is_on = False
        self._estimated_time = None
        self._coordinator.data[self._device].estimatedTime = None
        await self.coordinator.async_request_refresh()
        self.async_write_ha_state()

    @staticmethod
    def _extract_estimated_time(response):
        """Extract an estimated completion time from the API response."""
        if isinstance(response, (str, int, float)) and not isinstance(response, bool):
            return response

        if isinstance(response, list):
            for value in response:
                estimated_time = DropSwitch._extract_estimated_time(value)
                if estimated_time is not None:
                    return estimated_time
            return None

        if not isinstance(response, dict):
            return None

        normalized_keys = {
            "estimatedtime",
            "estimatedtimeminutes",
            "estimatedcompletiontime",
            "timetotarget",
            "timetoreach",
            "timetoreachtarget",
            "estimatedtimetoreach",
            "estimatedtimetoreachtarget",
            "estimatedminutes",
            "remainingtime",
            "minutes",
            "eta",
            "time",
        }
        for key, value in response.items():
            normalized_key = key.lower().replace("_", "").replace("-", "").replace(" ", "")
            if (
                normalized_key in normalized_keys
                or (
                    isinstance(value, (str, int, float))
                    and not isinstance(value, bool)
                    and (
                        "eta" in normalized_key
                        or ("estimate" in normalized_key and "time" in normalized_key)
                        or (
                            "time" in normalized_key
                            and any(
                                term in normalized_key
                                for term in ("heat", "reach", "target", "remain", "complete")
                            )
                        )
                        or (
                            "minute" in normalized_key
                            and any(
                                term in normalized_key
                                for term in ("estimate", "remain", "heat", "reach", "target")
                            )
                        )
                    )
                )
            ):
                return value

        for value in response.values():
            if isinstance(value, dict):
                estimated_time = DropSwitch._extract_estimated_time(value)
                if estimated_time is not None:
                    return estimated_time

        ignored_keys = {
            "status",
            "success",
            "code",
            "message",
            "msg",
            "error",
        }
        scalar_values = [
            value
            for key, value in response.items()
            if key.lower() not in ignored_keys
            and isinstance(value, (str, int, float))
            and not isinstance(value, bool)
        ]
        if len(scalar_values) == 1:
            return scalar_values[0]

        return None


class ShabbatSwitch(CoordinatorEntity, SwitchEntity):

    def __init__(self, hass, coordinator, device):
        CoordinatorEntity.__init__(self, coordinator)
        self._hass = hass
        self._coordinator = coordinator
        self._device = device
        self.entity_id = async_generate_entity_id(DOMAIN + ".{}", None or f"{device}_sabbath_mode", hass=hass)

    @property
    def unique_id(self):
        return self.entity_id

    @property
    def name(self):
        return "Sabbath mode"

    @property
    def icon(self):
        return "mdi:star-david"

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device info."""
        return DeviceInfo(
            identifiers={
                (DOMAIN, self._device)
            },
            name=self.name,
        )

    @property
    def is_on(self):
        return self._coordinator.data[self._device].shabbat

    async def async_turn_on(self):
        await self._coordinator.dolphin.enableShabbat(self._coordinator.dolphin._user, self._device)
        self._coordinator.data[self._device].shabbat = True
        self.async_write_ha_state()

    async def async_turn_off(self):
        await self._coordinator.dolphin.disableShabbat(self._coordinator.dolphin._user, self._device)
        self._coordinator.data[self._device].shabbat = False
        self.async_write_ha_state()


class FixedTemperature(CoordinatorEntity, SwitchEntity):

    def __init__(self, hass, coordinator, device):
        CoordinatorEntity.__init__(self, coordinator)
        self._hass = hass
        self._coordinator = coordinator
        self._device = device
        self.entity_id = async_generate_entity_id(DOMAIN + ".{}", None or f"{device}_fixed_temperature", hass=hass)

    @property
    def unique_id(self):
        return self.entity_id

    @property
    def name(self):
        return "Fixed temperature"

    @property
    def icon(self):
        return "mdi:home-thermometer-outline"

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device info."""
        return DeviceInfo(
            identifiers={
                (DOMAIN, self._device)
            },
            name=self.name,
        )

    @property
    def is_on(self):
        return self._coordinator.data[self._device].fixedTemperature

    async def async_turn_on(self):
        await self._coordinator.dolphin.turnOnFixedTemperature(self._coordinator.dolphin._user, self._device,
                                                               self._coordinator.data[self._device].targetTemperature)
        self._coordinator.data[self._device].fixedTemperature = True
        await self.coordinator.async_request_refresh()
        self.async_write_ha_state()

    async def async_turn_off(self):
        await self._coordinator.dolphin.turnOffFixedTemperature(self._coordinator.dolphin._user, self._device)
        self._coordinator.data[self._device].fixedTemperature = False
        await self.coordinator.async_request_refresh()
        self.async_write_ha_state()
