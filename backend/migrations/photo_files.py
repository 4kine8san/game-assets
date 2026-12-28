"""写真ファイルを DB に移す処理。migrate_photos_to_db.py と migrate_thumbs_to_db.py で共用する。"""

import os

from sqlalchemy import text
from sqlalchemy.orm import Session


def move_files_to_db(db: Session, path_column: str, data_column: str) -> None:
    """asset_photos の path_column が指すファイルを data_column に保存し、元のファイルを削除する。

    途中で失敗しても写真を失わないよう、ファイルの削除は DB の確定後にまとめて行う。
    """
    # 移行済みの行を含めると、移行後にアプリで変更した写真を古いファイルで上書きしてしまう
    rows = db.execute(
        text(
            f"SELECT id, {path_column} FROM asset_photos"
            f" WHERE {path_column} IS NOT NULL AND {data_column} IS NULL"
        )
    ).fetchall()
    if not rows:
        print("移行対象なし")
        return

    migrated_paths = []
    try:
        for photo_id, path in rows:
            if not os.path.exists(path):
                print(f"  スキップ id={photo_id}: ファイル不在 ({path})")
                continue
            with open(path, "rb") as f:
                data = f.read()
            db.execute(
                text(f"UPDATE asset_photos SET {data_column} = :data WHERE id = :id"),
                {"data": data, "id": photo_id},
            )
            print(f"  保存 id={photo_id}: {path}")
            migrated_paths.append(path)
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"エラー: {e}")
        print("DB の変更を取り消しました。ファイルは削除していません。")
        raise

    _remove_files(migrated_paths)
    skipped = len(rows) - len(migrated_paths)
    print(f"\n完了: {len(migrated_paths)} 件移行, {skipped} 件スキップ")


def _remove_files(paths: list[str]) -> None:
    # 複数の写真が同じファイルを指していることがあるため、重複を除く
    for path in dict.fromkeys(paths):
        try:
            os.remove(path)
        except OSError as e:
            # DB には保存済みなので、残ったファイルは手で消せばよい
            print(f"  削除できませんでした。手動で削除してください: {path} ({e})")
