import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

BatteryState = Literal["full", "charging", "discharging", "idle", "unknown"]


class UpstreamErrorOut(BaseModel):
    detail: str
    source: str


class SourceStatusOut(BaseModel):
    source: Literal["bluetti", "homenet", "localtube"]
    up: bool
    # When it came up or went down; the first check after this API started when it has not changed since
    since: datetime
    detail: str | None


class PowerPeriodOut(BaseModel):
    start: datetime
    end: datetime
    receiving_ac: bool


class PowerOut(BaseModel):
    hours: float
    with_power_hours: float
    without_power_hours: float
    receiving_ac: bool | None
    outage_ongoing: bool
    periods: list[PowerPeriodOut]


class BatteryOut(BaseModel):
    soc: int | None
    state: BatteryState
    load_w: float | None
    reserve_percent: float
    # When the battery reaches the reserve level while discharging, or 100 % while charging
    eta: datetime | None
    hours_left: float | None
    eta_kind: Literal["reserve", "full"] | None


class BatteryHistoryPointOut(BaseModel):
    at: datetime
    soc: int | None
    load_w: float | None


class BatteryHistoryOut(BaseModel):
    hours: float
    points: list[BatteryHistoryPointOut]


class NetworkSpeedOut(BaseModel):
    measured_at: datetime
    rx_bytes_per_second: int
    tx_bytes_per_second: int


class TopDeviceOut(BaseModel):
    mac: str
    name: str
    down_bytes: int
    up_bytes: int


class BandwidthHourOut(BaseModel):
    start: datetime
    rx_bytes: int
    tx_bytes: int


class NetworkUsageOut(BaseModel):
    hours: float
    total_rx_bytes: int
    total_tx_bytes: int
    top_device: TopDeviceOut | None
    hourly: list[BandwidthHourOut]


class SpeedTestOut(BaseModel):
    measured_at: datetime
    download_mbps: float
    ping_ms: float | None


class DownloadOut(BaseModel):
    id: uuid.UUID
    title: str | None
    status: str
    progress: float
    speed: str | None
    eta: str | None


class DownloadsOut(BaseModel):
    count: int
    items: list[DownloadOut]


class WatchTimeOut(BaseModel):
    profile_id: uuid.UUID
    name: str
    seconds: float


class LocalTubeOut(BaseModel):
    downloading: DownloadsOut
    watch_time: list[WatchTimeOut]


# The server itself, as the agent reads it from /proc and the filesystems


class MemoryOut(BaseModel):
    total_bytes: int
    used_bytes: int
    available_bytes: int
    percent: float


class DiskOut(BaseModel):
    name: Literal["system", "external"]
    mount: str
    total_bytes: int
    used_bytes: int
    available_bytes: int
    percent: float


class SystemNetworkOut(BaseModel):
    # The interface of the default route; None away from Linux
    interface: str | None
    # Over the last second; None until the agent has two readings to compare
    rx_bytes_per_second: float | None
    tx_bytes_per_second: float | None
    # Since the agent started counting, across reboots of the server
    total_rx_bytes: int
    total_tx_bytes: int


class TrafficPointOut(BaseModel):
    at: datetime
    rx_bytes_per_second: float | None
    tx_bytes_per_second: float | None


class LastShutdownOut(BaseModel):
    # When the boot before this one wrote its last line to the journal
    at: datetime
    # True when systemd shut it down (a restart or a power off), False when it was cut off (the power went, it hung)
    clean: bool


class BootOut(BaseModel):
    # None away from Linux
    booted_at: datetime | None
    # None when the agent cannot read the journal or there was no boot before
    last_shutdown: LastShutdownOut | None


class SystemOut(BaseModel):
    updated_at: datetime
    # Over the last second; None until the agent has two readings to compare
    cpu_percent: float | None
    # None away from Linux, where there is no /proc/meminfo
    memory: MemoryOut | None
    # The system disk, and the external one while it is mounted
    disks: list[DiskOut]
    network: SystemNetworkOut
    # None from an agent older than this field
    boot: BootOut | None = None


class SystemTrafficOut(BaseModel):
    interval_minutes: int
    points: list[TrafficPointOut]


# Management: the projects on the server and their updates, as the agent reports them. Times as Unix seconds.

FetchState = Literal["pending", "ok", "err", "noup"]


class AgentInfoOut(BaseModel):
    user: str
    host: str
    # The folder with the projects, as ~/home-server
    root: str


class ServicePortOut(BaseModel):
    # The compose service that publishes it
    service: str
    port: int


class ServiceStatusOut(BaseModel):
    # False when the project never had containers, None when Docker could not be asked
    deployed: bool | None
    up: bool
    # When the last container came up, or the last one stopped
    since: datetime | None
    detail: str | None
    # The host ports its containers publish, to open them in the browser
    ports: list[ServicePortOut] = []


ContainerAction = Literal["stop", "start", "restart"]
PowerAction = Literal["reboot", "poweroff"]


class ContainerActionOut(BaseModel):
    # The last stop, start or restart of its containers from the dashboard
    name: ContainerAction
    state: Literal["pending", "ok", "err"]
    error: str | None


