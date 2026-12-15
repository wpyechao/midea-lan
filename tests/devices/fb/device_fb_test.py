"""Test FB Device."""

from unittest.mock import patch

import pytest

from midealan.const import ProtocolVersion
from midealan.devices.fb import DeviceAttributes, MideaFBDevice
from midealan.devices.fb.message import MessageQuery, MessageSet
from midealan.message import MessageType


class TestMideaFBDevice:
    """Test Midea FB Device."""

    device: MideaFBDevice

    @pytest.fixture(autouse=True)
    def _setup_device(self) -> None:
        """Midea FB Device setup."""
        self.device = MideaFBDevice(
            name="Test Device",
            device_id=1,
            ip_address="192.168.1.1",
            port=12345,
            token="AA",
            key="BB",
            device_protocol=ProtocolVersion.V1,
            model="test_model",
            subtype=1,
            customize="",
        )

    def test_initial_attributes(self) -> None:
        """Test initial attributes."""
        assert self.device.attributes[DeviceAttributes.power] is False
        assert self.device.attributes[DeviceAttributes.mode] is None
        assert self.device.attributes[DeviceAttributes.heating_level] == 0
        assert self.device.attributes[DeviceAttributes.fan_speed] == 0
        assert self.device.attributes[DeviceAttributes.target_temperature] is None
        assert self.device.attributes[DeviceAttributes.current_temperature] is None
        assert self.device.attributes[DeviceAttributes.child_lock] is False
        assert self.device.attributes[DeviceAttributes.swing_on] is None
        assert self.device.attributes[DeviceAttributes.swing_type] is None
        assert self.device.attributes[DeviceAttributes.swing_angle] is None
        assert self.device.modes == [
            "auto",
            "eco",
            "sleep",
            "anti_freezing",
            "comfort",
            "constant_temperature",
            "normal",
            "fast_heating",
            "idle",
            "cold_air",
            "hot_house",
            "bath_mode",
            "hot_feet",
            "hot_dry",
            "standby",
            "nature",
        ]

    def test_build_query(self) -> None:
        """Test build query."""
        queries = self.device.build_query()
        assert len(queries) == 1
        assert isinstance(queries[0], MessageQuery)

    @pytest.mark.parametrize(
        "message_type",
        [MessageType.query, MessageType.set, MessageType.notify1],
    )
    def test_process_message(self, message_type: MessageType) -> None:
        """Test process message with a full body."""
        header = bytearray(
            [0xAA] + ([0x0] * 7) + [ProtocolVersion.V1] + [message_type],
        )
        body = bytearray(22)
        body[0] = 0x01  # power on
        body[4] = 0x02  # mode ECO
        body[5] = 3  # heating_level
        body[6] = 66  # target_temperature = 25
        body[7] = 50  # target_humidity
        body[8] = 0x69  # swing: on, ud, 90
        body[12] = 45  # current_humidity
        body[13] = 66  # current_temperature = 25
        body[18] = 0x01  # child_lock
        body[20] = 0x10
        body[21] = 0x01  # energy_consumption = 272
        crc = bytearray([0x00])
        new_status = self.device.process_message(bytes(header + body + crc))
        assert self.device.attributes[DeviceAttributes.power] is True
        assert self.device.attributes[DeviceAttributes.mode] == "eco"
        assert self.device.attributes[DeviceAttributes.heating_level] == 3
        assert self.device.attributes[DeviceAttributes.fan_speed] == 3
        assert self.device.attributes[DeviceAttributes.target_temperature] == 25
        assert self.device.attributes[DeviceAttributes.current_temperature] == 25
        assert self.device.attributes[DeviceAttributes.child_lock] is True
        assert self.device.attributes[DeviceAttributes.swing_on] is True
        assert self.device.attributes[DeviceAttributes.swing_type] == "ud"
        assert self.device.attributes[DeviceAttributes.swing_angle] == "90"
        assert new_status[DeviceAttributes.mode.value] == "eco"

    def test_process_message_unknown_mode_and_short_body(self) -> None:
        """Test process message with an unknown mode and a short body."""
        header = bytearray(
            [0xAA] + ([0x0] * 7) + [ProtocolVersion.V1] + [MessageType.query],
        )
        body = bytearray(18)
        body[0] = 0x00  # power off
        body[4] = 0x09  # unknown mode
        body[13] = 61  # current_temperature = 20
        crc = bytearray([0x00])
        self.device.process_message(bytes(header + body + crc))
        assert self.device.attributes[DeviceAttributes.power] is False
        assert self.device.attributes[DeviceAttributes.mode] is None
        assert self.device.attributes[DeviceAttributes.current_temperature] == 20
        assert self.device.attributes[DeviceAttributes.swing_on] is None
        # short body has no child_lock byte, attribute keeps its default
        assert self.device.attributes[DeviceAttributes.child_lock] is False

    def test_process_message_unhandled_type(self) -> None:
        """Test process message with an unhandled message type updates nothing."""
        header = bytearray(
            [0xAA] + ([0x0] * 7) + [ProtocolVersion.V1] + [MessageType.notify2],
        )
        body = bytearray(22)
        body[0] = 0x01
        crc = bytearray([0x00])
        new_status = self.device.process_message(bytes(header + body + crc))
        assert new_status == {}

    def test_set_attribute_mode(self) -> None:
        """Test set attribute mode with a valid mode name."""
        with patch.object(self.device, "build_send") as mock_build_send:
            self.device.set_attribute(DeviceAttributes.mode.value, "eco")
            mock_build_send.assert_called_once()
            message = mock_build_send.call_args[0][0]
            assert isinstance(message, MessageSet)
            assert message.mode == 0x02

    def test_set_attribute_mode_invalid(self) -> None:
        """Test set attribute mode with an invalid mode name leaves mode unset."""
        with patch.object(self.device, "build_send") as mock_build_send:
            self.device.set_attribute(DeviceAttributes.mode.value, "Invalid")
            mock_build_send.assert_called_once()
            message = mock_build_send.call_args[0][0]
            assert isinstance(message, MessageSet)
            assert message.mode is None

    @pytest.mark.parametrize(
        ("attr", "value"),
        [
            (DeviceAttributes.power, True),
            (DeviceAttributes.heating_level, 5),
            (DeviceAttributes.target_temperature, 25),
            (DeviceAttributes.child_lock, True),
        ],
    )
    def test_set_attribute(self, attr: DeviceAttributes, value: bool | int) -> None:
        """Test set attribute sends a set message."""
        with patch.object(self.device, "build_send") as mock_build_send:
            self.device.set_attribute(attr.value, value)
            mock_build_send.assert_called_once()
            message = mock_build_send.call_args[0][0]
            assert isinstance(message, MessageSet)
            assert getattr(message, attr.value) == value

    def test_set_attribute_fan_speed(self) -> None:
        """Test fan speed maps onto the heating_level gear byte."""
        with patch.object(self.device, "build_send") as mock_build_send:
            self.device.set_attribute(DeviceAttributes.fan_speed.value, 2)
            mock_build_send.assert_called_once()
            message = mock_build_send.call_args[0][0]
            assert isinstance(message, MessageSet)
            assert message.heating_level == 2

    @pytest.mark.parametrize(
        ("swing", "expected"),
        [
            ("off", (False, None)),
            ("vertical", (True, "ud")),
            ("horizontal", (True, "lr")),
            ("both", (True, "8")),
        ],
    )
    def test_set_attribute_swing(
        self,
        swing: str,
        expected: tuple[bool, str | None],
    ) -> None:
        """Test swing helper sets the switch and direction bits."""
        with patch.object(self.device, "build_send") as mock_build_send:
            self.device.set_attribute("swing", swing)
            mock_build_send.assert_called_once()
            message = mock_build_send.call_args[0][0]
            assert isinstance(message, MessageSet)
            assert (message.swing_on, message.swing_type) == expected

    def test_process_message_extended_swing(self) -> None:
        """Parse the extended 36-byte body used by HFU20LN."""
        header = bytearray(
            [0xAA] + ([0x0] * 7) + [ProtocolVersion.V1] + [MessageType.notify1],
        )
        body = bytearray(36)
        body[0] = 0x01
        body[4] = 0x0B
        body[34] = 0xFE
        body[35] = 0xFE
        self.device.process_message(bytes(header + body + bytearray([0x00])))
        assert self.device.attributes[DeviceAttributes.power] is True
        assert self.device.attributes[DeviceAttributes.mode] == "cold_air"
        assert self.device.attributes[DeviceAttributes.swing_horizontal] is True
        assert self.device.attributes[DeviceAttributes.swing_vertical] is True

    @pytest.mark.parametrize(
        ("swing", "vertical", "horizontal"),
        [
            ("off", False, False),
            ("vertical", True, False),
            ("horizontal", False, True),
            ("both", True, True),
        ],
    )
    def test_set_attribute_swing_extended(
        self,
        swing: str,
        vertical: bool,
        horizontal: bool,
    ) -> None:
        """Write swing flags into the extended body for HFU20LN."""
        device = MideaFBDevice(
            name="Loop Fan",
            device_id=1,
            ip_address="192.168.1.1",
            port=12345,
            token="AA",
            key="BB",
            device_protocol=ProtocolVersion.V1,
            model="570667EA",
            subtype=0,
            customize="",
        )
        with patch.object(device, "build_send") as mock_build_send:
            device.set_attribute("swing", swing)
            message = mock_build_send.call_args[0][0]
            assert isinstance(message, MessageSet)
            assert message.body[34] == (0xFE if horizontal else 0x00)
            assert message.body[35] == (0xFE if vertical else 0x00)

    @pytest.mark.parametrize(("mode", "code"), [("normal", 0x07), ("cold_air", 0x0B)])
    def test_set_power_mode(self, mode: str, code: int) -> None:
        """Set power and operating mode in one control frame."""
        with patch.object(self.device, "build_send") as mock_build_send:
            self.device.set_power_mode(True, mode)
            message = mock_build_send.call_args[0][0]
            assert isinstance(message, MessageSet)
            assert message.power is True
            assert message.mode == code

    def test_set_target_temperature(self) -> None:
        """Test set target temperature."""
        with patch.object(self.device, "build_send") as mock_build_send:
            self.device.set_target_temperature(25, None)
            mock_build_send.assert_called_once()
            message = mock_build_send.call_args[0][0]
            assert isinstance(message, MessageSet)
            assert message.target_temperature == 25
