"""The Steam cache (the steam-cache project: Lancache and Steam Lancache Prefill), for the dashboard's Games > Steam page.

Reads what the project leaves in CACHE_ROOT on the external disk: the cache itself (its size), Lancache's access.log
(hits and misses) and the nightly prefill's status file and logs, written by its scripts/prefill.sh. The prefill runs
as the systemd --user service steam-prefill, started every night by steam-prefill.timer. Only uses the standard
library, like the rest of the agent.
"""

from __future__ import annotations

import gzip
import json
import re
import shutil
import subprocess
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timedelta, timezone, UTC
from pathlib import Path
from typing import Any

PROJECT = "steam-cache"
SERVICE = "steam-prefill.service"
TIMER = "steam-prefill.timer"
CACHE_SIZE_SECONDS = 5 * 60
# du over hundreds of thousands of cache files on a USB disk is slow
DU_TIMEOUT = 15 * 60
APPS_SECONDS = 10 * 60
# Under the 5 minutes Node's fetch waits for an answer in the web app
APPS_TIMEOUT = 4 * 60
STATS_SECONDS = 60
MAX_LOG_LINES = 2000

# Lancache's sizes are nginx's: k, m, g, t in powers of 1024
UNITS = {"": 1, "k": 1024, "m": 1024**2, "g": 1024**3, "t": 1024**4}
# The prefill's sizes are decimal ("12.34 GB")
DECIMAL_UNITS = {"B": 1, "KB": 1000, "MB": 1000**2, "GB": 1000**3, "TB": 1000**4}

# One row of `select-apps status --no-ansi`: "Counter-Strike 2 │ 34.12 GB"; the footer has no name
APP_ROW = re.compile(r"^\s*(?P<name>.*?)\s*[│┃|]\s*(?P<size>\d[\d.,]*)\s*(?P<unit>B|KB|MB|GB|TB)\s*$")
# Lancache's "cachelog" format:
# [steam] 192.168.20.50 / - - - [03/Dec/2026:21:00:00 -0400] "GET /depot/... HTTP/1.1" 200 1048576 "-" "Valve/Steam
# HTTP Client 1.0" "HIT" "lancache.steamcontent.com" "-"
ACCESS_LINE = re.compile(
    r"^\[(?P<service>[^\]]*)\].*?\[(?P<time>\d{2}/\w{3}/\d{4}:\d{2}:\d{2}:\d{2} [+-]\d{4})\] "
    r"\"[^\"]*\" (?P<status>\d{3}) (?P<bytes>\d+) \"[^\"]*\" \"[^\"]*\" \"(?P<cache>[^\"]*)\""
)
ACCESS_TIME = "%d/%b/%Y:%H:%M:%S %z"

Runner = Callable[..., subprocess.CompletedProcess]


class SteamError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


def parse_size(value: str | None) -> int | None:
    """500g -> bytes, as Lancache reads CACHE_DISK_SIZE."""
    match = re.fullmatch(r"\s*(\d+)\s*([kmgt]?)b?\s*", (value or "").lower())
    return int(match[1]) * UNITS[match[2]] if match else None


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        text = path.read_text()
    except OSError:
        return values
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")
    return values


def parse_apps(output: str) -> list[dict[str, Any]]:
    """The selected games and their download size, from the table `select-apps status --no-ansi` prints."""
    apps = []
    for line in output.splitlines():
        match = APP_ROW.match(line)
        if not match or not match["name"]:
            continue  # The header has no size and the total no name
        number = float(match["size"].replace(",", ""))
        apps.append({"name": match["name"], "bytes": round(number * DECIMAL_UNITS[match["unit"]])})
    return apps


