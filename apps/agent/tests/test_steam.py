import gzip
import json
import subprocess
import sys
import time
from datetime import datetime, timezone, UTC
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import steam  # noqa: E402

STATUS_OUTPUT = """
[16:00:01] Building statistics for currently selected apps...
[16:00:09] Finished loading manifest metadata 8.1s
────────────────────────────────────────
 App                  ┃  Download Size
━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━
 Counter-Strike 2     │       34.12 GB
 Dota 2               │       41.5 GB
 Hades                │      950.3 MB
──────────────────────┼────────────────
                      │       76.57 GB
────────────────────────────────────────
"""

ACCESS_LOG = (
    '[steam] 192.168.20.50 / - - - [{when}] "GET /depot/1/chunk/a HTTP/1.1" 200 1048576 "-" '
    '"Valve/Steam HTTP Client 1.0" "{cache}" "lancache.steamcontent.com" "bytes=0-1048575"\n'
)


def log_time(dt: datetime) -> str:
    return dt.strftime("%d/%b/%Y:%H:%M:%S %z")


class FakeRun:
    """Stands in for agent.run: answers each command by its first words, and records them."""

    def __init__(self, answers: dict[str, tuple[int, str]] | None = None) -> None:
        self.answers = answers or {}
        self.calls: list[list[str]] = []

    def __call__(self, args, cwd=None, timeout=30, env=None):
        self.calls.append(args)
        for prefix, (code, out) in self.answers.items():
            if " ".join(args).startswith(prefix):
                return subprocess.CompletedProcess(args, code, out, "")
        return subprocess.CompletedProcess(args, 0, "", "")


@pytest.fixture
def project(tmp_path) -> Path:
    path = tmp_path / "home-server" / "steam-cache"
    path.mkdir(parents=True)
    (path / "docker-compose.prod.yml").write_text("services: {}\n")
    root = tmp_path / "lancache"
    for folder in ("cache", "logs", "prefill-config", "prefill-logs"):
        (root / folder).mkdir(parents=True)
    (path / ".env.production").write_text(f"# comment\nCACHE_ROOT={root}\nCACHE_DISK_SIZE=500g\nMIN_FREE_DISK=20g\n")
    return path


def make(project: Path, run: FakeRun | None = None) -> steam.Steam:
    return steam.Steam(project, run or FakeRun(), lambda path: {"deployed": True, "up": True, "path": path})


def root_of(project: Path) -> Path:
    return Path(steam.read_env(project / ".env.production")["CACHE_ROOT"])


def test_parse_size() -> None:
    assert steam.parse_size("500g") == 500 * 1024**3
    assert steam.parse_size("250m") == 250 * 1024**2
    assert steam.parse_size("oops") is None


def test_parse_apps_reads_the_rows_not_the_header_or_total() -> None:
    apps = steam.parse_apps(STATUS_OUTPUT)

    assert [app["name"] for app in apps] == ["Counter-Strike 2", "Dota 2", "Hades"]
    assert apps[0]["bytes"] == 34_120_000_000
    assert apps[2]["bytes"] == 950_300_000


def test_systemd_time() -> None:
    assert steam.systemd_time("@1764831600") == "2025-12-04T07:00:00Z"
    # What the server's systemd 255 prints for NextElapseUSecRealtime
    assert steam.systemd_time("Fri 2026-12-04 03:00:00 -04") == "2026-12-04T07:00:00Z"
    assert steam.systemd_time("Fri 2026-12-04 03:00:00 +0530") == "2026-12-03T21:30:00Z"
    assert steam.systemd_time("Fri 2026-12-04 03:00:00 CST") is None
    assert steam.systemd_time("") is None
    assert steam.systemd_time("@0") is None


def test_not_installed(tmp_path) -> None:
    with pytest.raises(steam.SteamError) as err:
        make(tmp_path / "nothing").status()
    assert err.value.status == 404


def test_status(project) -> None:
    root = root_of(project)
    (root / "prefill-status.json").write_text(json.dumps({"started_at": "x", "finished_at": "y", "exit_code": 0}))
    run = FakeRun(
        {
            "du -sb": (0, f"123456\t{root / 'cache'}\n"),
            "systemctl --user show steam-prefill.service": (0, "inactive\n"),
            "systemctl --user show steam-prefill.timer -p NextElapseUSecRealtime": (0, "Fri 2026-12-04 03:00:00 -04\n"),
            "systemctl --user show steam-prefill.timer -p ActiveState": (0, "active\n"),
        }
    )
    s = make(project, run)

    first = s.status()
    # The size is measured in the background: the first answer may not have it yet
    deadline = time.time() + 5
    while s.cache_size(root / "cache")[1] and time.time() < deadline:
        time.sleep(0.02)
    body = s.status()

    assert first["limit_bytes"] == 500 * 1024**3
    assert body["cache_bytes"] == 123456
    assert body["measuring"] is False
    assert body["min_free_bytes"] == 20 * 1024**3
    assert body["disk"]["free"] > 0
    assert body["prefill"]["last"]["exit_code"] == 0
    assert body["prefill"]["running"] is False
    assert body["prefill"]["next_run"] == "2026-12-04T07:00:00Z"
    assert body["prefill"]["timer"] is True
    assert body["prefill"]["logged_in"] is False
    assert body["service"]["up"] is True
    # du ran once: the second status used the measured size
    assert sum(1 for call in run.calls if call[0] == "du") == 1


