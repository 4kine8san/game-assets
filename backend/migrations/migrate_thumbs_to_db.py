"""
サムネイルファイルを DB に移行するスクリプト。

実行順序:
  1. thumbs_to_db.sql の Step 1 を実行（thumb_data カラム追加）
  2. このスクリプトを実行（ファイル → DB 移行 & ファイル削除）
  3. thumbs_to_db.sql の Step 3 を実行（thumb_path カラム削除）

実行方法:
  cd backend
  python -m migrations.migrate_thumbs_to_db
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from migrations.photo_files import move_files_to_db


def migrate():
    with SessionLocal() as db:
        move_files_to_db(db, path_column="thumb_path", data_column="thumb_data")
    print("次のステップ: thumbs_to_db.sql の Step 3（DROP COLUMN）を実行してください")


if __name__ == "__main__":
    migrate()
