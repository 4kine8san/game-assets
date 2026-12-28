"""Tests for the /api/stats/aggregate endpoint."""

import pytest

from app.messages import X_AXIS_LABELS, Y_AXIS_LABELS


def test_aggregate_count_by_hardware(client, create_asset):
    create_asset(name="a", hardware="switch")
    create_asset(name="b", hardware="switch")
    create_asset(name="c", hardware="ps5")

    resp = client.get("/api/stats/aggregate", params={"x_axis": "hardware", "y_axis": "count"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["x_label"] == X_AXIS_LABELS["hardware"]
    assert body["y_label"] == Y_AXIS_LABELS["count"]
    counts = {i["label"]: i["value"] for i in body["items"]}
    assert counts == {"switch": 2.0, "ps5": 1.0}


def test_aggregate_total_value(client, create_asset):
    create_asset(name="a", hardware="switch", asset_value=1000)
    create_asset(name="b", hardware="switch", asset_value=500)

    body = client.get(
        "/api/stats/aggregate", params={"x_axis": "hardware", "y_axis": "total_value"}
    ).json()
    assert body["items"][0]["label"] == "switch"
    assert body["items"][0]["value"] == 1500.0


def test_aggregate_avg_value(client, create_asset):
    create_asset(name="a", hardware="switch", asset_value=1000)
    create_asset(name="b", hardware="switch", asset_value=2000)
    body = client.get(
        "/api/stats/aggregate", params={"x_axis": "hardware", "y_axis": "avg_value"}
    ).json()
    assert body["items"][0]["value"] == 1500.0


def test_aggregate_ordered_by_value_desc(client, create_asset):
    create_asset(name="a", hardware="ps5")
    create_asset(name="b", hardware="switch")
    create_asset(name="c", hardware="switch")
    items = client.get("/api/stats/aggregate").json()["items"]
    # highest count first
    assert items[0]["label"] == "switch"


def test_aggregate_excludes_deleted(client, create_asset):
    a = create_asset(name="a", hardware="switch")
    create_asset(name="b", hardware="switch")
    client.delete(f"/api/assets/{a['id']}")
    counts = {i["label"]: i["value"] for i in client.get("/api/stats/aggregate").json()["items"]}
    assert counts == {"switch": 1.0}


def test_aggregate_excludes_null_and_empty_buckets(client, create_asset):
    create_asset(name="a", hardware="switch")
    # genre defaults to NULL when omitted; should not appear as a bucket
    body = client.get("/api/stats/aggregate", params={"x_axis": "genre"}).json()
    assert body["items"] == []


def test_aggregate_invalid_x_axis(client):
    resp = client.get("/api/stats/aggregate", params={"x_axis": "nope"})
    assert resp.status_code == 400


def test_aggregate_invalid_y_axis(client):
    resp = client.get("/api/stats/aggregate", params={"y_axis": "nope"})
    assert resp.status_code == 400


@pytest.mark.parametrize("x_axis", ["hardware", "asset_category"])
def test_aggregate_accepts_axis(client, create_asset, x_axis):
    create_asset()
    body = client.get("/api/stats/aggregate", params={"x_axis": x_axis}).json()
    assert body["x_label"] == X_AXIS_LABELS[x_axis]
    assert [i["value"] for i in body["items"]] == [1.0]


@pytest.mark.xfail(raises=AssertionError, reason="GA-B2: 画面で選べる「保有状況」が 400 になる")
def test_aggregate_by_ownership_status(client, create_asset):
    create_asset(ownership_status="listed")
    resp = client.get("/api/stats/aggregate", params={"x_axis": "ownership_status"})
    assert resp.status_code == 200