def systemd_time(value: str) -> str | None:
    """A time `systemctl show` prints, as UTC ISO: @1764831600 (--timestamp=unix, when it applies it) or
    Fri 2026-12-04 03:00:00 -04; None when empty, 0 or n/a (no next run)."""
    value = value.strip()
    if value.startswith("@"):
        seconds = value[1:]
        if not seconds.isdigit() or int(seconds) == 0:
            return None
        return datetime.fromtimestamp(int(seconds), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    # The zone comes as an offset (-04) or as a name; only an offset can be read without a zone database
    match = re.fullmatch(r"\w{3} (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) ([+-]\d{2})(\d{2})?", value)
    if not match:
        return None
    when = datetime.strptime(f"{match[1]} {match[2]}{match[3] or '00'}", "%Y-%m-%d %H:%M:%S %z")
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_lines(path: Path) -> Iterator[str]:
    opener = gzip.open if path.suffix == ".gz" else open
    try:
        with opener(path, "rt", errors="replace") as file:
            yield from file
    except OSError:
        return


def count_access(lines: Iterable[str], now: datetime) -> dict[str, dict[str, int]]:
    """Requests served from the cache (HIT) and from the internet (MISS, and the rest) in the last 24 hours and 7 days."""
    windows = {"day": now - timedelta(days=1), "week": now - timedelta(days=7)}
    totals = {name: {"hits": 0, "misses": 0, "hit_bytes": 0, "miss_bytes": 0} for name in windows}
    for line in lines:
        match = ACCESS_LINE.match(line)
        if not match:
            continue
        try:
            when = datetime.strptime(match["time"], ACCESS_TIME)
        except ValueError:
            continue
        if match["cache"] == "-":
            continue  # Not a download: the heartbeat, or a request nginx did not cache
        hit = match["cache"] == "HIT"
        size = int(match["bytes"])
        for name, since in windows.items():
            if when >= since:
                bucket = totals[name]
                bucket["hits" if hit else "misses"] += 1
                bucket["hit_bytes" if hit else "miss_bytes"] += size
    return totals


class Steam:
    """The steam-cache project in `path`; `run` and `status` are the agent's (a command, and a project's containers)."""

    def __init__(self, path: Path, run: Runner, containers: Callable[[str], dict[str, Any]]) -> None:
        self.path = path
        self.run = run
        self.containers = containers
        self._lock = threading.Lock()
        self._size: tuple[float, int | None] | None = None
        self._measuring = False
        self._apps: tuple[float, dict[str, Any]] | None = None
        self._stats: tuple[float, dict[str, Any]] | None = None

    # --- Settings ---------------------------------------------------------------------------------------------------

    def require_installed(self) -> None:
        if not (self.path / "docker-compose.prod.yml").is_file():
            raise SteamError(404, f"{PROJECT} is not installed in {self.path.parent}")

    def env(self) -> dict[str, str]:
        return read_env(self.path / ".env.production")

    def cache_root(self) -> Path:
        self.require_installed()
        root = self.env().get("CACHE_ROOT")
        if not root:
            raise SteamError(409, f"Set CACHE_ROOT in {self.path / '.env.production'}")
        return Path(root)

    # --- Status -----------------------------------------------------------------------------------------------------

    def cache_size(self, cache_dir: Path) -> tuple[int | None, bool]:
        """The cache's size in bytes, measured at most every 5 minutes in the background; and whether it is measuring."""
        now = time.monotonic()
        with self._lock:
            stale = self._size is None or now - self._size[0] >= CACHE_SIZE_SECONDS
            if stale and not self._measuring:
                self._measuring = True
                threading.Thread(target=self._measure, args=(cache_dir,), daemon=True).start()
            return (self._size[1] if self._size else None), self._measuring

    def _measure(self, cache_dir: Path) -> None:
        size = None
        try:
            result = self.run(["du", "-sb", str(cache_dir)], timeout=DU_TIMEOUT)
            first = (result.stdout.split() or [""])[0]
            # du exits 1 when a file vanished while it counted (the cache removing old files); the total still holds
            size = int(first) if first.isdigit() else None
        finally:
            with self._lock:
                self._size = (time.monotonic(), size)
                self._measuring = False

    def systemctl_show(self, unit: str, prop: str) -> str:
        result = self.run(["systemctl", "--user", "show", unit, "-p", prop, "--value", "--timestamp=unix"], timeout=10)
        return result.stdout.strip() if result.returncode == 0 else ""

    def prefill_state(self, root: Path) -> dict[str, Any]:
        try:
            last = json.loads((root / "prefill-status.json").read_text())
        except (OSError, ValueError):
            last = None
        active = self.systemctl_show(SERVICE, "ActiveState")
        return {
            "running": active in ("active", "activating", "reloading"),
            "last": last,
            "next_run": systemd_time(self.systemctl_show(TIMER, "NextElapseUSecRealtime")),
            "timer": self.systemctl_show(TIMER, "ActiveState") == "active",
            "logged_in": (root / "prefill-config" / "account.config").is_file(),
            "has_selection": (root / "prefill-config" / "selectedAppsToPrefill.json").is_file(),
        }

    def status(self) -> dict[str, Any]:
        root = self.cache_root()
        env = self.env()
        size, measuring = self.cache_size(root / "cache")
        try:
            usage = shutil.disk_usage(root)
            disk = {"total": usage.total, "used": usage.used, "free": usage.free}
        except OSError:
            disk = None
        return {
            "cache_root": str(root),
            "cache_bytes": size,
            "measuring": measuring,
            "limit_bytes": parse_size(env.get("CACHE_DISK_SIZE", "500g")),
            "min_free_bytes": parse_size(env.get("MIN_FREE_DISK", "20g")),
            "disk": disk,
            "prefill": self.prefill_state(root),
            "service": self.containers(str(self.path)),
        }

    # --- Prefill ----------------------------------------------------------------------------------------------------

    def start_prefill(self) -> dict[str, Any]:
        root = self.cache_root()
        if not (root / "prefill-config" / "account.config").is_file():
            raise SteamError(409, "Steam is not logged in yet: run select-apps on the server first (README)")
        result = self.run(["systemctl", "--user", "start", "--no-block", SERVICE], timeout=15)
        if result.returncode != 0:
            raise SteamError(502, (result.stderr.strip().splitlines() or ["systemctl start failed"])[0])
        return {"status": "started"}

    def prefill_log(self, lines: int) -> dict[str, Any]:
        logs_dir = self.cache_root() / "prefill-logs"
        logs = sorted(logs_dir.glob("*.log")) if logs_dir.is_dir() else []
        if not logs:
            return {"file": None, "lines": [], "total_lines": 0}
        latest = logs[-1]
        try:
            text = latest.read_text(errors="replace")
        except OSError as err:
            raise SteamError(502, f"Could not read {latest.name}: {err}") from err
        all_lines = text.splitlines()
        count = max(1, min(lines, MAX_LOG_LINES))
        return {"file": latest.name, "lines": all_lines[-count:], "total_lines": len(all_lines)}

    def apps(self, fresh: bool = False) -> dict[str, Any]:
        """The chosen games and their download size, asked to Steam through the prefill (slow: cached 10 minutes)."""
        root = self.cache_root()
        config = root / "prefill-config"
        if not (config / "account.config").is_file():
            raise SteamError(409, "Steam is not logged in yet: run select-apps on the server first (README)")
        if not (config / "selectedAppsToPrefill.json").is_file():
            return {"apps": [], "total_bytes": 0, "checked_at": None}
        now = time.monotonic()
        with self._lock:
            if self._apps and not fresh and now - self._apps[0] < APPS_SECONDS:
                return self._apps[1]
        result = self.run(
            [
                "docker",
                "compose",
                "-f",
                "docker-compose.prod.yml",
                "--env-file",
                ".env.production",
                "run",
                "--rm",
                "-T",
                "prefill",
                "select-apps",
                "status",
                "--no-ansi",
            ],
            cwd=str(self.path),
            timeout=APPS_TIMEOUT,
        )
        output = result.stdout + result.stderr
        apps = parse_apps(output)
        if result.returncode != 0 or not apps:
            tail = [line for line in output.strip().splitlines() if line.strip()][-3:]
            raise SteamError(502, "select-apps status failed: " + (" / ".join(tail) or f"exit {result.returncode}"))
        body = {
            "apps": apps,
            "total_bytes": sum(app["bytes"] for app in apps),
            "checked_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        with self._lock:
            self._apps = (now, body)
        return body

    # --- Cache hits -------------------------------------------------------------------------------------------------

    def cache_stats(self) -> dict[str, Any]:
        logs_dir = self.cache_root() / "logs"
        now_mono = time.monotonic()
        with self._lock:
            if self._stats and now_mono - self._stats[0] < STATS_SECONDS:
                return self._stats[1]
        now = datetime.now(UTC)
        week_ago = now.timestamp() - 7 * 86400
        # access.log and its rotations (access.log.1, access.log.2.gz...) changed in the last week
        files = (
            [path for path in logs_dir.glob("access.log*") if path.is_file() and path.stat().st_mtime >= week_ago]
            if logs_dir.is_dir()
            else []
        )
        totals = count_access((line for path in files for line in read_lines(path)), now)
        body = {"last_24h": totals["day"], "last_7d": totals["week"], "log_found": bool(files)}
        with self._lock:
            self._stats = (now_mono, body)
        return body
