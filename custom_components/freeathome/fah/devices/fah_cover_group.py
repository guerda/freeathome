import logging

from .fah_device import FahDevice
from ..const import (
        PID_MOVE_UP_DOWN,
        PID_ADJUST_UP_DOWN,
        PID_SET_ABSOLUTE_POSITION_BLINDS,
        PID_SET_ABSOLUTE_POSITION_SLATS,
        PID_FORCE_POSITION_BLIND,
        PID_INFO_MOVE_UP_DOWN,
        PID_CURRENT_ABSOLUTE_POSITION_BLINDS_PERCENTAGE,
        PID_CURRENT_ABSOLUTE_POSITION_SLATS_PERCENTAGE,
        PID_FORCE_POSITION_INFO,
    )

# Cover groups use dedicated aggregate-state pairing IDs in their channel XML.
# Commands use the standard cover IDs, while these IDs publish group state.
FUNCTION_ID_COVER_GROUP = 0x4001
PID_COVER_GROUP_INFO_MOVE_UP_DOWN = 0x0125
PID_COVER_GROUP_POSITION = 0x0126
PID_COVER_GROUP_TILT_POSITION = 0x0127
PID_COVER_GROUP_FORCE_POSITION_INFO = 0x0116

FORCE_POSITION_COMMANDS = {
        "none": "1",
        "open": "2",
        "closed": "3",
        }

FORCE_POSITION_STATES = {
        "0": "none",
        "2": "open",
        "3": "closed",
        }

LOG = logging.getLogger(__name__)


