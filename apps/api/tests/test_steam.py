import httpx

LAST = {
    "mode": "download",
    "app_ids": [],
    "started_at": "2026-12-03T22:00:00Z",
    "finished_at": None,
    "exit_code": None,
    "cancelled": False,
    "log_file": "/mnt/localtube/lancache/prefill-logs/2026-12-03_220000_download.log",
}
PROGRESS = {
    "mode": "download",
    "phase": "downloading",
    "current": {
        "name": "Dota 2",
        "app_id": 570,
        "started_at": "2026-12-03T22:00:05Z",
        "total_bytes": 1000,
        "downloaded_bytes": 250,
        "percent": 25.0,
        "chunks": 9,
    },
    "done": [{"name": "Call of Duty®", "bytes": 10, "result": "downloaded"}],
    "queue": ["Team Fortress 2"],
    "speed": {"now_bytes_per_second": 50, "average_bytes_per_second": 40, "eta_seconds": 15},
}
STATUS = {
    "cache_root": "/mnt/localtube/lancache",
    "cache_bytes": 1234,
    "measuring": False,
    "limit_bytes": 500 * 1024**3,
    "min_free_bytes": 20 * 1024**3,
    "disk": {"total": 1000, "used": 400, "free": 600},
    "prefill": {"running": True, "last": LAST, "logged_in": True, "has_selection": True, "progress": PROGRESS},
    "service": {"deployed": True, "up": True, "since": "2026-12-03T20:00:00Z", "detail": None, "containers": []},
    "auto_update": {
        "enabled": True,
        "interval_minutes": 60,
        "last_check": None,
        "next_check_at": None,
        "checking": False,
        "paused": None,
    },
}
APPS = {
    "scanned_at": "2026-12-03T21:23:21Z",
    "scanning": False,
    "apps": [
        {
            "app_id": 570,
            "name": "Dota 2",
            "bytes": 38407745044,
            "state": "needs_download",
            "last_downloaded_at": None,
            "selected": True,
        }
    ],
    "selected_ids": [570],
    "selected_bytes": 38407745044,
}


def test_status_with_progress(client, upstreams) -> None:
    upstreams(agent={"/steam/status": STATUS})

    body = client.get("/steam/status").json()

    assert body["prefill"]["progress"]["current"]["percent"] == 25.0
    assert body["prefill"]["progress"]["queue"] == ["Team Fortress 2"]
    assert body["prefill"]["progress"]["speed"]["eta_seconds"] == 15


def test_status_before_any_run(client, upstreams) -> None:
    prefill = {**STATUS["prefill"], "running": False, "last": None, "progress": None}
    upstreams(agent={"/steam/status": {**STATUS, "cache_bytes": None, "prefill": prefill}})

    body = client.get("/steam/status").json()

    assert body["prefill"]["last"] is None
    assert body["prefill"]["progress"] is None


def test_not_installed_is_passed_through(client, upstreams) -> None:
    upstreams(agent={"/steam/status": (404, {"detail": "steam-cache is not installed"})})

    response = client.get("/steam/status")

    assert response.status_code == 404
    assert response.json()["detail"] == "steam-cache is not installed"


def test_run_every_chosen_game(client, upstreams) -> None:
    calls = upstreams(agent={"/steam/prefill/run": {"status": "started"}})

    assert client.post("/steam/prefill/run").status_code == 202
    assert calls[0].method == "POST"
    assert "app_id" not in calls[0].url.params


def test_run_one_game(client, upstreams) -> None:
    calls = upstreams(agent={"/steam/prefill/run": {"status": "started"}})

    assert client.post("/steam/prefill/run", json={"app_ids": [570]}).status_code == 202
    assert calls[0].url.params.get_list("app_id") == ["570"]


def test_run_that_cannot_start(client, upstreams) -> None:
    upstreams(agent={"/steam/prefill/run": (409, {"detail": "The prefill is already running"})})

    response = client.post("/steam/prefill/run")

    assert response.status_code == 409
    assert response.json()["detail"] == "The prefill is already running"


def test_cancel_and_scan(client, upstreams) -> None:
    calls = upstreams(agent={"/steam/prefill/cancel": {"status": "stopping"}, "/steam/scan": {"status": "started"}})

    assert client.post("/steam/prefill/cancel").status_code == 202
    assert client.post("/steam/scan").status_code == 202
    assert [call.url.path for call in calls] == ["/steam/prefill/cancel", "/steam/scan"]


def test_apps(client, upstreams) -> None:
    upstreams(agent={"/steam/apps": APPS})

    body = client.get("/steam/apps").json()

    assert body["apps"][0]["state"] == "needs_download"
    assert body["selected_ids"] == [570]


def test_set_selection(client, upstreams) -> None:
    calls = upstreams(agent={"/steam/selection": {"app_ids": [440, 570]}})

    body = client.put("/steam/selection", json={"app_ids": [570, 440]}).json()

    assert body == {"app_ids": [440, 570]}
    assert calls[0].url.params.get_list("app_id") == ["570", "440"]


def test_selection_rejects_bad_ids(client, upstreams) -> None:
    upstreams(agent={})

    assert client.put("/steam/selection", json={"app_ids": [0]}).status_code == 422


