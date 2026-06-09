"""Tests for the /api/masters/{master_type} endpoint."""

from app.messages import ERR_INVALID_MASTER_TYPE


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
