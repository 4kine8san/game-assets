"""Tests for photo management on assets and the /api/photos serving endpoints."""

import io

import pytest
from PIL import Image
from sqlalchemy import event

from app.messages import ERR_ASSET_NOT_FOUND, ERR_PHOTO_NOT_FOUND, ERR_THUMBNAIL_NOT_FOUND

from .conftest import make_image_bytes


@pytest.fixture
def asset_with_photos(client, create_asset):
    """An asset created with two photos; returns the asset JSON body."""
    created = create_asset()
    resp = client.post(
        f"/api/assets/{created['id']}/photos",
        files=[
            ("photos", ("a.png", make_image_bytes(), "image/png")),
            ("photos", ("b.png", make_image_bytes(color=(10, 200, 10)), "image/png")),
        ],
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_list_does_not_read_original_photos(client, asset_with_photos, db_engine):
    statements = []

    @event.listens_for(db_engine, "before_cursor_execute")
    def record(conn, cursor, statement, *args):
        statements.append(statement)

    [item] = client.get("/api/assets").json()["items"]
    assert len(item["photos"]) == 2
    assert any("asset_photos" in s for s in statements)
    assert not any("file_data" in s for s in statements)


# ── add photos ───────────────────────────────────────────
def test_add_photos(asset_with_photos):
    photos = asset_with_photos["photos"]
    assert len(photos) == 2
    assert [p["file_name"] for p in photos] == ["a.png", "b.png"]
    assert [p["sort_order"] for p in photos] == [0, 1]


def test_add_photos_appends_after_existing(client, asset_with_photos):
    asset_id = asset_with_photos["id"]
    resp = client.post(
        f"/api/assets/{asset_id}/photos",
        files=[("photos", ("c.png", make_image_bytes(), "image/png"))],
    )
    body = resp.json()
    assert len(body["photos"]) == 3
    # new photo's sort_order continues past the existing max
    assert body["photos"][-1]["sort_order"] == 2


def test_add_photos_asset_not_found(client):
    resp = client.post(
        "/api/assets/99999/photos",
        files=[("photos", ("a.png", make_image_bytes(), "image/png"))],
    )
    assert resp.status_code == 404
    assert resp.json()["detail"] == ERR_ASSET_NOT_FOUND


def test_add_photos_rejects_non_image(client, create_asset):
    created = create_asset()
    resp = client.post(
        f"/api/assets/{created['id']}/photos",
        files=[("photos", ("a.png", b"nope", "image/png"))],
    )
    assert resp.status_code == 422


# ── reorder ──────────────────────────────────────────────
def test_reorder_photos(client, asset_with_photos):
    asset_id = asset_with_photos["id"]
    ids = [p["id"] for p in asset_with_photos["photos"]]
    reversed_ids = list(reversed(ids))
    resp = client.put(
        f"/api/assets/{asset_id}/photos/reorder",
        json={"photo_ids": reversed_ids},
    )
    assert resp.status_code == 200
    # response photos are ordered by sort_order, so order should now be reversed
    assert [p["id"] for p in resp.json()["photos"]] == reversed_ids


def test_reorder_ignores_unknown_ids(client, asset_with_photos):
    asset_id = asset_with_photos["id"]
    ids = [p["id"] for p in asset_with_photos["photos"]]
    resp = client.put(
        f"/api/assets/{asset_id}/photos/reorder",
        json={"photo_ids": [99999, *ids]},
    )
    assert resp.status_code == 200
    assert len(resp.json()["photos"]) == 2


def test_reorder_asset_not_found(client):
    resp = client.put("/api/assets/99999/photos/reorder", json={"photo_ids": [1]})
    assert resp.status_code == 404


# ── rotate ───────────────────────────────────────────────
def test_rotate_photo_90_degrees(client, asset_with_photos):
    asset_id = asset_with_photos["id"]
    photo = asset_with_photos["photos"][0]

    # original image is 64x48 (landscape)
    before = client.get(f"/api/photos/{photo['id']}")
    w0, h0 = Image.open(io.BytesIO(before.content)).size
    assert (w0, h0) == (64, 48)

    resp = client.post(
        f"/api/assets/{asset_id}/photos/{photo['id']}/rotate",
        json={"degrees": 90},
    )
    assert resp.status_code == 200

    after = client.get(f"/api/photos/{photo['id']}")
    w1, h1 = Image.open(io.BytesIO(after.content)).size
    # a 90° rotation swaps width and height
    assert (w1, h1) == (48, 64)


def test_jpeg_with_multiple_images_can_be_added_and_rotated(client, create_asset):
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48)).save(
        buffer, "MPO", save_all=True, append_images=[Image.new("RGB", (32, 24))]
    )
    photos_url = f"/api/assets/{create_asset()['id']}/photos"
    resp = client.post(photos_url, files=[("photos", ("a.jpg", buffer.getvalue(), "image/jpeg"))])
    assert resp.status_code == 200, resp.text
    [photo] = resp.json()["photos"]

    resp = client.post(f"{photos_url}/{photo['id']}/rotate", json={"degrees": 90})
    assert resp.status_code == 200
    rotated = Image.open(io.BytesIO(client.get(f"/api/photos/{photo['id']}").content))
    assert (rotated.format, rotated.size) == ("JPEG", (48, 64))


