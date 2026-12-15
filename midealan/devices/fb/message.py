"""Midea lan FB message."""

from midealan.const import DeviceType
from midealan.message import (
    ListTypes,
    MessageBody,
    MessageRequest,
    MessageResponse,
    MessageType,
)

CHILD_LOCK_BYTE = 18
ENERGY_CONSUMPTION_BYTE = 21
EXTENDED_BODY_LENGTH = 36
MAX_HEATING_LEVEL = 10
MAX_HUMIDITY = 100
MAX_TARGET_TEMP = 50
MIN_TARGET_TEMP = -40
SWING_BYTE = 8
SWING_HORIZONTAL_BYTE = 34
SWING_VERTICAL_BYTE = 35
SWING_EXTENDED_ON = 0xFE
SWING_TYPE_CODES = {"lr": 1, "ud": 2, "8": 3, "w": 4}
SWING_TYPE_NAMES = {value: key for key, value in SWING_TYPE_CODES.items()}
SWING_ANGLE_CODES = {"30": 1, "60": 2, "90": 3, "180": 4, "360": 5}
SWING_ANGLE_NAMES = {value: key for key, value in SWING_ANGLE_CODES.items()}


class MessageFBBase(MessageRequest):
    """FB message base."""

    def __init__(
        self,
        protocol_version: int,
        message_type: MessageType,
        body_type: ListTypes = ListTypes.X00,
    ) -> None:
        """Initialize FB message base."""
        super().__init__(
            device_type=DeviceType.FB,
            protocol_version=protocol_version,
            message_type=message_type,
            body_type=body_type,
        )

    @property
    def _body(self) -> bytearray:
        raise NotImplementedError


class MessageQuery(MessageFBBase):
    """FB message query."""

    def __init__(self, protocol_version: int) -> None:
        """Initialize FB message query."""
        super().__init__(
            protocol_version=protocol_version,
            message_type=MessageType.query,
        )

    @property
    def body(self) -> bytearray:
        """FB message query body."""
        return bytearray([])

    @property
    def _body(self) -> bytearray:
        return bytearray([])


class MessageSet(MessageFBBase):
    """FB message set."""

    def __init__(self, protocol_version: int, subtype: int) -> None:
        """Initialize FB message set."""
        super().__init__(
            protocol_version=protocol_version,
            message_type=MessageType.set,
            body_type=ListTypes.X00,
        )
        self._subtype = subtype
        self.power: bool | None = None
        self.mode: int | None = None
        self.heating_level: int | None = None
        self.target_temperature: int | None = None
        self.child_lock: bool | None = None
        self.swing_on: bool | None = None
        self.swing_type: str | None = None
        self.swing_angle: str | None = None
        self.swing_vertical: bool | None = None
        self.swing_horizontal: bool | None = None

    @property
    def body(self) -> bytearray:
        """FB message set body."""
        power = 0 if self.power is None else (0x01 if self.power else 0x02)
        mode = 0 if self.mode is None else self.mode
        heating_level = (
            0
            if self.heating_level is None
            else (
                int(
                    self.heating_level
                    if 1 <= self.heating_level <= MAX_HEATING_LEVEL
                    else 0,
                )
                & 0xFF
            )
        )
        target_temperature = (
            0
            if self.target_temperature is None
            else (
                int(
                    (self.target_temperature + 41)
                    if MIN_TARGET_TEMP <= self.target_temperature <= MAX_TARGET_TEMP
                    else (0x80 if self.target_temperature in [0x80, 87] else 0),
                )
                & 0xFF
            )
        )
        child_lock = (
            0xFF if self.child_lock is None else (0x01 if self.child_lock else 0x00)
        )
        swing_byte = 0
        if self.swing_on is not None:
            swing_byte |= 0x01 if self.swing_on else 0x02
        if self.swing_type is not None:
            swing_byte |= (SWING_TYPE_CODES.get(self.swing_type, 0) & 0x07) << 2
        if self.swing_angle is not None:
            swing_byte |= (SWING_ANGLE_CODES.get(str(self.swing_angle), 0) & 0x07) << 5
        _return_body = bytearray(
            [
                power,
                0x00,
                0x00,
                0x00,
                mode,
                heating_level,
                target_temperature,
                0x00,
                swing_byte,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                child_lock,
                0x00,
            ],
        )
        if self.swing_vertical is not None or self.swing_horizontal is not None:
            _return_body.extend(
                bytearray(EXTENDED_BODY_LENGTH - len(_return_body)),
            )
            if self.swing_vertical is not None:
                _return_body[SWING_VERTICAL_BYTE] = (
                    SWING_EXTENDED_ON if self.swing_vertical else 0x00
                )
            if self.swing_horizontal is not None:
                _return_body[SWING_HORIZONTAL_BYTE] = (
                    SWING_EXTENDED_ON if self.swing_horizontal else 0x00
                )
        elif self._subtype > ListTypes.X05:
            _return_body += bytearray([0x00, 0x00, 0x00])
        return _return_body

    @property
    def _body(self) -> bytearray:
        return bytearray([])


class FBGeneralMessageBody(MessageBody):
    """FB message general body."""

    def __init__(self, body: bytearray) -> None:
        """Initialize FB message general body."""
        super().__init__(body)
        self.power = (body[0] & 0x01) not in [0, 2]
        self.mode = body[4]
        self.heating_level = body[5]
        self.fan_speed = body[5]
        self.target_temperature = body[6] - 41 if body[6] > 0 else None
        if 1 <= body[7] <= MAX_HUMIDITY:
            self.target_humidity = body[7]
            self.current_humidity = body[12]
        self.current_temperature = body[13] - 41 if body[13] > 0 else None
        if len(body) > SWING_BYTE:
            swing = body[SWING_BYTE]
            swing_switch = swing & 0x03
            swing_type = (swing >> 2) & 0x07
            swing_angle = (swing >> 5) & 0x07
            if swing_switch in (0x01, 0x02):
                self.swing_on = swing_switch == 0x01
            self.swing_type = SWING_TYPE_NAMES.get(swing_type)
            self.swing_angle = SWING_ANGLE_NAMES.get(swing_angle)
        if len(body) > CHILD_LOCK_BYTE:
            self.child_lock = (body[18] & 0x01) > 0
        if len(body) > ENERGY_CONSUMPTION_BYTE:
            self.energy_consumption = (body[21] << 8) + body[20]
        if len(body) > SWING_HORIZONTAL_BYTE:
            self.swing_horizontal = body[SWING_HORIZONTAL_BYTE] != 0
        if len(body) > SWING_VERTICAL_BYTE:
            self.swing_vertical = body[SWING_VERTICAL_BYTE] != 0


class MessageFBResponse(MessageResponse):
    """FB message response."""

    def __init__(self, message: bytes) -> None:
        """Initialize FB message response."""
        super().__init__(bytearray(message))
        if self.message_type in [
            MessageType.query,
            MessageType.set,
            MessageType.notify1,
        ]:
            self.set_body(FBGeneralMessageBody(super().body))
        self.set_attr()