def test_prefill_needs_the_steam_login(project) -> None:
    with pytest.raises(steam.SteamError) as err:
        make(project).start_prefill()
    assert err.value.status == 409


def test_prefill_starts_the_service(project) -> None:
    (root_of(project) / "prefill-config" / "account.config").write_text("{}")
    run = FakeRun()

    assert make(project, run).start_prefill() == {"status": "started"}
    assert run.calls[-1] == ["systemctl", "--user", "start", "--no-block", "steam-prefill.service"]


def test_prefill_log_is_the_latest(project) -> None:
    logs = root_of(project) / "prefill-logs"
    (logs / "2026-12-01_0300.log").write_text("old\n")
    (logs / "2026-12-02_0300.log").write_text("\n".join(f"line {i}" for i in range(10)))

    body = make(project).prefill_log(3)

    assert body["file"] == "2026-12-02_0300.log"
    assert body["lines"] == ["line 7", "line 8", "line 9"]
    assert body["total_lines"] == 10


def test_prefill_log_without_runs(project) -> None:
    assert make(project).prefill_log(200) == {"file": None, "lines": [], "total_lines": 0}


def test_apps_needs_the_steam_login(project) -> None:
    with pytest.raises(steam.SteamError) as err:
        make(project).apps()
    assert err.value.status == 409
    assert "logged in" in err.value.detail


def test_apps_without_a_selection(project) -> None:
    (root_of(project) / "prefill-config" / "account.config").write_text("{}")

    assert make(project).apps()["apps"] == []


def test_apps_runs_select_apps_status_once(project) -> None:
    config = root_of(project) / "prefill-config"
    (config / "account.config").write_text("{}")
    (config / "selectedAppsToPrefill.json").write_text("[730, 570, 1145360]")
    run = FakeRun({"docker compose": (0, STATUS_OUTPUT)})
    s = make(project, run)

    body = s.apps()
    s.apps()

    assert len(body["apps"]) == 3
    assert body["total_bytes"] == 34_120_000_000 + 41_500_000_000 + 950_300_000
    assert sum(1 for call in run.calls if call[0] == "docker") == 1
    assert run.calls[0][-4:] == ["prefill", "select-apps", "status", "--no-ansi"]


def test_apps_that_fail(project) -> None:
    config = root_of(project) / "prefill-config"
    (config / "account.config").write_text("{}")
    (config / "selectedAppsToPrefill.json").write_text("[730]")
    run = FakeRun({"docker compose": (1, "Steam login expired\n")})

    with pytest.raises(steam.SteamError) as err:
        make(project, run).apps()
    assert err.value.status == 502
    assert "Steam login expired" in err.value.detail


def test_cache_stats_counts_hits_and_misses_by_window(project) -> None:
    logs = root_of(project) / "logs"
    now = datetime.now(UTC).astimezone()
    hour = 3600
    lines = [
        ACCESS_LOG.format(when=log_time(datetime.fromtimestamp(now.timestamp() - 1 * hour).astimezone()), cache="HIT"),
        ACCESS_LOG.format(when=log_time(datetime.fromtimestamp(now.timestamp() - 2 * hour).astimezone()), cache="MISS"),
        ACCESS_LOG.format(when=log_time(datetime.fromtimestamp(now.timestamp() - 48 * hour).astimezone()), cache="HIT"),
        ACCESS_LOG.format(
            when=log_time(datetime.fromtimestamp(now.timestamp() - 30 * 24 * hour).astimezone()), cache="HIT"
        ),
        "garbage line\n",
        # The heartbeat, as the server's Lancache logs it: not a download
        '[127.0.0.1] 127.0.0.1 / - - - [{}] "GET /lancache-heartbeat HTTP/1.1" 204 0 "-" "curl/8.18.0" "-" "127.0.0.1" "-"\n'.format(
            log_time(now)
        ),
    ]
    (logs / "access.log").write_text("".join(lines[:2] + lines[-1:]))
    with gzip.open(logs / "access.log.1.gz", "wt") as file:
        file.write("".join(lines[2:-1]))

    body = make(project).cache_stats()

    assert body["log_found"] is True
    assert body["last_24h"] == {"hits": 1, "misses": 1, "hit_bytes": 1048576, "miss_bytes": 1048576}
    assert body["last_7d"]["hits"] == 2
    assert body["last_7d"]["misses"] == 1
