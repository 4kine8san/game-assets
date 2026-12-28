"""Tests for /api/search/game-info.

The external RAWG and Anthropic calls are replaced with stubs so the tests
exercise the endpoint's orchestration and error handling without network access.
"""

import asyncio
import logging

import httpx

import app.routers.search as search
from app.messages import ERR_ANTHROPIC_API_KEY_MISSING, ERR_RAWG_API_KEY_MISSING


def test_missing_rawg_key(client, monkeypatch):
    monkeypatch.delenv("RAWG_API_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    resp = client.post("/api/search/game-info", json={"title": "マリオ"})
    assert resp.status_code == 503
    assert resp.json()["detail"] == ERR_RAWG_API_KEY_MISSING


def test_missing_anthropic_key(client, monkeypatch):
    monkeypatch.setenv("RAWG_API_KEY", "x")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    resp = client.post("/api/search/game-info", json={"title": "マリオ"})
    assert resp.status_code == 503
    assert resp.json()["detail"] == ERR_ANTHROPIC_API_KEY_MISSING


def test_game_found(client, monkeypatch):
    monkeypatch.setenv("RAWG_API_KEY", "x")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")

    async def fake_metadata(title, api_key):
        return {
            "maker": "任天堂",
            "genre": "action",
            "release_year": "1985",
            "official_url": "https://example.com",
            "source_title": "Super Mario Bros.",
        }

    async def fake_prices(title, hardware):
        return 3000, 6000

    monkeypatch.setattr(search, "_fetch_metadata_from_rawg", fake_metadata)
    monkeypatch.setattr(search, "_fetch_prices_via_claude", fake_prices)

    resp = client.post("/api/search/game-info", json={"title": "マリオ", "hardware": "fc"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["found"] is True
    assert body["maker"] == "任天堂"
    assert body["release_year"] == "1985"
    assert body["source_title"] == "Super Mario Bros."
    assert body["price_used"] == 3000
    assert body["price_new"] == 6000


def test_game_not_found_returns_found_false(client, monkeypatch):
    monkeypatch.setenv("RAWG_API_KEY", "x")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")

    async def empty_metadata(title, api_key):
        return {}

    async def no_prices(title, hardware):
        return None, None

    monkeypatch.setattr(search, "_fetch_metadata_from_rawg", empty_metadata)
    monkeypatch.setattr(search, "_fetch_prices_via_claude", no_prices)

    resp = client.post("/api/search/game-info", json={"title": "存在しないゲーム"})
    assert resp.status_code == 200
    assert resp.json()["found"] is False


def test_metadata_found_but_prices_unavailable(client, monkeypatch):
    monkeypatch.setenv("RAWG_API_KEY", "x")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")

    async def fake_metadata(title, api_key):
        return {"maker": "セガ", "source_title": "Sonic"}

    async def no_prices(title, hardware):
        return None, None

    monkeypatch.setattr(search, "_fetch_metadata_from_rawg", fake_metadata)
    monkeypatch.setattr(search, "_fetch_prices_via_claude", no_prices)

    resp = client.post("/api/search/game-info", json={"title": "ソニック"})
    body = resp.json()
    assert body["found"] is True
    assert body["maker"] == "セガ"
    assert body["price_used"] is None
    assert body["price_new"] is None


def test_rawg_key_is_not_logged(monkeypatch, caplog):
    """httpx はリクエスト URL をログに出すため、API キーが残らないことを確認する。"""
    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"results": []}))
    monkeypatch.setattr(
        search.httpx, "AsyncClient", lambda **kwargs: real_client(transport=transport, **kwargs)
    )

    # caplog.set_level(..., logger="httpx") は対策そのものを上書きするため、ルートだけ下げる
    caplog.set_level(logging.DEBUG)
    asyncio.run(search._fetch_metadata_from_rawg("マリオ", "SECRET-KEY"))

    assert "SECRET-KEY" not in caplog.text
