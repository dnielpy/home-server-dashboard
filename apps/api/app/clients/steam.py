from typing import Any

from fastapi import HTTPException

from app.clients.upstream import Upstream, UpstreamError
from app.schemas import (
    SteamAppsOut,
    SteamAutoUpdateOut,
    SteamCacheStatsOut,
    SteamHistoryOut,
    SteamPrefillLogOut,
    SteamSelectionOut,
    SteamStatusOut,
)

# The agent's answers when steam-cache is not installed (404), something cannot be done now (409: not logged in to
# Steam, already running, no games chosen) or a bad id (400): the page shows their detail
PASSED_THROUGH = {400, 404, 409, 502}


async def _call(upstream: Upstream, method: str, path: str, **params: Any) -> Any:
    try:
        if method == "GET":
            return await upstream.get(path, **params)
        return await upstream.post(path, **params)
    except UpstreamError as err:
        if err.status in PASSED_THROUGH:
            raise HTTPException(status_code=err.status, detail=err.reason) from err
        raise


async def status(upstream: Upstream) -> SteamStatusOut:
    return SteamStatusOut.model_validate(await _call(upstream, "GET", "/steam/status"))


async def start_prefill(upstream: Upstream, app_ids: list[int]) -> None:
    await _call(upstream, "POST", "/steam/prefill/run", app_id=app_ids or None)


async def cancel_prefill(upstream: Upstream) -> None:
    await _call(upstream, "POST", "/steam/prefill/cancel")


async def resume_prefill(upstream: Upstream) -> None:
    await _call(upstream, "POST", "/steam/prefill/resume")


async def scan(upstream: Upstream) -> None:
    await _call(upstream, "POST", "/steam/scan")


async def prefill_log(upstream: Upstream, lines: int) -> SteamPrefillLogOut:
    return SteamPrefillLogOut.model_validate(await _call(upstream, "GET", "/steam/prefill/log", lines=lines))


async def history(upstream: Upstream) -> SteamHistoryOut:
    return SteamHistoryOut.model_validate(await _call(upstream, "GET", "/steam/history"))


async def apps(upstream: Upstream) -> SteamAppsOut:
    return SteamAppsOut.model_validate(await _call(upstream, "GET", "/steam/apps"))


async def set_selection(upstream: Upstream, app_ids: list[int]) -> SteamSelectionOut:
    body = await _call(upstream, "POST", "/steam/selection", app_id=app_ids or None)
    return SteamSelectionOut.model_validate(body)


async def cache_stats(upstream: Upstream) -> SteamCacheStatsOut:
    return SteamCacheStatsOut.model_validate(await _call(upstream, "GET", "/steam/cache/stats"))


async def auto_update(upstream: Upstream) -> SteamAutoUpdateOut:
    return SteamAutoUpdateOut.model_validate(await _call(upstream, "GET", "/steam/auto-update"))


async def set_auto_update(upstream: Upstream, enabled: bool | None, interval_minutes: int | None) -> SteamAutoUpdateOut:
    params = {
        "enabled": None if enabled is None else ("true" if enabled else "false"),
        "interval_minutes": interval_minutes,
    }
    return SteamAutoUpdateOut.model_validate(await _call(upstream, "POST", "/steam/auto-update", **params))


async def check_now(upstream: Upstream) -> None:
    await _call(upstream, "POST", "/steam/auto-update/check")
