"""Reads the guide every few hours. What is on now comes from what is already here, so it costs no calls."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ApiError, TvGuideApi
from .const import AGAIN, AHEAD, CONF_CHANNELS, DOMAIN, EVERY, LOGGER
from .listings import Programme, by_channel

type TvGuideEntry = ConfigEntry[TvGuideCoordinator]


class TvGuideCoordinator(DataUpdateCoordinator[dict[str, list[Programme]]]):
    """The listings of the chosen channels."""

    config_entry: TvGuideEntry

    def __init__(self, hass: HomeAssistant, entry: TvGuideEntry) -> None:
        super().__init__(hass, LOGGER, config_entry=entry, name=DOMAIN, update_interval=EVERY)
        self.api = TvGuideApi(async_get_clientsession(hass), entry.data[CONF_API_KEY])

    async def _async_update_data(self) -> dict[str, list[Programme]]:
        ids = [c["id"] for c in self.config_entry.options.get(CONF_CHANNELS, [])]
        try:
            rows = await self.api.guide(ids, AHEAD) if ids else []
        except ApiError as e:
            if e.status == 401:
                raise ConfigEntryAuthFailed(str(e)) from e
            self.update_interval = AGAIN if e.status == 0 or e.status >= 500 else EVERY
            raise UpdateFailed(str(e)) from e
        self.update_interval = EVERY
        return by_channel(rows)
