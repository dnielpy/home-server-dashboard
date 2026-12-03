STATUS = {
    "cache_root": "/mnt/localtube/lancache",
    "cache_bytes": 1234,
    "measuring": False,
    "limit_bytes": 500 * 1024**3,
    "min_free_bytes": 20 * 1024**3,
    "disk": {"total": 1000, "used": 400, "free": 600},
    "prefill": {
        "running": False,
        "last": {
            "started_at": "2026-12-03T03:00:00-04:00",
            "finished_at": "2026-12-03T03:20:00-04:00",
            "exit_code": 0,
            "log_file": "/mnt/localtube/lancache/prefill-logs/2026-12-03_0300.log",
        },
        "next_run": "2026-12-04T07:00:00Z",
        "timer": True,
        "logged_in": True,
        "has_selection": True,
    },
    "service": {"deployed": True, "up": True, "since": "2026-12-03T20:00:00Z", "detail": None, "containers": []},
}


def test_status(client, upstreams) -> None:
    upstreams(agent={"/steam/status": STATUS})

    body = client.get("/steam/status").json()

    assert body["cache_bytes"] == 1234
    assert body["prefill"]["last"]["exit_code"] == 0
    assert body["service"]["up"] is True


def test_status_before_the_first_prefill(client, upstreams) -> None:
    upstreams(agent={"/steam/status": {**STATUS, "cache_bytes": None, "prefill": {**STATUS["prefill"], "last": None}}})

    body = client.get("/steam/status").json()

    assert body["cache_bytes"] is None
    assert body["prefill"]["last"] is None


def test_not_installed_is_passed_through(client, upstreams) -> None:
    upstreams(agent={"/steam/status": (404, {"detail": "steam-cache is not installed"})})

    response = client.get("/steam/status")

    assert response.status_code == 404
    assert response.json()["detail"] == "steam-cache is not installed"


def test_run_prefill(client, upstreams) -> None:
    calls = upstreams(agent={"/steam/prefill/run": {"status": "started"}})

    assert client.post("/steam/prefill/run").status_code == 202
    assert calls[0].method == "POST"


def test_apps_without_login(client, upstreams) -> None:
    upstreams(agent={"/steam/apps": (409, {"detail": "Steam is not logged in yet"})})

    response = client.get("/steam/apps")

    assert response.status_code == 409
    assert "logged in" in response.json()["detail"]


def test_apps_failure_detail(client, upstreams) -> None:
    upstreams(agent={"/steam/apps": (502, {"detail": "select-apps status failed: login expired"})})

    response = client.get("/steam/apps")

    assert response.status_code == 502
    assert response.json()["detail"] == "select-apps status failed: login expired"


def test_apps_fresh(client, upstreams) -> None:
    calls = upstreams(
        agent={
            "/steam/apps": {
                "apps": [{"name": "Dota 2", "bytes": 5}],
                "total_bytes": 5,
                "checked_at": "2026-12-03T20:00:00Z",
            }
        }
    )

    body = client.get("/steam/apps?fresh=true").json()

    assert body["apps"][0]["name"] == "Dota 2"
    assert calls[0].url.params["fresh"] == "true"


def test_log_and_stats(client, upstreams) -> None:
    window = {"hits": 3, "misses": 1, "hit_bytes": 300, "miss_bytes": 100}
    calls = upstreams(
        agent={
            "/steam/prefill/log": {"file": "a.log", "lines": ["x"], "total_lines": 1},
            "/steam/cache/stats": {"last_24h": window, "last_7d": window, "log_found": True},
        }
    )

    assert client.get("/steam/prefill/log?lines=50").json()["lines"] == ["x"]
    assert calls[0].url.params["lines"] == "50"
    assert client.get("/steam/cache/stats").json()["last_7d"]["hits"] == 3
