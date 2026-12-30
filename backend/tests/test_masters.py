"""Tests for the /api/masters/{master_type} endpoint."""

import re
import sqlite3
from pathlib import Path

from app.messages import ERR_INVALID_MASTER_TYPE
from app.routers.masters import VALID_TYPES

BACKEND_DIR = Path(__file__).resolve().parent.parent
SEED_SQL = BACKEND_DIR / "seed_masters.sql"


def _seeded_masters() -> set[tuple[str, str]]:
    with sqlite3.connect(":memory:") as conn:
        conn.executescript(SEED_SQL.read_text(encoding="utf-8"))
        return set(conn.execute("SELECT master_type, value FROM masters"))


def test_seed_sql_covers_every_master_type():
    """新規環境は seed_masters.sql だけで初期化されるため、欠けた種別は画面で選べなくなる。"""
    assert {master_type for master_type, _ in _seeded_masters()} == VALID_TYPES


def test_seed_sql_contains_values_added_by_migrations():
    """新規環境では migrations を流さないため、後から足した値は seed にも必要。"""
    added = set()
    for path in (BACKEND_DIR / "migrations").glob("*.sql"):
        for insert in re.findall(r"INSERT INTO masters.*?;", path.read_text("utf-8"), re.DOTALL):
            added.update(re.findall(r"\(\s*'(\w+)',\s*'(\w+)',", insert))
    assert ("hardware", "other") in added
    assert added <= _seeded_masters()


def test_get_masters_returns_sorted(client, seed_masters):
    resp = client.get("/api/masters/hardware")
    assert resp.status_code == 200
    items = resp.json()
    assert [i["value"] for i in items] == ["switch", "ps5"]  # by sort_order
    assert items[0] == {"value": "switch", "label": "Nintendo Switch"}


def test_get_masters_filters_by_type(client, seed_masters):
    genres = client.get("/api/masters/genre").json()
    assert [i["value"] for i in genres] == ["rpg"]


def test_get_masters_empty_type(client, seed_masters):
    # valid type with no rows seeded
    resp = client.get("/api/masters/edition")
    assert resp.status_code == 200
    assert resp.json() == []


def test_get_masters_invalid_type(client):
    resp = client.get("/api/masters/bogus")
    assert resp.status_code == 404
    assert resp.json()["detail"] == ERR_INVALID_MASTER_TYPE
