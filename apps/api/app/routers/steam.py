from typing import Annotated

from fastapi import APIRouter, Query, status

from app.clients import steam
from app.clients.upstream import UpstreamsDep
from app.schemas import SteamAppsOut, SteamCacheStatsOut, SteamPrefillLogOut, SteamStatusOut, UpstreamErrorOut

router = APIRouter(
    prefix="/steam",
    tags=["steam"],
    responses={
        404: {"description": "steam-cache is not installed on the server"},
        502: {"model": UpstreamErrorOut, "description": "The agent on the server did not answer"},
    },
)

NOT_LOGGED_IN = {409: {"description": "Steam is not logged in in the prefill yet"}}


@router.get(
    "/status",
    response_model=SteamStatusOut,
    description=(
        "The Steam cache (Lancache) on the server: its size against its limit, the disk's free space, its container, "
        "and the prefill's last download and whether one is running."
    ),
)
async def steam_status(upstreams: UpstreamsDep) -> SteamStatusOut:
    return await steam.status(upstreams.agent)


@router.post(
    "/prefill/run",
    status_code=status.HTTP_202_ACCEPTED,
    responses=NOT_LOGGED_IN,
    description="Starts the prefill now in the background; it does nothing if one is already running.",
)
async def run_prefill(upstreams: UpstreamsDep) -> None:
    await steam.start_prefill(upstreams.agent)


@router.get(
    "/prefill/log",
    response_model=SteamPrefillLogOut,
    description="The last `lines` lines of the latest prefill's log.",
)
async def prefill_log(upstreams: UpstreamsDep, lines: Annotated[int, Query(ge=1, le=2000)] = 200) -> SteamPrefillLogOut:
    return await steam.prefill_log(upstreams.agent, lines)


@router.get(
    "/apps",
    response_model=SteamAppsOut,
    responses=NOT_LOGGED_IN,
    description=(
        "The games chosen for the prefill and their download size, asked to Steam (slow, up to some minutes; the "
        "agent keeps the answer 10 minutes unless `fresh`)."
    ),
)
async def apps(upstreams: UpstreamsDep, fresh: bool = False) -> SteamAppsOut:
    return await steam.apps(upstreams.agent, fresh)


@router.get(
    "/cache/stats",
    response_model=SteamCacheStatsOut,
    description="Requests served from the cache (hits) and from the internet (misses) in the last 24 hours and 7 days.",
)
async def cache_stats(upstreams: UpstreamsDep) -> SteamCacheStatsOut:
    return await steam.cache_stats(upstreams.agent)