class FahCoverGroup(FahDevice):
    """Free@Home cover group represented as one Home Assistant cover."""

    state = None
    position = None
    tilt_position = None
    forced_position = None

    @staticmethod
    def pairing_ids(function_id=None):
        """Return the group command and aggregate-state pairing IDs.

        In the SysAP group channel, command datapoints are listed in
        ``inputs`` and aggregate state is published through ``outputs``.
        The separate 0125-0127/0116 IDs are specific to cover groups.
        """
        if function_id != FUNCTION_ID_COVER_GROUP:
            return None

        return {
                "inputs": [
                    PID_MOVE_UP_DOWN,
                    PID_ADJUST_UP_DOWN,
                    PID_SET_ABSOLUTE_POSITION_BLINDS,
                    PID_SET_ABSOLUTE_POSITION_SLATS,
                    PID_FORCE_POSITION_BLIND,
                    ],
                "outputs": [
                    PID_INFO_MOVE_UP_DOWN,
                    PID_CURRENT_ABSOLUTE_POSITION_BLINDS_PERCENTAGE,
                    PID_CURRENT_ABSOLUTE_POSITION_SLATS_PERCENTAGE,
                    PID_FORCE_POSITION_INFO,
                    PID_COVER_GROUP_INFO_MOVE_UP_DOWN,
                    PID_COVER_GROUP_POSITION,
                    PID_COVER_GROUP_TILT_POSITION,
                    PID_COVER_GROUP_FORCE_POSITION_INFO,
                    ],
                }

    def _state_pairing_id(self, standard_id, group_id):
        """Select the aggregate-state ID, preferring the group-specific one."""
        if group_id in self._datapoints:
            return group_id
        return standard_id

    def is_cover_closed(self):
        """Return whether the group is fully closed."""
        if self.supports_position() and self.position is not None:
            return int(self.position) == 0
        return None

    def is_cover_opening(self):
        """Return whether the group is opening."""
        return self.state == '2'

    def is_cover_closing(self):
        """Return whether the group is closing."""
        return self.state == '3'

    def get_cover_position(self):
        """Return the current cover position in Home Assistant's scale."""
        if self.supports_position() and self.position is not None:
            return int(self.position)

    def get_cover_tilt_position(self):
        """Return the current slat position in Home Assistant's scale."""
        if self.supports_tilt_position() and self.tilt_position is not None:
            return int(self.tilt_position)

    def get_forced_cover_position(self):
        """Return the current forced position, if supported."""
        if self.supports_forced_position():
            return FORCE_POSITION_STATES.get(self.forced_position)

    async def set_cover_position(self, position):
        """Set the group position (Free@Home's position scale is inverted)."""
        if PID_SET_ABSOLUTE_POSITION_BLINDS in self._datapoints:
            dp = self._datapoints[PID_SET_ABSOLUTE_POSITION_BLINDS]
            await self.client.set_datapoint(
                self.serialnumber, self.channel_id, dp, str(abs(100 - position))
            )

    async def set_cover_tilt_position(self, tilt_position):
        """Set the group's slat position."""
        if PID_SET_ABSOLUTE_POSITION_SLATS in self._datapoints:
            dp = self._datapoints[PID_SET_ABSOLUTE_POSITION_SLATS]
            await self.client.set_datapoint(
                self.serialnumber, self.channel_id, dp,
                str(abs(100 - tilt_position))
            )

    async def set_forced_cover_position(self, forced_position):
        """Set the group's forced position, when the group supports it."""
        if PID_FORCE_POSITION_BLIND in self._datapoints:
            dp = self._datapoints[PID_FORCE_POSITION_BLIND]
            if forced_position in FORCE_POSITION_COMMANDS:
                await self.client.set_datapoint(
                    self.serialnumber, self.channel_id, dp,
                    FORCE_POSITION_COMMANDS[forced_position]
                )

    async def open_cover(self):
        """Open every cover in the Free@Home group with one SysAP command."""
        dp = self._datapoints[PID_MOVE_UP_DOWN]
        await self.client.set_datapoint(
            self.serialnumber, self.channel_id, dp, '0'
        )

    async def close_cover(self):
        """Close every cover in the Free@Home group with one SysAP command."""
        dp = self._datapoints[PID_MOVE_UP_DOWN]
        await self.client.set_datapoint(
            self.serialnumber, self.channel_id, dp, '1'
        )

    async def stop_cover(self):
        """Stop the group if it is moving and exposes a stop datapoint."""
        if PID_ADJUST_UP_DOWN in self._datapoints and self.state in ('2', '3'):
            dp = self._datapoints[PID_ADJUST_UP_DOWN]
            await self.client.set_datapoint(
                self.serialnumber, self.channel_id, dp, '1'
            )

    def supports_position(self):
        """Return whether the group exposes an absolute cover position."""
        return PID_SET_ABSOLUTE_POSITION_BLINDS in self._datapoints

    def supports_tilt_position(self):
        """Return whether the group exposes an absolute slat position."""
        return PID_SET_ABSOLUTE_POSITION_SLATS in self._datapoints

    def supports_stop(self):
        """Return whether the group exposes a stop datapoint."""
        return PID_ADJUST_UP_DOWN in self._datapoints

    def supports_forced_position(self):
        """Return whether the group exposes forced positioning."""
        return PID_FORCE_POSITION_BLIND in self._datapoints

    def device_class(self):
        """Cover groups do not have a more specific Home Assistant class."""
        return None

    def update_datapoint(self, dp, value):
        """Update group state from SysAP datapoint notifications."""
        state_pid = self._state_pairing_id(
            PID_INFO_MOVE_UP_DOWN, PID_COVER_GROUP_INFO_MOVE_UP_DOWN
        )
        position_pid = self._state_pairing_id(
            PID_CURRENT_ABSOLUTE_POSITION_BLINDS_PERCENTAGE,
            PID_COVER_GROUP_POSITION,
        )
        tilt_pid = self._state_pairing_id(
            PID_CURRENT_ABSOLUTE_POSITION_SLATS_PERCENTAGE,
            PID_COVER_GROUP_TILT_POSITION,
        )
        force_pid = self._state_pairing_id(
            PID_FORCE_POSITION_INFO, PID_COVER_GROUP_FORCE_POSITION_INFO
        )

        if self._datapoints.get(state_pid) == dp:
            self.state = value
            LOG.info(
                "cover group %s (%s) dp %s state %s",
                self.name, self.lookup_key, dp, value
            )
        elif self._datapoints.get(position_pid) == dp:
            self.position = str(abs(100 - int(float(value))))
            LOG.info(
                "cover group %s (%s) dp %s position %s",
                self.name, self.lookup_key, dp, value
            )
        elif self._datapoints.get(tilt_pid) == dp:
            self.tilt_position = str(abs(100 - int(float(value))))
            LOG.info(
                "cover group %s (%s) dp %s tilt position %s",
                self.name, self.lookup_key, dp, value
            )
        elif self._datapoints.get(force_pid) == dp:
            self.forced_position = value
            LOG.info(
                "cover group %s (%s) dp %s forced position %s",
                self.name, self.lookup_key, dp, value
            )
        else:
            LOG.info(
                "cover group %s (%s) unknown dp %s value %s",
                self.name, self.lookup_key, dp, value
            )

    def update_parameter(self, param, value):
        LOG.debug("Not yet implemented")
