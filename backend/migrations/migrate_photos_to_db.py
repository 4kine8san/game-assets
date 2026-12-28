"""
オリジナル写真ファイルを DB に移行するスクリプト。

実行順序:
  1. photos_to_db.sql の Step 1 を実行（file_data カラム追加）
  2. このスクリプトを実行（ファイル → DB 移行 & ファイル削除）
  3. photos_to_db.sql の Step 3 を実行（file_path カラム削除）

実行方法:
  cd backend
  py migrations/migrate_photos_to_db.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from migrations.photo_files import move_files_to_db


def migrate():
    with SessionLocal() as db:
        move_files_to_db(db, path_column="file_path", data_column="file_data")
    print("次のステップ: photos_to_db.sql の Step 3（DROP COLUMN）を実行してください")


if __name__ == "__main__":
    migrate()
