from typing import Any

from pydantic import BaseModel

from app.clients.upstream import Upstream

PACKAGE_FIELDS = {
    "bytesLoaded": True, "bytesTotal": True, "finished": True, "enabled": True, "running": True, "status": True,
}


class DownloaderStatus(BaseModel):
    running: bool = False
    pause: bool = False
    limit: bool = False
    limitspeed: float = 0
    speed: float = 0
    download_current: int = 0
    download_complete: int = 0


class DownloaderPackage(BaseModel):
    name: str = ""
    bytesLoaded: int = 0
    bytesTotal: int = 0
    finished: bool = False
    enabled: bool = True
    running: bool = False
    status: str | None = None


async def _call(downloader: Upstream, path: str, *params: Any) -> Any:
    body = await downloader.post("/api/jd", json={"path": path, "params": list(params)})
    return body.get("data") if isinstance(body, dict) else None


async def status(downloader: Upstream) -> DownloaderStatus:
    return DownloaderStatus.model_validate(await _call(downloader, "toolbar/getStatus"))


async def packages(downloader: Upstream) -> list[DownloaderPackage]:
    found = await _call(downloader, "downloadsV2/queryPackages", PACKAGE_FIELDS)
    return [DownloaderPackage.model_validate(item) for item in found or []]
