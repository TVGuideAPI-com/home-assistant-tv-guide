"""The calls this integration makes to the TV Guide API."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

import aiohttp

BASE_URL = "https://api.tvguideapi.com/v1"
CHANNELS_A_CALL = 20


class ApiError(Exception):
    """The API said no, or could not be reached. ``status`` is 0 when no answer came."""

    def __init__(self, message: str, status: int = 0, code: str = "no_answer") -> None:
        super().__init__(message)
        self.status = status
        self.code = code


class TvGuideApi:
    """One key's way to the API."""

    def __init__(self, session: aiohttp.ClientSession, key: str, base_url: str = BASE_URL) -> None:
        self._session = session
        self._key = key
        self._base = base_url.rstrip("/")

    async def _get(self, path: str, **params: Any) -> Any:
        try:
            async with self._session.get(
                f"{self._base}{path}",
                params={k: str(v) for k, v in params.items() if v is not None},
                headers={"Authorization": f"Bearer {self._key}", "Accept": "application/json"},
                timeout=aiohttp.ClientTimeout(total=45),
            ) as answer:
                status = answer.status
                try:
                    body = await answer.json(content_type=None)
                except ValueError:
                    body = None
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as e:
            raise ApiError(f"The TV Guide API could not be reached: {type(e).__name__}") from e
        if status != 200:
            error = body.get("error") if isinstance(body, dict) else None
            error = error if isinstance(error, dict) else {}
            raise ApiError(str(error.get("message") or f"The TV Guide API answered HTTP {status}."), status, str(error.get("code") or f"http_{status}"))
        if not isinstance(body, dict) or "data" not in body:
            raise ApiError("The TV Guide API sent an answer that could not be read.", status, "bad_answer")
        return body["data"]

    async def plan(self) -> str:
        """The key's plan, such as ``free`` or ``live``."""
        data = await self._get("/usage", days=1)
        return str(data.get("plan") or "") if isinstance(data, dict) else ""

    async def search(self, name: str, country: str | None) -> list[dict[str, Any]]:
        """Channels by name."""
        data = await self._get("/channels/search", q=name, country=country or None, limit=30)
        return [c for c in data if isinstance(c, dict) and c.get("id")] if isinstance(data, list) else []

    async def channel(self, channel_id: str) -> dict[str, Any]:
        """One channel."""
        data = await self._get(f"/channels/{quote(channel_id, safe='')}")
        return data if isinstance(data, dict) else {}

    async def guide(self, channels: list[str], ahead: timedelta) -> list[dict[str, Any]]:
        """The listings of these channels, from a few hours back so what is on now is there."""
        now = datetime.now(timezone.utc)
        start, end = ((now + d).strftime("%Y-%m-%dT%H:%M:%SZ") for d in (timedelta(hours=-6), ahead))
        found: list[dict[str, Any]] = []
        for i in range(0, len(channels), CHANNELS_A_CALL):
            data = await self._get("/guide", channels=",".join(channels[i : i + CHANNELS_A_CALL]), **{"from": start, "to": end})
            found += [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []
        return found