def test_rotate_photo_zero_is_noop(client, asset_with_photos):
    asset_id = asset_with_photos["id"]
    photo = asset_with_photos["photos"][0]
    resp = client.post(
        f"/api/assets/{asset_id}/photos/{photo['id']}/rotate",
        json={"degrees": 0},
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == photo["id"]


def test_rotate_photo_rejects_out_of_range(client, asset_with_photos):
    asset_id = asset_with_photos["id"]
    photo = asset_with_photos["photos"][0]
    resp = client.post(
        f"/api/assets/{asset_id}/photos/{photo['id']}/rotate",
        json={"degrees": 400},
    )
    assert resp.status_code == 422


def test_rotate_photo_not_found(client, create_asset):
    created = create_asset()
    resp = client.post(
        f"/api/assets/{created['id']}/photos/99999/rotate",
        json={"degrees": 90},
    )
    assert resp.status_code == 404


# ── delete photo ─────────────────────────────────────────
def test_delete_photo(client, asset_with_photos):
    asset_id = asset_with_photos["id"]
    photo = asset_with_photos["photos"][0]
    resp = client.delete(f"/api/assets/{asset_id}/photos/{photo['id']}")
    assert resp.status_code == 204

    remaining = client.get(f"/api/assets/{asset_id}").json()["photos"]
    assert photo["id"] not in [p["id"] for p in remaining]
    assert len(remaining) == 1


def test_delete_photo_not_found(client, create_asset):
    created = create_asset()
    resp = client.delete(f"/api/assets/{created['id']}/photos/99999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == ERR_PHOTO_NOT_FOUND


# ── serving photos ───────────────────────────────────────
def test_serve_photo_returns_bytes_with_mime(client, asset_with_photos):
    photo = asset_with_photos["photos"][0]
    resp = client.get(f"/api/photos/{photo['id']}")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert resp.headers["cache-control"] == "no-cache, no-store, must-revalidate"
    assert len(resp.content) > 0


def test_serve_thumb(client, asset_with_photos):
    photo = asset_with_photos["photos"][0]
    resp = client.get(f"/api/photos/{photo['id']}/thumb")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/jpeg"
    # thumbnail fits within the 320x320 bounding box
    w, h = Image.open(io.BytesIO(resp.content)).size
    assert w <= 320 and h <= 320


def test_serve_photo_not_found(client):
    resp = client.get("/api/photos/99999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == ERR_PHOTO_NOT_FOUND


def test_serve_thumb_not_found(client):
    resp = client.get("/api/photos/99999/thumb")
    assert resp.status_code == 404
    assert resp.json()["detail"] == ERR_THUMBNAIL_NOT_FOUND


def test_photos_of_deleted_asset_cannot_be_changed(client, asset_with_photos):
    asset_id, photo_id = asset_with_photos["id"], asset_with_photos["photos"][0]["id"]
    original = client.get(f"/api/photos/{photo_id}").content
    client.delete(f"/api/assets/{asset_id}")

    path = f"/api/assets/{asset_id}/photos/{photo_id}"
    assert client.post(f"{path}/rotate", json={"degrees": 90}).status_code == 404
    assert client.delete(path).status_code == 404
    assert client.get(f"/api/photos/{photo_id}").content == original
