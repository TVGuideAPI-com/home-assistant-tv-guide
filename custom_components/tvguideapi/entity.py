"""What the sensor and the calendar of a channel share."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import TvGuideCoordinator
from .listings import Programme, next_change, on_at


class ChannelEntity(CoordinatorEntity[TvGuideCoordinator]):
    """One channel. It writes itself again the moment a programme starts or ends."""

    _attr_has_entity_name = True
    _attr_attribution = "Listings from tvguideapi.com"

    def __init__(self, coordinator: TvGuideCoordinator, channel: dict[str, Any]) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.channel = channel
        self._attr_unique_id = f"{entry.entry_id}_{channel['id']}"
        self._attr_name = channel["name"]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name="TV Guide", entry_type=DeviceEntryType.SERVICE, configuration_url="https://tvguideapi.com/account",
        )
        self._stop: CALLBACK_TYPE | None = None

    @property
    def programmes(self) -> list[Programme]:
        return (self.coordinator.data or {}).get(self.channel["id"], [])

    @property
    def now_and_next(self) -> tuple[Programme | None, Programme | None]:
        return on_at(self.programmes, dt_util.utcnow())

    @property
    def available(self) -> bool:
        """Listings read earlier still hold when one read fails, until they run out."""
        return self.coordinator.last_update_success or any(self.now_and_next)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._wait()

    async def async_will_remove_from_hass(self) -> None:
        self._forget()
        await super().async_will_remove_from_hass()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._wait()
        super()._handle_coordinator_update()

    @callback
    def _forget(self) -> None:
        if self._stop:
            self._stop()
            self._stop = None

    @callback
    def _wait(self) -> None:
        """Comes back when what is on changes."""
        self._forget()
        if at := next_change(self.programmes, dt_util.utcnow()):
            self._stop = async_track_point_in_utc_time(self.hass, self._now, at)

    @callback
    def _now(self, _: datetime) -> None:
        self._stop = None
        self._wait()
        self.async_write_ha_state()
