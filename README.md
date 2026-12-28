# game-assets
ゲーム資産管理プロダクト

## 品質チェック

push するたびに GitHub Actions(`.github/workflows/ci.yml`)が次のチェックを実行します。push 前に手元でも確認できます。

```sh
cd backend
pip install -r requirements-dev.txt
ruff check --fix .   # lint(自動修正あり)
ruff format .        # 整形
pytest               # テスト
```

```sh
cd frontend
npm run lint          # ESLint
npm run format        # Prettier で整形
npm run format:check  # 整形済みかの確認のみ
npm test              # テスト
```

```sh
cd infra
terraform fmt
```
