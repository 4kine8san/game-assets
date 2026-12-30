"""Tests for /api/search/game-info.

The external RAWG and Anthropic calls are replaced with stubs so the tests
exercise the endpoint's orchestration and error handling without network access.
"""

import asyncio
import logging
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException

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


# ── RAWG の応答の読み取り ────────────────────────────────
@pytest.fixture
def rawg(monkeypatch):
    """RAWG の代わりに、指定した検索結果と詳細を返す。"""

    def fetch(game=None, detail=None, search_status=200, unreachable=None):
        def respond(request):
            if request.url.path == unreachable:
                raise httpx.ConnectTimeout("接続できません")
            if request.url.path == "/api/games":
                results = [game] if game else []
                return httpx.Response(search_status, json={"results": results})
            if detail is None:
                return httpx.Response(500)
            return httpx.Response(200, json=detail)

        real_client = httpx.AsyncClient
        monkeypatch.setattr(
            search.httpx,
            "AsyncClient",
            lambda **kwargs: real_client(transport=httpx.MockTransport(respond), **kwargs),
        )
        try:
            return asyncio.run(search._fetch_metadata_from_rawg("マリオ", "key"))
        finally:
            monkeypatch.setattr(search.httpx, "AsyncClient", real_client)

    return fetch


def test_rawg_fields_are_converted(rawg):
    game = {
        "id": 1,
        "name": "Super Mario",
        "released": "1985-09-13",
        "genres": [{"slug": "massively-multiplayer"}, {"slug": "role-playing-games-rpg"}],
    }
    detail = {"developers": [{"name": "A"}, {"name": "B"}], "website": "https://example.com"}
    assert rawg(game, detail) == {
        "maker": "A, B",
        "genre": "rpg",
        "release_year": "1985",
        "official_url": "https://example.com",
        "source_title": "Super Mario",
    }


def test_rawg_uses_publisher_when_developer_is_unknown(rawg):
    detail = {"developers": [], "publishers": [{"name": "任天堂"}], "website": ""}
    result = rawg({"id": 1, "name": "x"}, detail)
    assert result["maker"] == "任天堂"
    assert result["official_url"] is None


def test_rawg_keeps_search_result_when_detail_fails(rawg):
    result = rawg({"id": 1, "name": "x", "released": None})
    assert result["source_title"] == "x"
    assert result["maker"] is result["release_year"] is None


def test_rawg_keeps_search_result_when_detail_is_unreachable(rawg):
    result = rawg({"id": 1, "name": "x"}, unreachable="/api/games/1")
    assert (result["source_title"], result["maker"]) == ("x", None)


def test_rawg_without_result(rawg):
    assert rawg() == {}


@pytest.mark.parametrize("failure", [{"search_status": 500}, {"unreachable": "/api/games"}])
def test_rawg_failure_is_reported_as_bad_gateway(rawg, failure):
    with pytest.raises(HTTPException) as error:
        rawg(**failure)
    assert error.value.status_code == 502


# ── Claude が答えた価格の読み取り ────────────────────────
@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ('{"price_used": 3000, "price_new": 6000}', (3000, 6000)),
        ('調べました。\n```json\n{"price_used": 3000.0, "price_new": null}\n```', (3000, None)),
        ('{"price_used": "3000円", "price_new": 6000}', (None, 6000)),
        ('{"price_used": 3000,}', (None, None)),
        ("見つかりませんでした", (None, None)),
        (RuntimeError("API エラー"), (None, None)),
    ],
)
def test_prices_are_read_from_answer(monkeypatch, answer, expected):
    async def create(**kwargs):
        if isinstance(answer, Exception):
            raise answer
        blocks = [
            SimpleNamespace(type="server_tool_use"),
            SimpleNamespace(type="text", text=answer),
        ]
        return SimpleNamespace(content=blocks)

    claude = SimpleNamespace(messages=SimpleNamespace(create=create))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(search.anthropic, "AsyncAnthropic", lambda api_key: claude)
    assert asyncio.run(search._fetch_prices_via_claude("マリオ", "fc")) == expected


def test_prices_are_skipped_without_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert asyncio.run(search._fetch_prices_via_claude("マリオ", None)) == (None, None)
