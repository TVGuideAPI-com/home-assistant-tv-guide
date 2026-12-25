"""What is on now, for each channel."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_CHANNELS
from .coordinator import TvGuideEntry
from .entity import ChannelEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: TvGuideEntry, add: AddEntitiesCallback) -> None:
    """One sensor for each channel."""
    add(NowSensor(entry.runtime_data, c) for c in entry.options.get(CONF_CHANNELS, []))


class NowSensor(ChannelEntity, SensorEntity):
    """The title of what is on now. What comes next is in its attributes."""

    _attr_translation_key = "now"
    # Long texts that change all day would only fill the history.
    _unrecorded_attributes = frozenset({"description", "episode", "next_title", "next_episode", "next_start", "start", "end", "new", "repeat"})

    @property
    def native_value(self) -> str | None:
        now = self.now_and_next[0]
        return now.title[:255] if now else None

    @property
    def entity_picture(self) -> str | None:
        now = self.now_and_next[0]
        return (now.image if now else None) or self.channel.get("logo")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        now, after = self.now_and_next
        return {
            "channel_id": self.channel["id"],
            "start": now.start if now else None, "end": now.end if now else None,
            "episode": now.episode if now else None, "description": now.description if now else None,
            "new": now.new if now else None, "repeat": now.repeat if now else None,
            "next_title": after.title if after else None, "next_episode": after.episode if after else None, "next_start": after.start if after else None,
        }