def test_history_log_and_stats(client, upstreams) -> None:
    window = {"hits": 3, "misses": 1, "hit_bytes": 300, "miss_bytes": 100, "prefill_bytes": 5}
    run = {
        "file": "a.log",
        "mode": "download",
        "started_at": "2026-12-03T22:00:00Z",
        "finished_at": "2026-12-03T22:40:09Z",
        "duration_seconds": 2409,
        "result": "ok",
        "error": None,
        "apps": [{"name": "Dota 2", "bytes": 5, "result": "downloaded", "error": None, "duration_seconds": 2401}],
    }
    calls = upstreams(
        agent={
            "/steam/history": {"runs": [run]},
            "/steam/prefill/log": {"file": "a.log", "lines": ["x"], "total_lines": 1},
            "/steam/cache/stats": {"last_24h": window, "last_7d": window, "log_found": True},
        }
    )

    assert client.get("/steam/history").json()["runs"][0]["duration_seconds"] == 2409
    assert client.get("/steam/prefill/log?lines=50").json()["lines"] == ["x"]
    assert calls[1].url.params["lines"] == "50"
    assert client.get("/steam/cache/stats").json()["last_7d"]["prefill_bytes"] == 5


AUTO = {
    "enabled": True,
    "interval_minutes": 60,
    "last_check": {
        "at": "2026-12-03T22:00:00Z",
        "result": "downloading",
        "updates": ["Dota 2"],
        "not_cached": [],
        "error": None,
    },
    "next_check_at": "2026-12-03T23:00:00Z",
    "checking": False,
    "paused": None,
}


def test_status_has_the_auto_update(client, upstreams) -> None:
    upstreams(agent={"/steam/status": {**STATUS, "auto_update": AUTO}})

    body = client.get("/steam/status").json()

    assert body["auto_update"]["last_check"]["updates"] == ["Dota 2"]


def test_set_auto_update(client, upstreams) -> None:
    calls = upstreams(agent={"/steam/auto-update": {**AUTO, "enabled": False, "interval_minutes": 120}})

    body = client.put("/steam/auto-update", json={"enabled": False, "interval_minutes": 120}).json()

    assert body["enabled"] is False
    assert calls[0].url.params["enabled"] == "false"
    assert calls[0].url.params["interval_minutes"] == "120"
    assert client.put("/steam/auto-update", json={"interval_minutes": 5}).status_code == 422


def test_check_now(client, upstreams) -> None:
    calls = upstreams(agent={"/steam/auto-update/check": {"status": "requested"}})

    assert client.post("/steam/auto-update/check").status_code == 202
    assert calls[0].url.path == "/steam/auto-update/check"


def store(monkeypatch, routes: dict) -> list:
    """Points the store at a fake Steam store answering each path from `routes`."""
    from app.clients import steamstore

    seen = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=routes[request.url.path])

    fake = steamstore.SteamStore()
    fake.http = httpx.AsyncClient(base_url=steamstore.STORE_URL, transport=httpx.MockTransport(handle))
    monkeypatch.setattr("app.routers.steam.STORE", fake)
    return seen


SEARCH = {
    "total": 2,
    "items": [
        {
            "type": "app",
            "name": "Dota 2",
            "id": 570,
            "tiny_image": "https://x/570.jpg",
            "platforms": {"windows": True, "mac": True, "linux": True},
        },
        {
            "type": "app",
            "name": "Portal 2",
            "id": 620,
            "price": {"currency": "USD", "initial": 999, "final": 999},
            "tiny_image": "https://x/620.jpg",
            "platforms": {"windows": True, "mac": False, "linux": True},
        },
    ],
}


def test_store_search_marks_owned_and_chosen(client, upstreams, monkeypatch) -> None:
    upstreams(agent={"/steam/apps": {**APPS, "owned_ids": [570, 440]}})
    seen = store(monkeypatch, {"/api/storesearch/": SEARCH})

    body = client.get("/steam/store/search?term=dota").json()

    assert [(item["app_id"], item["owned"], item["selected"]) for item in body["items"]] == [
        (570, True, True),
        (620, False, False),
    ]
    assert body["items"][0]["price"] is None
    assert body["items"][1]["price"]["final"] == 999
    assert seen[0].url.params["term"] == "dota"
    assert seen[0].url.params["cc"] == "US"

    # Kept a few minutes: the same search does not ask the store again
    client.get("/steam/store/search?term=dota")
    assert len(seen) == 1


def test_store_search_without_the_agent(client, upstreams, monkeypatch) -> None:
    upstreams(agent={})
    store(monkeypatch, {"/api/storesearch/": SEARCH})

    body = client.get("/steam/store/search?term=dota").json()

    assert body["items"][0]["owned"] is False


def test_store_app(client, upstreams, monkeypatch) -> None:
    upstreams(agent={"/steam/apps": {**APPS, "owned_ids": [570]}})
    details = {
        "620": {
            "success": True,
            "data": {
                "type": "game",
                "name": "Portal 2",
                "is_free": False,
                "header_image": "https://x/header.jpg",
                "short_description": "Puzzles.",
                "price_overview": {"final_formatted": "$9.99", "discount_percent": 0},
                "platforms": {"windows": True},
                "release_date": {"date": "18 Apr, 2011"},
                "genres": [{"description": "Action"}],
                "developers": ["Valve"],
            },
        }
    }
    store(monkeypatch, {"/api/appdetails": details})

    body = client.get("/steam/store/app/620").json()

    assert body["price"] == "$9.99"
    assert body["owned"] is False
    assert body["store_url"] == "https://store.steampowered.com/app/620"


def test_store_app_unknown(client, upstreams, monkeypatch) -> None:
    upstreams(agent={})
    store(monkeypatch, {"/api/appdetails": {"1": {"success": False}}})

    assert client.get("/steam/store/app/1").status_code == 404
