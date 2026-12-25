"""Each channel as a calendar, so automations can start before a programme does."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_CHANNELS
from .coordinator import TvGuideEntry
from .entity import ChannelEntity
from .listings import Programme

PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: TvGuideEntry, add: AddEntitiesCallback) -> None:
    """One calendar for each channel."""
    add(ChannelCalendar(entry.runtime_data, c) for c in entry.options.get(CONF_CHANNELS, []))


class ChannelCalendar(ChannelEntity, CalendarEntity):
    """Two days of one channel."""

    _attr_translation_key = "guide"

    def _event(self, p: Programme) -> CalendarEvent:
        about = "\n\n".join(x for x in (p.episode, p.description) if x)
        return CalendarEvent(start=p.start, end=p.end, summary=p.title, description=about or None, location=self.channel["name"], uid=f"{p.channel}_{p.start:%Y%m%d%H%M}")

    @property
    def event(self) -> CalendarEvent | None:
        """What is on now, or else what comes next."""
        now, after = self.now_and_next
        return self._event(now or after) if now or after else None

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        return [self._event(p) for p in self.programmes if p.end > start_date and p.start < end_date]
