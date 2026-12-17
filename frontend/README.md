# WoWs ダッシュボード v2 フロントエンド

Vite + Svelte 5 + TypeScript。最小版（XVM＋個人戦績「総合」）。

## ビルド

```sh
npm install
npm run build   # dist/ が生成される
```

`dist/` は成果物に含める想定（利用側は Node 不要。FastAPI が dist を配信する）。
アセット・API とも相対パスなので、配信パスに依存しない。

## 開発

```sh
npm run dev     # /api は 127.0.0.1:8000 へプロキシ
npm run check   # svelte-check による型チェック
```

## API契約

同一オリジン、相対パスで fetch する。

- `GET api/settings` / `PUT api/settings`（部分更新）
- `GET api/search?q=`
- `GET api/player?nickname=&mode=pvp&refresh=0`
- `GET api/xvm?refresh=0`
- `POST api/shutdown`

UI状態（レイアウト・分割比率・表示項目・自動更新・タブ・表示モード）は
localStorage（キー `wows-dashboard-v2-ui`）に保存する。
XVM文字サイズは settings に保存し、分割比率の初期値は
`settings.xvm_height_ratio`（0〜1 でも % でも可）を使う。
