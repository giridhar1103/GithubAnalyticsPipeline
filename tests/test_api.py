"""Runs the API against a small DuckDB cache with the same tables as production."""

from datetime import datetime, timedelta

import duckdb
import pytest
from fastapi.testclient import TestClient

from api.app.main import app
from app.settings import get_settings

RANKED = {
    "push_user": ("actor_login", "push_count"),
    "pr_org": ("org_login", "pr_count"),
    "pr_repo": ("repo_name", "pr_count"),
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "dashboard.duckdb"
    today = datetime.now().replace(hour=6, minute=0, second=0, microsecond=0)
    recent, old = today - timedelta(days=2), today - timedelta(days=90)

    con = duckdb.connect(str(path))
    for table, (key, metric) in {"event_type": ("event_type", "event_count"), **RANKED}.items():
        con.execute(f"CREATE TABLE {table}_daily (event_day DATE, {key} VARCHAR, {metric} BIGINT)")
        con.execute(f"CREATE TABLE {table}_hourly (event_hour_ts TIMESTAMP, {key} VARCHAR, {metric} BIGINT)")
        for moment, name, count in ((recent, "a", 5), (recent, "b", 3), (old, "b", 100)):
            con.execute(f"INSERT INTO {table}_daily VALUES (?, ?, ?)", [moment.date(), name, count])
            con.execute(f"INSERT INTO {table}_hourly VALUES (?, ?, ?)", [moment, name, count])
    con.close()

    monkeypatch.setattr(get_settings(), "dashboard_db_path", str(path))
    return TestClient(app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("preset,total", [("1h", 8), ("7d", 8), ("30d", 8), ("max", 108)])
def test_summary_respects_the_preset(client, preset, total):
    assert client.get(f"/api/gh/summary?preset={preset}").json()["total_events"] == total


@pytest.mark.parametrize("path,key", [
    ("top-push-users", "actor_login"), ("top-pr-orgs", "org_login"), ("top-pr-repos", "repo_name"),
])
def test_rankings_change_with_the_window(client, path, key):
    week = client.get(f"/api/gh/{path}?preset=7d").json()["rows"]
    everything = client.get(f"/api/gh/{path}?preset=max&limit=1").json()["rows"]
    assert [row[key] for row in week] == ["a", "b"]
    assert [row[key] for row in everything] == ["b"]


def test_unknown_preset_is_rejected(client):
    assert client.get("/api/gh/summary?preset=2y").status_code == 422
