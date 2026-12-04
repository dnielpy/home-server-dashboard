ART = {"cover": "https://x/570/cover.jpg", "header": "https://x/570/header.jpg"}
STATUS = {
    "worker": "downloading",
    "current": {
        "id": "a1",
        "app_id": 440,
        "name": "Team Fortress 2",
        "kind": "game",
        "art": ART,
        "progress": {"current": {"percent": 12.5}},
    },
    "updates": [{"id": "b2", "app_id": 570, "name": "Dota 2", "kind": "update", "status": "queued", "art": ART}],
    "games": [{"id": "c3", "app_id": 22150, "name": "EU3 Demo", "kind": "game", "status": "paused_for_update"}],
}
LIBRARY = {
    "apps": [
        {
            "app_id": 570,
            "name": "Dota 2",
            "state": "needs_download",
            "last_downloaded_at": "2026-12-01T10:00:00Z",
            "art": ART,
        },
        {"app_id": 3419430, "name": "Bongo Cat", "state": "up_to_date", "last_downloaded_at": "2026-12-03T23:22:26Z"},
        {"app_id": 440, "name": "Team Fortress 2", "state": "needs_download", "last_downloaded_at": None},
        {"app_id": 410, "name": "Portal: First Slice", "state": "unavailable", "last_downloaded_at": None},
    ]
}


def test_steam_summary(client, upstreams) -> None:
    upstreams(engine={"/status": STATUS, "/library": LIBRARY})

    body = client.get("/steam").json()

    # In the cache: up to date, or with an older version waiting for its update
    assert [game["name"] for game in body["cached"]] == ["Bongo Cat", "Dota 2"]
    assert body["cached"][1]["updated_at"] == "2026-12-01T10:00:00Z"
    assert body["cached"][1]["cover"] == ART["cover"]
    assert [(d["name"], d["state"], d["percent"]) for d in body["downloads"]] == [
        ("Team Fortress 2", "running", 12.5),
        ("Dota 2", "queued", None),
        ("EU3 Demo", "paused_for_update", None),
    ]
    assert body["worker"] == "downloading"
    assert body["game_center_url"].endswith(":3030")


def test_steam_without_the_engine(client, upstreams) -> None:
    upstreams(engine={})

    assert client.get("/steam").status_code == 502
