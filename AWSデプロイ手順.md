# AWS デプロイ手順(EC2 1台同居構成)

社内・少人数利用向けに、**1台の EC2 インスタンス**へ backend(FastAPI)+ frontend(nginx)+ PostgreSQL を docker compose で同居させる構成です。インフラは Terraform で構築します。

## 構成図

```
                 ┌──────────────────────── EC2 (Amazon Linux 2023) ────────────────────────┐
   インターネット │                                                                          │
  ─────80/443───▶│  frontend (nginx)  ──/api/──▶  backend (FastAPI:8000)  ──▶  db (Postgres) │
                 │   静的配信 + プロキシ                  Anthropic / RAWG API ◀──┘  (volume: pgdata) │
                 └──────────────────────────────────────────────────────────────────────────┘
```

- 写真は PostgreSQL に保存(BYTEA)。データは Docker volume `pgdata` に永続化。
- フロントは同一オリジン配信。nginx が `/api` を backend にプロキシするため CORS 問題が起きにくい。

---

## 前提

ローカル(操作端末)に以下が必要:
- [Terraform](https://developer.hashicorp.com/terraform/install) (>= 1.5)
- [AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html)(認証情報を `aws configure` で設定済み)
- SSH クライアント

取得しておく値:
- `ANTHROPIC_API_KEY`(https://console.anthropic.com/)
- `RAWG_API_KEY`(https://rawg.io/apidocs)
- 管理者パスワード(任意に決める)

---

## ステップ1: EC2 キーペアを作成

AWS コンソール → EC2 → キーペア → 「キーペアを作成」(例: `game-assets-key`)。
ダウンロードした `.pem` を安全に保管する(SSH で使用)。

---

## ステップ2: Terraform でインフラ構築

```powershell
cd infra
cp terraform.tfvars.example terraform.tfvars
# terraform.tfvars を編集:
#   key_pair_name      = "game-assets-key"
#   allowed_ssh_cidrs  = ["<自社のグローバルIP>/32"]   ← 強く推奨
#   allowed_http_cidrs = ["<自社のグローバルIP>/32"]   ← 社内限定なら絞る

terraform init
terraform plan
terraform apply
```

完了後、出力された `public_ip` / `app_url` / `ssh_command` を控える。

> EC2 はリージョン `ap-northeast-1`(東京)、`t3.small`、ルートEBS 30GB(暗号化、終了時保持)で作成されます。Elastic IP が付与されるため再起動してもIPは変わりません。

---

## ステップ3: コードと `.env` を EC2 へ配置

### 3-1. 本番用 `.env` を作成(ローカルで)

```powershell
cp .env.example .env
```

`.env` を編集し、`CORS_ORIGINS` に **ステップ2で得たIP**を設定する:

```
POSTGRES_PASSWORD=<強固なパスワード>
ADMIN_PASSWORD=<管理者パスワード>
RAWG_API_KEY=<取得したキー>
ANTHROPIC_API_KEY=<取得したキー>
CORS_ORIGINS=http://<EC2のパブリックIP>
```

### 3-2. EC2 へ転送

リポジトリのルートで実行(`<key.pem>` と `<IP>` は置き換え):

```powershell
# コード一式を転送(.git や node_modules は除外したい場合は git archive 推奨)
scp -i <key.pem> -r backend frontend docker-compose.yml .env ec2-user@<IP>:/opt/game-assets/
```

> Git リポジトリが利用可能なら、EC2 に SSH 後 `git clone` し、`.env` だけ scp で送る方が確実です。

---

## ステップ4: docker compose で起動

```powershell
ssh -i <key.pem> ec2-user@<IP>
```

EC2 内で:

```bash
cd /opt/game-assets
docker compose up -d --build
docker compose ps        # 3つのコンテナが Up になっていることを確認
docker compose logs -f   # 起動ログ確認(Ctrl+C で抜ける)
```

初回は backend 起動時に `Base.metadata.create_all()` が `assets` / `asset_photos` テーブルを作成し、`db` 初回起動時に `seed_masters.sql` がマスタデータを投入します。

---

## ステップ5: 動作確認

ブラウザで `http://<EC2のパブリックIP>` を開く。

- 画面が表示される → frontend OK
- `http://<IP>/api/health` が `{"status":"ok"}` → backend OK
- ドロップダウン(ジャンル等)が表示される → DB / マスタ投入 OK

---

## HTTPS 化(推奨・オプション)

独自ドメインがある場合:

1. Route 53 等で `assets.example.com` を EC2 の Elastic IP に向ける(A レコード)。
2. EC2 で Caddy か nginx + certbot を導入し Let's Encrypt 証明書を取得。
   最も簡単なのは frontend を Caddy に置き換える方法(自動でHTTPS取得・更新)。
3. `.env` の `CORS_ORIGINS` を `https://assets.example.com` に更新し `docker compose up -d` で反映。

> 本格運用するなら、EC2 の前段に ACM 証明書付き ALB を置く構成も検討できます(Terraform 追記で対応可)。

---

## 運用

### アプリの更新デプロイ
```bash
cd /opt/game-assets
# 新しいコードを反映後(git pull または scp)
docker compose up -d --build
```

### データベースのバックアップ
```bash
# ダンプ取得
docker compose exec -T db pg_dump -U postgres game_assets > backup_$(date +%F).sql
# リストア
cat backup_YYYY-MM-DD.sql | docker compose exec -T db psql -U postgres -d game_assets
```
> 定期バックアップは cron + S3 アップロード(`aws s3 cp`)を推奨。写真がDBに入るためダンプは肥大化します。

### ログ確認
```bash
docker compose logs -f backend
docker compose logs -f frontend
```

### 既存DBへのスキーマ変更適用
`backend/migrations/*.sql` は既存DBの更新用です。新規構築では不要ですが、運用中にスキーマ変更が増えた場合:
```bash
cat backend/migrations/<file>.sql | docker compose exec -T db psql -U postgres -d game_assets
```

---

## セキュリティ上の注意

- **アクセス制限**: 社内限定なら `allowed_http_cidrs` / `allowed_ssh_cidrs` を自社IPに絞る。
- **認証**: 管理機能は `ADMIN_PASSWORD` 1個の簡易認証のみ。インターネット公開する場合は認証強化を検討。
- **シークレット**: `.env` は EC2 上のみに置き、Git にコミットしない(`.gitignore` 済み)。より堅牢にするなら AWS Secrets Manager / SSM Parameter Store への移行を検討。
- **写真のDB保存**: 利用増でEBS/DBが肥大化します。将来的には S3 への移行を推奨。
- **HTTPS**: 個人情報やパスワードを扱うため、公開前に HTTPS 化を強く推奨。

---

## コスト目安(東京リージョン・概算)

| 項目 | 月額目安 |
|---|---|
| EC2 t3.small(常時稼働) | 約 $15〜20 |
| EBS gp3 30GB | 約 $2.5 |
| Elastic IP(インスタンスに紐付け中は無料) | $0 |
| Anthropic / RAWG API | 従量(利用量次第) |

> 利用時間が限られるなら、夜間停止(`aws ec2 stop-instances`)でEC2費用を削減できます。

---

## 後片付け(リソース削除)

```powershell
cd infra
terraform destroy
```
> ルートEBSは `delete_on_termination = false` のため、destroy 後に手動削除が必要な場合があります。バックアップを取ってから実施してください。