class ProjectOut(BaseModel):
    name: str
    path: str
    branch: str | None
    # The last git fetch: running, done, failed, or done on a branch that follows no remote
    fetch: FetchState
    fetch_error: str | None
    behind: int
    local_epoch: int | None
    remote_epoch: int | None
    service: ServiceStatusOut
    updating: bool
    action: ContainerActionOut | None = None
    # The dashboard itself, which can be restarted but not stopped from here
    dashboard: bool = False


class CommitOut(BaseModel):
    hash: str
    epoch: int
    subject: str


class NewCommitOut(CommitOut):
    author: str


class ProjectDetailOut(ProjectOut):
    has_upstream: bool
    head: CommitOut | None
    remote: CommitOut | None
    # Commits on the server that are not on GitHub
    ahead: int
    # Commits on GitHub that are not on the server, newest first
    commits: list[NewCommitOut]
    # Uncommitted changes to tracked files, which can make the pull fail
    dirty: bool


class UpdateStepOut(BaseModel):
    label: str
    started_at: float
    finished_at: float | None


class UpdateJobOut(BaseModel):
    project: str
    running: bool
    code: int | None
    cancelled: bool
    first_deploy: bool
    started_at: float
    finished_at: float | None
    # The commit the server is on after the update
    hash: str | None
    steps: list[UpdateStepOut]
    # The steps update.sh prints, to show them before it reaches them
    expected_steps: list[str]
    lines: list[str]
    # Ask again from here for the lines that came after
    offset: int
    total_lines: int
    # The agent's clock, to count the elapsed time without trusting the browser's
    now: float


class LogLineOut(BaseModel):
    time: datetime | None
    text: str


class ContainerLogsOut(BaseModel):
    # The project's containers, by their compose service
    containers: list[str]
    # The one the lines are from, None when the project has no containers
    container: str | None
    lines: list[LogLineOut]


class SenderFileOut(BaseModel):
    id: str
    name: str
    size: int
    downloaded: bool


class SenderDraftOut(BaseModel):
    id: str
    files: list[SenderFileOut]


class SenderPackageOut(BaseModel):
    id: str
    name: str
    created_at: datetime
    # The files still waiting to be downloaded and their size; the names are only shown after the PIN
    file_count: int
    total_bytes: int


class SenderUnlockOut(BaseModel):
    package: SenderPackageOut
    files: list[SenderFileOut]
    # Downloads the package's files (?token=) for half an hour
    token: str


class SenderSealIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    pin: Annotated[str, StringConstraints(pattern=r"^\d{4}$")]


class SenderPinIn(BaseModel):
    pin: Annotated[str, StringConstraints(pattern=r"^\d{4}$")]


class FileEntryOut(BaseModel):
    name: str
    kind: Literal["folder", "file"]
    # None for a folder
    size: int | None
    # Unix seconds
    modified: float
    # A symbolic link, to a file or folder on the disk
    link: bool
    # A top-level folder an app writes to, which cannot be renamed or deleted
    protected: bool


class DiskSpaceOut(BaseModel):
    total: int
    free: int


class FolderOut(BaseModel):
    # Relative to the disk, "" for its top
    path: str
    # Folders first, then files, by name
    entries: list[FileEntryOut]
    disk: DiskSpaceOut


class FilePathOut(BaseModel):
    # Where it is now, relative to the disk
    path: str


class FileTransferOut(BaseModel):
    """A copy or a zip the agent runs in the background."""

    id: str
    kind: Literal["copy", "zip"] = "copy"
    # Relative to the disk: what is copied, and where the copy goes (with "(copy)" when the name was taken); or the
    # first of what is compressed, and the zip it makes next to it
    source: str
    target: str
    # How many items go in a zip
    count: int = 1
    # Bytes to read and read so far
    total: int
    done: int
    state: Literal["running", "done", "failed", "cancelled"]
    error: str | None
    # Unix seconds
    started: float
    finished: float | None


class SteamDiskOut(BaseModel):
    total: int
    used: int
    free: int


class SteamPrefillLastOut(BaseModel):
    # download (the chosen games, or `app_ids` only) or scan (the library, without downloading)
    mode: Literal["download", "scan"] = "download"
    app_ids: list[int] = []
    started_at: datetime
    # None while it runs
    finished_at: datetime | None = None
    exit_code: int | None = None
    cancelled: bool = False
    log_file: str | None = None


class SteamCurrentOut(BaseModel):
    name: str
    app_id: int | None
    started_at: datetime | None
    # The prefill's size for the game, None until it has worked it out
    total_bytes: int | None
    # What Lancache logged for the prefill's requests since the game started
    downloaded_bytes: int
    percent: float | None
    chunks: int | None


class SteamDoneOut(BaseModel):
    name: str
    bytes: int | None
    # downloaded, failed, no_depots (nothing for Windows), listed (a scan's)
    result: str


class SteamSpeedOut(BaseModel):
    # Over the last 10 seconds, and since the game started
    now_bytes_per_second: int
    average_bytes_per_second: int
    eta_seconds: int | None


