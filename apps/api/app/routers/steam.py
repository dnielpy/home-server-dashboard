from fastapi import APIRouter

from app.clients.upstream import UpstreamsDep
from app.config import get_settings
from app.schemas import SteamDownloadOut, SteamGameOut, SteamOut, UpstreamErrorOut

router = APIRouter(
    prefix="/steam",
    tags=["steam"],
    responses={502: {"model": UpstreamErrorOut, "description": "Game Center's engine did not answer"}},
)


def _art(item: dict, size: str) -> str | None:
    return (item.get("art") or {}).get(size)


@router.get(
    "",
    response_model=SteamOut,
    description=(
        "The Steam cache, from Game Center's engine: the games in the cache with when they were last updated, and the "
        "downloads running and queued (updates first) with their share downloaded."
    ),
)
async def steam(upstreams: UpstreamsDep) -> SteamOut:
    status = await upstreams.engine.get("/status")
    library = await upstreams.engine.get("/library")
    cached = sorted(
        (
            SteamGameOut(
                app_id=app["app_id"],
                name=app["name"],
                cover=_art(app, "cover"),
                header=_art(app, "header"),
                bytes=app.get("bytes"),
                updated_at=app.get("last_downloaded_at"),
            )
            for app in library.get("apps", [])
            if app.get("state") in ("up_to_date", "downloaded") or (app.get("last_downloaded_at") and app.get("app_id"))
        ),
        key=lambda game: game.name.lower(),
    )
    downloads = []
    current = status.get("current")
    if current and current.get("kind") in ("game", "update"):
        progress = (current.get("progress") or {}).get("current") or {}
        downloads.append(
            SteamDownloadOut(
                app_id=current.get("app_id"),
                name=current["name"],
                cover=_art(current, "cover"),
                header=_art(current, "header"),
                kind=current["kind"],
                state="running",
                percent=progress.get("percent"),
            )
        )
    for item in [*status.get("updates", []), *status.get("games", [])]:
        downloads.append(
            SteamDownloadOut(
                app_id=item.get("app_id"),
                name=item["name"],
                cover=_art(item, "cover"),
                header=_art(item, "header"),
                kind=item["kind"],
                state=item.get("status", "queued"),
                percent=None,
            )
        )
    return SteamOut(
        cached=cached,
        downloads=downloads,
        worker=status.get("worker", "idle"),
        game_center_url=get_settings().game_center_url,
    )
