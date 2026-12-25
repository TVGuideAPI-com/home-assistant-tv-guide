"""TV Guide: what is on now and next, and a calendar for each channel."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_CHANNELS
from .coordinator import TvGuideCoordinator, TvGuideEntry

PLATFORMS = [Platform.CALENDAR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: TvGuideEntry) -> bool:
    """Reads the guide, then adds a sensor and a calendar for each channel."""
    coordinator = TvGuideCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    # A channel that was taken off the list takes its entities with it.
    keep = {f"{entry.entry_id}_{c['id']}" for c in entry.options.get(CONF_CHANNELS, [])}
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id not in keep:
            registry.async_remove(entity.entity_id)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_changed))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TvGuideEntry) -> bool:
    """Takes everything out again."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _changed(hass: HomeAssistant, entry: TvGuideEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
