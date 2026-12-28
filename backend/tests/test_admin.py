"""Tests for the /api/admin/verify endpoint."""

import pytest

from app.messages import ERR_ADMIN_PASSWORD_NOT_SET, ERR_ADMIN_WRONG_PASSWORD


def test_verify_success(client, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "s3cret")
    resp = client.post("/api/admin/verify", json={"password": "s3cret"})
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


def test_verify_wrong_password(client, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "s3cret")
    resp = client.post("/api/admin/verify", json={"password": "wrong"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == ERR_ADMIN_WRONG_PASSWORD


def test_verify_password_not_configured(client, monkeypatch):
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    resp = client.post("/api/admin/verify", json={"password": "anything"})
    assert resp.status_code == 500
    assert resp.json()["detail"] == ERR_ADMIN_PASSWORD_NOT_SET


def test_verify_requires_password_field(client):
    resp = client.post("/api/admin/verify", json={})
    assert resp.status_code == 422


@pytest.mark.xfail(raises=TypeError, reason="GA-B10: 全角の誤入力が 500 エラーになる")
def test_verify_wrong_password_with_japanese(client, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "s3cret")
    resp = client.post("/api/admin/verify", json={"password": "ひみつ"})
    assert resp.status_code == 401