class SteamProgressOut(BaseModel):
    mode: Literal["download", "scan"]
    phase: Literal["starting", "preparing", "downloading", "scanning"]
    current: SteamCurrentOut | None
    done: list[SteamDoneOut]
    # The chosen games it has not got to yet, in the order it goes through them
    queue: list[str]
    speed: SteamSpeedOut | None


class SteamPrefillOut(BaseModel):
    running: bool
    # The last run, from prefill-status.json; None before the first
    last: SteamPrefillLastOut | None
    logged_in: bool
    has_selection: bool
    # While it runs
    progress: SteamProgressOut | None = None


class SteamLastCheckOut(BaseModel):
    at: datetime
    # up_to_date, updates_available (auto-update off), downloading (the updates), nothing_chosen, failed, login_failed
    result: str
    # The chosen games in the cache with a newer version on Steam
    updates: list[str] = []
    # The chosen games never downloaded: auto-update leaves them for a click
    not_cached: list[str] = []
    error: str | None = None


class SteamAutoUpdateOut(BaseModel):
    enabled: bool
    interval_minutes: int
    last_check: SteamLastCheckOut | None
    # None while it is off or paused
    next_check_at: datetime | None
    checking: bool
    # "login" when the saved Steam login stopped working: it waits for a new one
    paused: str | None


class SteamAutoUpdateIn(BaseModel):
    enabled: bool | None = None
    interval_minutes: Annotated[int, Field(ge=15, le=1440)] | None = None


class SteamStatusOut(BaseModel):
    cache_root: str
    # None until the first measure ends; measured at most every 5 minutes
    cache_bytes: int | None
    measuring: bool
    # CACHE_DISK_SIZE: the cache removes the oldest files above it
    limit_bytes: int | None
    min_free_bytes: int | None
    disk: SteamDiskOut | None
    prefill: SteamPrefillOut
    service: ServiceStatusOut
    auto_update: SteamAutoUpdateOut


class SteamPrefillLogOut(BaseModel):
    # The latest run's log file, None before the first
    file: str | None
    lines: list[str]
    total_lines: int


class SteamAppOut(BaseModel):
    # None when the last scan did not give the id of its name
    app_id: int | None
    name: str
    # The prefill's download size, smaller than installed: Steam compresses the files
    bytes: int | None
    # up_to_date (the cache has its latest version), needs_download, unavailable (nothing for Windows),
    # downloaded (not scanned since), unknown (never reached)
    state: Literal["up_to_date", "needs_download", "unavailable", "downloaded", "unknown"]
    last_downloaded_at: datetime | None
    selected: bool


class SteamAppsOut(BaseModel):
    # When the library was last scanned; None before the first scan
    scanned_at: datetime | None
    scanning: bool
    apps: list[SteamAppOut]
    selected_ids: list[int]
    selected_bytes: int
    # Every app of the account as of the last scan (games, demos, DLC), to tell the store's owned ones
    owned_ids: list[int] = []


class SteamSelectionIn(BaseModel):
    app_ids: list[Annotated[int, Field(ge=1)]]


class SteamSelectionOut(BaseModel):
    app_ids: list[int]


class SteamRunIn(BaseModel):
    # Only these games; every chosen game when empty
    app_ids: list[Annotated[int, Field(ge=1)]] = []


class SteamRunAppOut(BaseModel):
    name: str
    bytes: int | None
    result: str
    error: str | None
    duration_seconds: int | None


class SteamRunOut(BaseModel):
    file: str
    mode: Literal["download", "scan"]
    started_at: datetime
    finished_at: datetime | None
    duration_seconds: int | None
    result: Literal["running", "ok", "failed", "cancelled"]
    error: str | None
    apps: list[SteamRunAppOut]


class SteamHistoryOut(BaseModel):
    # Newest first
    runs: list[SteamRunOut]


class SteamCacheWindowOut(BaseModel):
    # What the PCs got from the cache, and from the internet
    hits: int
    misses: int
    hit_bytes: int
    miss_bytes: int
    # What the prefill downloaded through the cache
    prefill_bytes: int = 0


class SteamCacheStatsOut(BaseModel):
    last_24h: SteamCacheWindowOut
    last_7d: SteamCacheWindowOut
    log_found: bool


class SteamStorePriceOut(BaseModel):
    currency: str
    # In cents
    initial: int
    final: int
    discount_percent: int = 0


class SteamStoreItemOut(BaseModel):
    app_id: int
    name: str
    image: str | None
    # None when it is free or has no price (yet)
    price: SteamStorePriceOut | None
    platforms: dict[str, bool]
    owned: bool
    selected: bool


class SteamStoreSearchOut(BaseModel):
    term: str
    items: list[SteamStoreItemOut]


class SteamStoreAppOut(BaseModel):
    app_id: int
    name: str
    type: str
    is_free: bool
    header_image: str | None
    short_description: str
    price: str | None
    discount_percent: int = 0
    platforms: dict[str, bool]
    release_date: str | None
    genres: list[str]
    developers: list[str]
    owned: bool
    selected: bool
    store_url: str
