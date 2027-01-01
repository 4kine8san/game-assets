"""Tests for the /api/assets endpoints (CRUD, listing, download, copy)."""

import csv
import io
import json

import pytest
from sqlalchemy import event

from app.messages import COPY_NAME_SUFFIX, ERR_ASSET_NOT_FOUND
from app.models import Asset


# ── create ───────────────────────────────────────────────
def test_create_asset_minimal(client, asset_form):
    resp = client.post("/api/assets", data=asset_form)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["id"] > 0
    assert body["name"] == "ゼルダの伝説"
    assert body["hardware"] == "switch"
    assert body["asset_value"] == 8000
    assert body["ownership_status"] == "holding"  # default
    assert body["photos"] == []
    assert body["thumbnail_url"] is None


def test_create_asset_with_photo(client, asset_form, image_bytes):
    resp = client.post(
        "/api/assets",
        data=asset_form,
        files=[("photos", ("box.png", image_bytes, "image/png"))],
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert len(body["photos"]) == 1
    photo = body["photos"][0]
    assert photo["file_name"] == "box.png"
    assert photo["url"] == f"/api/photos/{photo['id']}"
    assert photo["thumb_url"] == f"/api/photos/{photo['id']}/thumb"
    # first photo's thumb becomes the asset thumbnail
    assert body["thumbnail_url"] == photo["thumb_url"]


def test_create_asset_rejects_non_image(client, asset_form):
    resp = client.post(
        "/api/assets",
        data=asset_form,
        files=[("photos", ("fake.png", b"this is not an image", "image/png"))],
    )
    assert resp.status_code == 422


def test_create_asset_requires_name(client, asset_form):
    del asset_form["name"]
    resp = client.post("/api/assets", data=asset_form)
    assert resp.status_code == 422


def test_create_asset_requires_positive_value(client, asset_form):
    asset_form["asset_value"] = "0"
    resp = client.post("/api/assets", data=asset_form)
    assert resp.status_code == 422


def test_create_asset_requires_hardware(client, asset_form):
    asset_form["hardware"] = ""
    resp = client.post("/api/assets", data=asset_form)
    assert resp.status_code == 422


# ── read ─────────────────────────────────────────────────
def test_get_asset(client, create_asset):
    created = create_asset(name="メトロイド")
    resp = client.get(f"/api/assets/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "メトロイド"


def test_get_asset_not_found(client):
    resp = client.get("/api/assets/99999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == ERR_ASSET_NOT_FOUND


# ── update ───────────────────────────────────────────────
def test_update_asset(client, create_asset):
    created = create_asset()
    resp = client.put(
        f"/api/assets/{created['id']}",
        json={"name": "新しい名前", "asset_value": 12345},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "新しい名前"
    assert body["asset_value"] == 12345
    # untouched field is preserved
    assert body["hardware"] == "switch"


def test_update_asset_partial_does_not_clobber(client, create_asset):
    created = create_asset(maker="Nintendo")
    client.put(f"/api/assets/{created['id']}", json={"genre": "rpg"})
    body = client.get(f"/api/assets/{created['id']}").json()
    assert body["genre"] == "rpg"
    assert body["maker"] == "Nintendo"


def test_update_asset_not_found(client):
    resp = client.put("/api/assets/99999", json={"name": "x"})
    assert resp.status_code == 404


def test_update_asset_value_out_of_range(client, create_asset):
    created = create_asset()
    resp = client.put(f"/api/assets/{created['id']}", json={"asset_value": 0})
    assert resp.status_code == 422


# ── soft delete ──────────────────────────────────────────
def test_delete_asset_is_soft(client, create_asset, db):
    created = create_asset()
    resp = client.delete(f"/api/assets/{created['id']}")
    assert resp.status_code == 204

    # no longer retrievable through the API
    assert client.get(f"/api/assets/{created['id']}").status_code == 404
    # but the row still exists with deleted_at populated
    row = db.query(Asset).filter(Asset.id == created["id"]).first()
    assert row is not None
    assert row.deleted_at is not None


def test_delete_asset_not_found(client):
    assert client.delete("/api/assets/99999").status_code == 404


def test_deleted_asset_excluded_from_list(client, create_asset):
    create_asset(name="のこす")
    drop = create_asset(name="けす")
    client.delete(f"/api/assets/{drop['id']}")

    names = [a["name"] for a in client.get("/api/assets").json()["items"]]
    assert "のこす" in names
    assert "けす" not in names


# ── copy ─────────────────────────────────────────────────
def test_copy_asset(client, create_asset):
    src = create_asset(name="オリジナル", maker="Capcom", ownership_status="transferred")
    resp = client.post(f"/api/assets/{src['id']}/copy")
    assert resp.status_code == 201
    body = resp.json()
    assert body["id"] != src["id"]
    assert body["name"] == "オリジナル" + COPY_NAME_SUFFIX
    assert body["maker"] == "Capcom"
    # copies always reset to 'holding' regardless of source
    assert body["ownership_status"] == "holding"


def test_copy_asset_not_found(client):
    assert client.post("/api/assets/99999/copy").status_code == 404


# ── list: filtering, sorting, pagination ─────────────────
def test_list_empty(client):
    body = client.get("/api/assets").json()
    assert body == {"items": [], "total": 0, "page": 1, "limit": 50, "total_pages": 1}


def test_list_filter_by_hardware(client, create_asset):
    create_asset(name="A", hardware="switch")
    create_asset(name="B", hardware="ps5")
    body = client.get("/api/assets", params={"hardware": "ps5"}).json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "B"


def test_list_filter_by_genre_and_category(client, create_asset):
    create_asset(name="A", genre="rpg", asset_category="consumer")
    create_asset(name="B", genre="action", asset_category="arcade")
    body = client.get("/api/assets", params={"genre": "rpg"}).json()
    assert [a["name"] for a in body["items"]] == ["A"]
    body = client.get("/api/assets", params={"asset_category": "arcade"}).json()
    assert [a["name"] for a in body["items"]] == ["B"]


def test_list_search_matches_name_and_maker(client, create_asset):
    create_asset(name="スーパーマリオ", maker="任天堂")
    create_asset(name="ソニック", maker="セガ")
    body = client.get("/api/assets", params={"search": "マリオ"}).json()
    assert [a["name"] for a in body["items"]] == ["スーパーマリオ"]
    body = client.get("/api/assets", params={"search": "セガ"}).json()
    assert [a["name"] for a in body["items"]] == ["ソニック"]


@pytest.mark.parametrize(
    ("search", "expected"), [("100%", ["100%オレンジ"]), ("a_b", ["A_B"]), ("/", ["1/2"])]
)
def test_list_search_treats_symbols_literally(client, create_asset, search, expected):
    for name in ("100%オレンジ", "100点", "A_B", "AxB", "1/2"):
        create_asset(name=name)
    body = client.get("/api/assets", params={"search": search}).json()
    assert [a["name"] for a in body["items"]] == expected


def test_list_filter_by_ownership_status(client, create_asset):
    create_asset(name="持っている", ownership_status="holding")
    create_asset(name="譲った", ownership_status="transferred")
    body = client.get("/api/assets", params={"ownership_status": "transferred"}).json()
    assert [a["name"] for a in body["items"]] == ["譲った"]


def test_list_sort_by_value_desc(client, create_asset):
    create_asset(name="安い", asset_value=1000)
    create_asset(name="高い", asset_value=9000)
    body = client.get("/api/assets", params={"sort_by": "asset_value", "sort_dir": "desc"}).json()
    assert [a["name"] for a in body["items"]] == ["高い", "安い"]


def test_list_sort_by_name_asc_default(client, create_asset):
    create_asset(name="B")
    create_asset(name="A")
    body = client.get("/api/assets").json()
    assert [a["name"] for a in body["items"]] == ["A", "B"]


def test_list_pagination(client, create_asset):
    for i in range(5):
        create_asset(name=f"item-{i}")
    page1 = client.get("/api/assets", params={"page": 1, "limit": 2}).json()
    assert page1["total"] == 5
    assert page1["total_pages"] == 3
    assert len(page1["items"]) == 2

    page3 = client.get("/api/assets", params={"page": 3, "limit": 2}).json()
    assert len(page3["items"]) == 1


@pytest.mark.parametrize("sort_dir", ["asc", "desc"])
def test_list_order_of_equal_values_is_fixed(client, create_asset, db_engine, sort_dir):
    """並べ替えの最後のキーが一意でないと、PostgreSQL ではページの間で重複や抜けが出る。"""
    for _ in range(3):
        create_asset(name="同じ名前")
    statements = []
    event.listen(db_engine, "before_cursor_execute", lambda *args: statements.append(args[2]))
    params = {"limit": 1, "sort_dir": sort_dir}
    ids = [
        client.get("/api/assets", params={**params, "page": page}).json()["items"][0]["id"]
        for page in (1, 2, 3)
    ]
    assert ids == sorted(set(ids))
    paged = [s for s in statements if "ORDER BY assets.name" in s]
    assert len(paged) == 3
    assert all("assets.id" in s.split("ORDER BY")[1] for s in paged)


def test_list_rejects_bad_pagination(client):
    assert client.get("/api/assets", params={"page": 0}).status_code == 422
    assert client.get("/api/assets", params={"limit": 999}).status_code == 422


# ── download (CSV / JSON) ────────────────────────────────
def test_download_json(client, create_asset):
    create_asset(name="ダウンロード対象", asset_value=4200)
    resp = client.get("/api/assets/download", params={"format": "json"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/json")
    assert "attachment" in resp.headers["content-disposition"]
    rows = json.loads(resp.content.decode("utf-8"))
    assert rows[0]["name"] == "ダウンロード対象"
    assert rows[0]["asset_value"] == 4200


def test_download_csv(client, create_asset):
    create_asset(name="CSV対象")
    resp = client.get("/api/assets/download", params={"format": "csv"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    # utf-8-sig BOM so Excel renders Japanese correctly
    text = resp.content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    assert rows[0]["name"] == "CSV対象"


def test_download_defaults_to_csv(client, create_asset):
    create_asset()
    resp = client.get("/api/assets/download")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")


def test_download_invalid_format(client):
    resp = client.get("/api/assets/download", params={"format": "xml"})
    assert resp.status_code == 400


def test_download_respects_filters(client, create_asset):
    create_asset(name="switch機", hardware="switch")
    create_asset(name="ps5機", hardware="ps5")
    resp = client.get("/api/assets/download", params={"format": "json", "hardware": "switch"})
    rows = json.loads(resp.content.decode("utf-8"))
    assert [r["name"] for r in rows] == ["switch機"]


def test_download_respects_ownership_status(client, create_asset):
    create_asset(name="持っている", ownership_status="holding")
    create_asset(name="譲った", ownership_status="transferred")
    params = {"format": "json", "ownership_status": "transferred"}
    rows = client.get("/api/assets/download", params=params).json()
    assert [r["name"] for r in rows] == ["譲った"]


@pytest.mark.parametrize("field", ["name", "asset_category", "ownership_status"])
def test_update_rejects_null_for_required_field(client, create_asset, field):
    asset = create_asset()
    assert client.put(f"/api/assets/{asset['id']}", json={field: None}).status_code == 422


@pytest.mark.parametrize(
    "field", ["name", "asset_category", "hardware", "condition", "ownership_status"]
)
def test_update_rejects_empty_string_for_required_field(client, create_asset, field):
    asset = create_asset()
    assert client.put(f"/api/assets/{asset['id']}", json={field: ""}).status_code == 422
