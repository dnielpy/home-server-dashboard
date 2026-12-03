from typing import Any

from fastapi import HTTPException

from app.clients.upstream import Upstream, UpstreamError
from app.schemas import SteamAppsOut, SteamCacheStatsOut, SteamPrefillLogOut, SteamStatusOut

# The agent's answers when steam-cache is not installed (404), Steam is not logged in yet (409) or the prefill failed to
# answer (502): the page shows their detail
PASSED_THROUGH = {404, 409, 502}
# select-apps status asks Steam for every game's manifests
APPS_TIMEOUT_SECONDS = 270


async def _call(upstream: Upstream, method: str, path: str, timeout: float | None = None, **params: Any) -> Any:
    try:
        if method == "GET":
            return await upstream.get(path, timeout=timeout, **params)
        return await upstream.post(path)
    except UpstreamError as err:
        if err.status in PASSED_THROUGH:
            raise HTTPException(status_code=err.status, detail=err.reason) from err
        raise


async def status(upstream: Upstream) -> SteamStatusOut:
    return SteamStatusOut.model_validate(await _call(upstream, "GET", "/steam/status"))


async def start_prefill(upstream: Upstream) -> None:
    await _call(upstream, "POST", "/steam/prefill/run")


async def prefill_log(upstream: Upstream, lines: int) -> SteamPrefillLogOut:
    return SteamPrefillLogOut.model_validate(await _call(upstream, "GET", "/steam/prefill/log", lines=lines))


async def apps(upstream: Upstream, fresh: bool) -> SteamAppsOut:
    body = await _call(upstream, "GET", "/steam/apps", timeout=APPS_TIMEOUT_SECONDS, fresh="true" if fresh else None)
    return SteamAppsOut.model_validate(body)


async def cache_stats(upstream: Upstream) -> SteamCacheStatsOut:
    return SteamCacheStatsOut.model_validate(await _call(upstream, "GET", "/steam/cache/stats"))
