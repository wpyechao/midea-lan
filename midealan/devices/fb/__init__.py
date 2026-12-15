"""Midea lan FB device."""

import logging
from enum import StrEnum
from typing import Any, ClassVar, Unpack

from midealan.const import DeviceType
from midealan.device import MideaDevice, MideaDeviceInitKwargs

from .message import MessageFBResponse, MessageQuery, MessageSet

_LOGGER = logging.getLogger(__name__)


class DeviceAttributes(StrEnum):
    """Midea FB device attributes."""

    power = "power"
    mode = "mode"
    heating_level = "heating_level"
    fan_speed = "fan_speed"
    target_temperature = "target_temperature"
    current_temperature = "current_temperature"
    child_lock = "child_lock"
    swing_on = "swing_on"
    swing_type = "swing_type"
    swing_angle = "swing_angle"
    swing_vertical = "swing_vertical"
    swing_horizontal = "swing_horizontal"


class MideaFBDevice(MideaDevice):
    """Midea FB device."""

    _modes: ClassVar[dict[int, str]] = {
        0x01: "auto",
        0x02: "eco",
        0x03: "sleep",
        0x04: "anti_freezing",
        0x05: "comfort",
        0x06: "constant_temperature",
        0x07: "normal",
        0x08: "fast_heating",
        0x0A: "idle",
        0x0B: "cold_air",
        0x0C: "hot_house",
        0x0D: "bath_mode",
        0x0E: "hot_feet",
        0x0F: "hot_dry",
        0x10: "standby",
        0x11: "nature",
    }

    def __init__(
        self,
        *,
        customize: str,  # noqa: ARG002
        **kwargs: Unpack[MideaDeviceInitKwargs],
    ) -> None:
        """Initialize Midea FB device."""
        super().__init__(
            device_type=DeviceType.FB,
            **kwargs,
            attributes={
                DeviceAttributes.power: False,
                DeviceAttributes.mode: None,
                DeviceAttributes.heating_level: 0,
                DeviceAttributes.fan_speed: 0,
                DeviceAttributes.target_temperature: None,
                DeviceAttributes.current_temperature: None,
                DeviceAttributes.child_lock: False,
                DeviceAttributes.swing_on: None,
                DeviceAttributes.swing_type: None,
                DeviceAttributes.swing_angle: None,
                DeviceAttributes.swing_vertical: None,
                DeviceAttributes.swing_horizontal: None,
            },
        )
        self._extended_swing = str(self.model).upper() in {"570667EA", "HFU20LN"}

    @property
    def modes(self) -> list[str]:
        """Midea FB device modes."""
        return list(MideaFBDevice._modes.values())

    def build_query(self) -> list[MessageQuery]:
        """Midea FB device build query."""
        return [MessageQuery(self._message_protocol_version)]

    def process_message(self, msg: bytes) -> dict[str, Any]:
        """Midea FB device process message."""
        message = MessageFBResponse(msg)
        _LOGGER.debug("[%s] Received: %s", self.device_id, message)
        if hasattr(message, "swing_vertical"):
            self._extended_swing = True
        new_status = {}
        for status in self._attributes:
            if hasattr(message, str(status)):
                value = getattr(message, str(status))
                if status == DeviceAttributes.mode:
                    if value in MideaFBDevice._modes:
                        self._attributes[status] = MideaFBDevice._modes.get(value)
                    else:
                        self._attributes[status] = None
                else:
                    self._attributes[status] = value
                new_status[str(status)] = self._attributes[status]
        return new_status

    def set_attribute(self, attr: str, value: bool | float | str) -> None:
        """Midea FB device set attribute."""
        if attr == DeviceAttributes.mode:
            message = MessageSet(self._message_protocol_version, self.subtype)
            if value in MideaFBDevice._modes.values():
                message.mode = list(MideaFBDevice._modes.keys())[
                    list(MideaFBDevice._modes.values()).index(str(value))
                ]
        elif attr == "swing":
            message = MessageSet(self._message_protocol_version, self.subtype)
            if self._extended_swing:
                if value in ("off", "vertical", "horizontal", "both"):
                    message.swing_vertical = value in ("vertical", "both")
                    message.swing_horizontal = value in ("horizontal", "both")
            elif value == "off":
                message.swing_on = False
            elif value == "vertical":
                message.swing_on = True
                message.swing_type = "ud"
            elif value == "horizontal":
                message.swing_on = True
                message.swing_type = "lr"
            elif value == "both":
                message.swing_on = True
                message.swing_type = "8"
        elif attr == DeviceAttributes.fan_speed:
            message = MessageSet(self._message_protocol_version, self.subtype)
            setattr(message, str(DeviceAttributes.heating_level), value)
        else:
            message = MessageSet(self._message_protocol_version, self.subtype)
            setattr(message, str(attr), value)
        self.build_send(message)

    def set_power_mode(self, power: bool, mode: str | None = None) -> None:
        """Midea FB device set power and optional mode in one frame."""
        message = MessageSet(self._message_protocol_version, self.subtype)
        message.power = power
        if mode in MideaFBDevice._modes.values():
            message.mode = next(
                code
                for code, name in MideaFBDevice._modes.items()
                if name == mode
            )
        self.build_send(message)

    def set_target_temperature(
        self,
        target_temperature: float,
        mode: int | None,  # noqa: ARG002
        zone: int | None = None,  # noqa: ARG002
    ) -> None:
        """Midea FB device set target temperature."""
        message = MessageSet(self._message_protocol_version, self.subtype)
        setattr(message, DeviceAttributes.target_temperature, target_temperature)
        self.build_send(message)


class MideaAppliance(MideaFBDevice):
    """Midea FB appliance."""
