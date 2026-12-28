# FastAPI バックエンド用イメージ
FROM python:3.12-slim

# Pillow など一部パッケージが実行時に必要とする共有ライブラリ
RUN apt-get update \
    && apt-get install -y --no-install-recommends libjpeg62-turbo zlib1g curl \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# 起動時に app.main:app を本番モード(--reload なし)で起動
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]