"""Shared pytest fixtures for the backend API test suite.

Each test runs against a fresh in-memory SQLite database (StaticPool keeps a
single shared connection so data written through the API is visible to the
test's own session, and vice versa). The FastAPI ``get_db`` dependency is
overridden so the app talks to that throwaway database instead of PostgreSQL.
"""

import io
import os

# Point the app's module-level engine at SQLite *before* importing it, so the
# ``Base.metadata.create_all`` call in app.main does not try to reach Postgres.
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Master


@pytest.fixture
def db_engine():
    """A fresh in-memory SQLite engine with all tables created, per test."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def session_factory(db_engine):
    return sessionmaker(bind=db_engine, autoflush=False, autocommit=False)


@pytest.fixture
def client(db_engine, session_factory):
    """TestClient wired to the in-memory database via dependency override."""

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def db(session_factory):
    """A standalone session for direct DB seeding / assertions in tests.

    Use this only between API calls (never while the client request is mid
    flight) so the two sessions don't interleave on the shared connection.
    """
    session: Session = session_factory()
    try:
        yield session
    finally:
        session.close()


def make_image_bytes(
    fmt: str = "PNG", size: tuple[int, int] = (64, 48), color=(200, 30, 30)
) -> bytes:
    """Return the bytes of a real image so uploads pass Pillow verification."""
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()


@pytest.fixture
def image_bytes():
    return make_image_bytes()


# Minimal valid multipart form data for creating an asset. Single source of
# truth shared by the asset_form fixture and the create_asset factory below.
DEFAULT_ASSET_FORM = {
    "name": "ゼルダの伝説",
    "asset_category": "consumer",
    "hardware": "switch",
    "condition": "new",
    "asset_value": "8000",
}


@pytest.fixture
def asset_form():
    """A fresh copy of the minimal valid form data for creating an asset."""
    return dict(DEFAULT_ASSET_FORM)


@pytest.fixture
def create_asset(client):
    """Factory that POSTs an asset and returns the created JSON body."""

    def _create(**overrides):
        data = dict(DEFAULT_ASSET_FORM)
        data.update({k: str(v) for k, v in overrides.items()})
        resp = client.post("/api/assets", data=data)
        assert resp.status_code == 201, resp.text
        return resp.json()

    return _create


@pytest.fixture
def seed_masters(db):
    """Insert a handful of master rows of various types."""
    rows = [
        Master(master_type="hardware", value="switch", label="Nintendo Switch", sort_order=1),
        Master(master_type="hardware", value="ps5", label="PlayStation 5", sort_order=2),
        Master(master_type="genre", value="rpg", label="RPG", sort_order=1),
        Master(master_type="category", value="consumer", label="コンシューマ", sort_order=1),
    ]
    db.add_all(rows)
    db.commit()
    return rows
