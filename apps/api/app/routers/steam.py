from typing import Annotated

from fastapi import APIRouter, Query, status

from app.clients import steam
from app.clients.upstream import UpstreamsDep
from app.schemas import (
    SteamAppsOut,
    SteamAutoUpdateIn,
    SteamAutoUpdateOut,
    SteamCacheStatsOut,
    SteamHistoryOut,
    SteamPrefillLogOut,
    SteamRunIn,
    SteamSelectionIn,
    SteamSelectionOut,
    SteamStatusOut,
    UpstreamErrorOut,
)

router = APIRouter(
    prefix="/steam",
    tags=["steam"],
    responses={
        404: {"description": "steam-cache is not installed on the server"},
        502: {"model": UpstreamErrorOut, "description": "The agent on the server did not answer"},
    },
)

CANNOT_NOW = {409: {"description": "Not logged in to Steam, a run is already going, or no games are chosen"}}


@router.get(
    "/status",
    response_model=SteamStatusOut,
    description=(
        "The Steam cache (Lancache) on the server: its size against its limit, the disk's free space, its container, "
        "the prefill's last run and, while one runs, its progress: the game it is on, its share downloaded, the "
        "queue, the speed and the time left."
    ),
)
async def steam_status(upstreams: UpstreamsDep) -> SteamStatusOut:
    return await steam.status(upstreams.agent)


@router.post(
    "/prefill/run",
    status_code=status.HTTP_202_ACCEPTED,
    responses=CANNOT_NOW,
    description="Starts downloading every chosen game through the cache, or only `app_ids`, in the background.",
)
async def run_prefill(upstreams: UpstreamsDep, body: SteamRunIn | None = None) -> None:
    await steam.start_prefill(upstreams.agent, body.app_ids if body else [])


@router.post(
    "/prefill/cancel",
    status_code=status.HTTP_202_ACCEPTED,
    responses={409: {"description": "Nothing is running nor waiting to resume"}},
    description="Stops the running download or scan, or a stopped download's wait to resume: it is not resumed.",
)
async def cancel_prefill(upstreams: UpstreamsDep) -> None:
    await steam.cancel_prefill(upstreams.agent)


@router.post(
    "/prefill/resume",
    status_code=status.HTTP_202_ACCEPTED,
    responses={409: {"description": "Nothing is waiting to resume, or something runs"}},
    description="Resumes now a stopped download that waits for internet or a retry.",
)
async def resume_prefill(upstreams: UpstreamsDep) -> None:
    await steam.resume_prefill(upstreams.agent)


@router.post(
    "/scan",
    status_code=status.HTTP_202_ACCEPTED,
    responses=CANNOT_NOW,
    description="Reads the Steam library and what each game needs downloading, without downloading (about 2 min).",
)
async def scan(upstreams: UpstreamsDep) -> None:
    await steam.scan(upstreams.agent)


@router.get(
    "/prefill/log",
    response_model=SteamPrefillLogOut,
    description="The last `lines` lines of the latest run's log.",
)
async def prefill_log(upstreams: UpstreamsDep, lines: Annotated[int, Query(ge=1, le=2000)] = 200) -> SteamPrefillLogOut:
    return await steam.prefill_log(upstreams.agent, lines)


@router.get(
    "/history",
    response_model=SteamHistoryOut,
    description="The last runs, newest first: what each did with each game, how it ended and how long it took.",
)
async def history(upstreams: UpstreamsDep) -> SteamHistoryOut:
    return await steam.history(upstreams.agent)


@router.get(
    "/apps",
    response_model=SteamAppsOut,
    description=(
        "The Steam library as of the last scan: each game with whether it is chosen, its download size, whether the "
        "cache has its latest version and when it was last downloaded."
    ),
)
async def apps(upstreams: UpstreamsDep) -> SteamAppsOut:
    return await steam.apps(upstreams.agent)


@router.put(
    "/selection",
    response_model=SteamSelectionOut,
    responses={409: {"description": "A download of some games is running"}},
    description="Sets the chosen games (the prefill's selectedAppsToPrefill.json) to exactly `app_ids`.",
)
async def set_selection(body: SteamSelectionIn, upstreams: UpstreamsDep) -> SteamSelectionOut:
    return await steam.set_selection(upstreams.agent, body.app_ids)


@router.get(
    "/cache/stats",
    response_model=SteamCacheStatsOut,
    description=(
        "What the PCs got from the cache (hits) and from the internet (misses) in the last 24 hours and 7 days, and "
        "what the prefill downloaded."
    ),
)
async def cache_stats(upstreams: UpstreamsDep) -> SteamCacheStatsOut:
    return await steam.cache_stats(upstreams.agent)


@router.get(
    "/auto-update",
    response_model=SteamAutoUpdateOut,
    description="Whether the chosen games' updates are downloaded on their own, how often it checks, and the last check.",
)
async def auto_update(upstreams: UpstreamsDep) -> SteamAutoUpdateOut:
    return await steam.auto_update(upstreams.agent)


@router.put(
    "/auto-update",
    response_model=SteamAutoUpdateOut,
    description="Turns the auto-update on or off and sets how often it checks (15 to 1440 minutes).",
)
async def set_auto_update(body: SteamAutoUpdateIn, upstreams: UpstreamsDep) -> SteamAutoUpdateOut:
    return await steam.set_auto_update(upstreams.agent, body.enabled, body.interval_minutes)


@router.post(
    "/auto-update/check",
    status_code=status.HTTP_202_ACCEPTED,
    responses={409: {"description": "Not logged in to Steam, or a check is already going on"}},
    description="Checks the chosen games for updates now (a scan, about 2 minutes), and downloads them if it is on.",
)
async def check_now(upstreams: UpstreamsDep) -> None:
    await steam.check_now(upstreams.agent)
