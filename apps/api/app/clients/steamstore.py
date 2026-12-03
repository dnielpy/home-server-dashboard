"""Steam's public store, for the Steam page's search: storesearch to find games and appdetails for one game.

Neither needs a key nor anything of the user; the country and language are fixed. Steam throttles them (about 200
appdetails a few minutes per address), so the answers are kept a few minutes.
"""

import time
from typing import Any

import httpx
from fastapi import HTTPException

STORE_URL = "https://store.steampowered.com"
CACHE_SECONDS = 10 * 60
MAX_CACHED = 500
PARAMS = {"cc": "US", "l": "english"}


class SteamStore:
    def __init__(self) -> None:
        self.http: httpx.AsyncClient | None = None
        self._cache: dict[str, tuple[float, Any]] = {}

    def client(self) -> httpx.AsyncClient:
        if self.http is None:
            self.http = httpx.AsyncClient(
                base_url=STORE_URL, timeout=10, headers={"User-Agent": "home-server-dashboard"}
            )
        return self.http

    async def _get(self, path: str, **params: Any) -> Any:
        key = f"{path}?{sorted(params.items())}"
        cached = self._cache.get(key)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]
        try:
            response = await self.client().get(path, params={**PARAMS, **params})
        except httpx.HTTPError as err:
            raise HTTPException(status_code=502, detail=f"Could not reach the Steam store: {err!r}") from err
        if response.status_code == 429:
            raise HTTPException(status_code=503, detail="The Steam store asks to wait a bit: try again in a minute")
        if not response.is_success:
            raise HTTPException(status_code=502, detail=f"The Steam store answered {response.status_code}")
        try:
            body = response.json()
        except ValueError as err:
            raise HTTPException(status_code=502, detail="The Steam store did not answer with JSON") from err
        if len(self._cache) >= MAX_CACHED:
            self._cache.clear()
        self._cache[key] = (time.monotonic(), body)
        return body

    async def search(self, term: str) -> list[dict[str, Any]]:
        body = await self._get("/api/storesearch/", term=term)
        return [item for item in (body or {}).get("items", []) if item.get("type") == "app"]

    async def app(self, app_id: int) -> dict[str, Any] | None:
        body = await self._get("/api/appdetails", appids=str(app_id))
        entry = (body or {}).get(str(app_id)) or {}
        return entry.get("data") if entry.get("success") else None

    async def aclose(self) -> None:
        if self.http is not None:
            await self.http.aclose()
            self.http = None


STORE = SteamStore()
