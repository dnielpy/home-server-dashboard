from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status

from app.clients import steam
from app.clients.steamstore import STORE
from app.clients.upstream import UpstreamError, UpstreamsDep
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
    SteamStoreAppOut,
    SteamStoreItemOut,
    SteamStorePriceOut,
    SteamStoreSearchOut,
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
    responses={409: {"description": "Nothing is running"}},
    description="Stops the running download or scan.",
)
async def cancel_prefill(upstreams: UpstreamsDep) -> None:
    await steam.cancel_prefill(upstreams.agent)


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


async def _library(upstreams) -> tuple[set[int], set[int]]:
    """The account's apps and the chosen ones; empty when the agent cannot tell, so the store still answers."""
    try:
        library = await steam.apps(upstreams.agent)
    except (UpstreamError, HTTPException):
        return set(), set()
    return set(library.owned_ids), set(library.selected_ids)


def _price(item: dict) -> SteamStorePriceOut | None:
    price = item.get("price")
    if not price:
        return None
    return SteamStorePriceOut(
        currency=price.get("currency", "USD"),
        initial=price.get("initial", price.get("final", 0)),
        final=price.get("final", 0),
        discount_percent=price.get("discount_percent", 0),
    )


@router.get(
    "/store/search",
    response_model=SteamStoreSearchOut,
    responses={502: {"description": "The Steam store did not answer"}},
    description="Searches the Steam store (up to 10 games) and marks the ones the account owns and the chosen ones.",
)
async def store_search(
    upstreams: UpstreamsDep, term: Annotated[str, Query(min_length=1, max_length=100)]
) -> SteamStoreSearchOut:
    items = await STORE.search(term.strip())
    owned, selected = await _library(upstreams)
    return SteamStoreSearchOut(
        term=term,
        items=[
            SteamStoreItemOut(
                app_id=item["id"],
                name=item.get("name", ""),
                image=item.get("tiny_image"),
                price=_price(item),
                platforms=item.get("platforms") or {},
                owned=item["id"] in owned,
                selected=item["id"] in selected,
            )
            for item in items
            if isinstance(item.get("id"), int)
        ],
    )


@router.get(
    "/store/app/{app_id}",
    response_model=SteamStoreAppOut,
    responses={404: {"description": "The store has no such app"}},
    description="One game's store page: cover, price, whether it is free, platforms and short description.",
)
async def store_app(upstreams: UpstreamsDep, app_id: Annotated[int, Path(ge=1)]) -> SteamStoreAppOut:
    data = await STORE.app(app_id)
    if not data:
        raise HTTPException(status_code=404, detail="The Steam store has no such app")
    owned, selected = await _library(upstreams)
    price = data.get("price_overview") or {}
    return SteamStoreAppOut(
        app_id=app_id,
        name=data.get("name", ""),
        type=data.get("type", "game"),
        is_free=bool(data.get("is_free")),
        header_image=data.get("header_image"),
        short_description=data.get("short_description", ""),
        price=price.get("final_formatted"),
        discount_percent=price.get("discount_percent", 0),
        platforms=data.get("platforms") or {},
        release_date=(data.get("release_date") or {}).get("date"),
        genres=[genre.get("description", "") for genre in data.get("genres") or []],
        developers=data.get("developers") or [],
        owned=app_id in owned,
        selected=app_id in selected,
        store_url=f"https://store.steampowered.com/app/{app_id}",
    )
