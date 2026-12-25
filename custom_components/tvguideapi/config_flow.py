"""Setting it up in Home Assistant: the key, then the channels."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_KEY
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    CountrySelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import ApiError, TvGuideApi
from .const import CONF_CHANNELS, DOMAIN

LINKS = {"account": "https://tvguideapi.com/account", "plans": "https://tvguideapi.com/pricing"}
KEY = {vol.Required(CONF_API_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}


def _why(e: ApiError) -> str:
    return "invalid_auth" if e.status == 401 else "too_many" if e.status == 429 else "cannot_connect"


async def _check(api: TvGuideApi) -> str | None:
    """What is wrong with a key, or None."""
    try:
        return "free_key" if await api.plan() == "free" else None
    except ApiError as e:
        return _why(e)


class Channels:
    """The two steps that find channels, used when it is first set up and again in its options."""

    api: TvGuideApi
    chosen: list[dict[str, Any]]
    found: dict[str, dict[str, Any]]

    async def async_step_find(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Part of a channel's name, and its country."""
        errors: dict[str, str] = {}
        given = user_input or {}
        if user_input is not None:
            try:
                rows = await self.api.search(given["name"].strip(), given.get("country"))
            except ApiError as e:
                errors["base"] = _why(e)
            else:
                self.found = {str(c["id"]): c for c in rows}
                if self.found:
                    return await self.async_step_pick()
                errors["name"] = "none_found"
        country = given.get("country") or self.hass.config.country  # type: ignore[attr-defined]
        return self.async_show_form(  # type: ignore[attr-defined, no-any-return]
            step_id="find", errors=errors, description_placeholders={"chosen": ", ".join(c["name"] for c in self.chosen) or "-"},
            data_schema=vol.Schema({
                vol.Required("name", default=given.get("name", vol.UNDEFINED)): TextSelector(),
                vol.Optional("country", description={"suggested_value": country}): CountrySelector(),
            }),
        )

    async def async_step_pick(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The channels that fit, to choose from."""
        errors: dict[str, str] = {}
        if user_input is not None:
            held = {c["id"] for c in self.chosen}
            self.chosen += [{"id": i, "name": str(self.found[i].get("name") or i), "logo": self.found[i].get("logo")} for i in user_input.get(CONF_CHANNELS, []) if i not in held]
            if user_input.get("more"):
                return await self.async_step_find()
            if self.chosen:
                return self.async_done()
            errors["base"] = "none_chosen"
        options = [SelectOptionDict(value=i, label=" · ".join(str(x) for x in (c.get("name") or i, c.get("country")) if x)) for i, c in self.found.items()]
        return self.async_show_form(  # type: ignore[attr-defined, no-any-return]
            step_id="pick", errors=errors,
            data_schema=vol.Schema({
                vol.Optional(CONF_CHANNELS, default=[]): SelectSelector(SelectSelectorConfig(options=options, multiple=True, mode=SelectSelectorMode.LIST)),
                vol.Optional("more", default=False): bool,
            }),
        )

    @callback
    def async_done(self) -> ConfigFlowResult:
        raise NotImplementedError


class TvGuideConfigFlow(Channels, ConfigFlow, domain=DOMAIN):
    """The first time, or when the key stops working."""

    VERSION = 1

    def __init__(self) -> None:
        self.chosen = []
        self.found = {}
        self.key = ""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TvGuideOptionsFlow()

    async def _key(self, key: str) -> str | None:
        self.key = key.strip()
        self.api = TvGuideApi(async_get_clientsession(self.hass), self.key)
        return await _check(self.api)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._async_abort_entries_match({CONF_API_KEY: user_input[CONF_API_KEY].strip()})
            if not (wrong := await self._key(user_input[CONF_API_KEY])):
                return await self.async_step_find()
            errors["base"] = wrong
        return self.async_show_form(step_id="user", data_schema=vol.Schema(KEY), errors=errors, description_placeholders=LINKS)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if not (wrong := await self._key(user_input[CONF_API_KEY])):
                return self.async_update_reload_and_abort(self._get_reauth_entry(), data_updates={CONF_API_KEY: self.key})
            errors["base"] = wrong
        return self.async_show_form(step_id="reauth_confirm", data_schema=vol.Schema(KEY), errors=errors, description_placeholders=LINKS)

    @callback
    def async_done(self) -> ConfigFlowResult:
        return self.async_create_entry(title="TV Guide", data={CONF_API_KEY: self.key}, options={CONF_CHANNELS: self.chosen})


class TvGuideOptionsFlow(Channels, OptionsFlow):
    """Adding and removing channels later."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self.chosen = [dict(c) for c in self.config_entry.options.get(CONF_CHANNELS, [])]
        self.found = {}
        self.api = TvGuideApi(async_get_clientsession(self.hass), self.config_entry.data[CONF_API_KEY])
        return self.async_show_menu(step_id="init", menu_options=["find", "remove"])

    async def async_step_remove(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self.chosen = [c for c in self.chosen if c["id"] not in user_input[CONF_CHANNELS]]
            return self.async_done()
        options = [SelectOptionDict(value=c["id"], label=c["name"]) for c in self.chosen]
        return self.async_show_form(step_id="remove", data_schema=vol.Schema({
            vol.Optional(CONF_CHANNELS, default=[]): SelectSelector(SelectSelectorConfig(options=options, multiple=True, mode=SelectSelectorMode.LIST)),
        }))

    @callback
    def async_done(self) -> ConfigFlowResult:
        return self.async_create_entry(data={CONF_CHANNELS: self.chosen})
