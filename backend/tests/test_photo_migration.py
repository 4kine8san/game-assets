"""写真ファイルを DB に移すスクリプトのテスト。失敗しても写真を失わないことを確認する。"""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from migrations.photo_files import move_files_to_db


@pytest.fixture
def db():
    # 移行前の表には、現在のモデルに無い file_path 列がある
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with Session(engine) as session:
        session.execute(
            text(
                "CREATE TABLE asset_photos (id INTEGER PRIMARY KEY, file_path TEXT, file_data BLOB)"
            )
        )
        session.commit()
        yield session
    engine.dispose()


def add_photo(db, path, data=None):
    db.execute(
        text("INSERT INTO asset_photos (file_path, file_data) VALUES (:path, :data)"),
        {"path": str(path), "data": data},
    )
    db.commit()


def saved_data(db):
    return list(db.execute(text("SELECT file_data FROM asset_photos ORDER BY id")).scalars())


def migrate(db):
    move_files_to_db(db, path_column="file_path", data_column="file_data")


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "1.jpg"
    path.write_bytes(b"photo-1")
    return path


def test_saves_data_and_removes_files(db, photo, tmp_path):
    add_photo(db, photo)
    add_photo(db, tmp_path / "missing.jpg")
    migrate(db)
    assert saved_data(db) == [b"photo-1", None]
    assert not photo.exists()


def test_files_remain_when_a_later_photo_fails(db, photo, tmp_path):
    unreadable = tmp_path / "2.jpg"
    unreadable.mkdir()  # 存在するが、ファイルとしては読めない
    add_photo(db, photo)
    add_photo(db, unreadable)
    with pytest.raises(OSError):
        migrate(db)
    assert saved_data(db) == [None, None]
    assert photo.read_bytes() == b"photo-1"


def test_files_remain_when_commit_fails(db, photo, monkeypatch):
    add_photo(db, photo)

    def fail():
        raise RuntimeError("接続が切れました")

    monkeypatch.setattr(db, "commit", fail)
    with pytest.raises(RuntimeError):
        migrate(db)
    assert saved_data(db) == [None]
    assert photo.exists()


def test_photos_sharing_one_file_are_all_saved(db, photo):
    add_photo(db, photo)
    add_photo(db, photo)
    migrate(db)
    assert saved_data(db) == [b"photo-1", b"photo-1"]
    assert not photo.exists()


def test_already_migrated_photo_is_not_overwritten(db, photo):
    add_photo(db, photo, data=b"rotated")
    migrate(db)
    assert saved_data(db) == [b"rotated"]


def test_undeletable_file_does_not_undo_migration(db, photo, monkeypatch, capsys):
    add_photo(db, photo)

    def deny(path):
        raise PermissionError("使用中")

    monkeypatch.setattr("migrations.photo_files.os.remove", deny)
    migrate(db)
    assert saved_data(db) == [b"photo-1"]
    assert str(photo) in capsys.readouterr().out
