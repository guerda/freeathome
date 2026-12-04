import pytest

from fah.const import (
    PID_MOVE_UP_DOWN,
    PID_ADJUST_UP_DOWN,
    PID_SET_ABSOLUTE_POSITION_BLINDS,
    PID_SET_ABSOLUTE_POSITION_SLATS,
    PID_FORCE_POSITION_BLIND,
)
from fah.devices.fah_cover_group import (
    FahCoverGroup,
    PID_COVER_GROUP_INFO_MOVE_UP_DOWN,
    PID_COVER_GROUP_POSITION,
    PID_COVER_GROUP_TILT_POSITION,
    PID_COVER_GROUP_FORCE_POSITION_INFO,
)


class DummyClient:
    def __init__(self):
        self.commands = []
        self.sysap_id = "sysap-test"

    async def set_datapoint(self, serialnumber, channel_id, datapoint, command):
        self.commands.append(
            (serialnumber, channel_id, datapoint, command)
        )


def make_group():
    client = DummyClient()
    datapoints = {
        PID_MOVE_UP_DOWN: "odp0000",
        PID_ADJUST_UP_DOWN: "odp0001",
        PID_SET_ABSOLUTE_POSITION_BLINDS: "odp0002",
        PID_SET_ABSOLUTE_POSITION_SLATS: "odp0003",
        PID_FORCE_POSITION_BLIND: "odp0004",
        PID_COVER_GROUP_INFO_MOVE_UP_DOWN: "odp0005",
        PID_COVER_GROUP_POSITION: "odp0006",
        PID_COVER_GROUP_TILT_POSITION: "odp0007",
        PID_COVER_GROUP_FORCE_POSITION_INFO: "odp0008",
    }
    return FahCoverGroup(
        client,
        {},
        "FFFF40010003",
        "ch0000",
        0x4001,
        "Süden",
        datapoints=datapoints,
        parameters={},
    )


def test_pairing_ids_for_cover_group():
    pairing_ids = FahCoverGroup.pairing_ids(0x4001)

    assert pairing_ids is not None
    assert PID_MOVE_UP_DOWN in pairing_ids["inputs"]
    assert PID_COVER_GROUP_POSITION in pairing_ids["outputs"]
    assert PID_SET_ABSOLUTE_POSITION_BLINDS in pairing_ids["inputs"]
    assert FahCoverGroup.pairing_ids(0x4000) is None


def test_supported_features():
    group = make_group()

    assert group.supports_position()
    assert group.supports_tilt_position()
    assert group.supports_stop()
    assert group.supports_forced_position()


@pytest.mark.asyncio
async def test_open_and_close_cover():
    group = make_group()

    await group.open_cover()
    await group.close_cover()

    assert group.client.commands == [
        ("FFFF40010003", "ch0000", "odp0000", "0"),
        ("FFFF40010003", "ch0000", "odp0000", "1"),
    ]


@pytest.mark.asyncio
async def test_stop_cover_only_when_moving():
    group = make_group()

    group.state = "2"
    await group.stop_cover()

    assert group.client.commands == [
        ("FFFF40010003", "ch0000", "odp0001", "1")
    ]

    group.state = "0"
    await group.stop_cover()

    assert len(group.client.commands) == 1


@pytest.mark.asyncio
async def test_set_cover_position_inverts_freeathome_value():
    group = make_group()

    await group.set_cover_position(75)

    assert group.client.commands == [
        ("FFFF40010003", "ch0000", "odp0002", "25")
    ]


@pytest.mark.asyncio
async def test_set_cover_tilt_position():
    group = make_group()

    await group.set_cover_tilt_position(60)

    assert group.client.commands == [
        ("FFFF40010003", "ch0000", "odp0003", "40")
    ]


@pytest.mark.asyncio
async def test_set_forced_cover_position():
    group = make_group()

    await group.set_forced_cover_position("closed")

    assert group.client.commands == [
        ("FFFF40010003", "ch0000", "odp0004", "3")
    ]


def test_update_datapoint_state():
    group = make_group()

    group.update_datapoint("odp0005", "2")

    assert group.state == "2"
    assert group.is_cover_opening()
    assert not group.is_cover_closing()


def test_update_position_uses_home_assistant_scale():
    group = make_group()

    group.update_datapoint("odp0006", "25")

    assert group.position == "75"
    assert group.get_cover_position() == 75
    assert not group.is_cover_closed()


def test_update_position_closed():
    group = make_group()

    group.update_datapoint("odp0006", "100")

    assert group.position == "0"
    assert group.is_cover_closed()


def test_update_tilt_position():
    group = make_group()

    group.update_datapoint("odp0007", "40")

    assert group.tilt_position == "60"
    assert group.get_cover_tilt_position() == 60


def test_update_forced_position():
    group = make_group()

    group.update_datapoint("odp0008", "3")

    assert group.forced_position == "3"
    assert group.get_forced_cover_position() == "closed"


def test_virtual_group_unique_id():
    group = make_group()

    assert group.unique_id == "sysap-test/FFFF40010003/ch0000"