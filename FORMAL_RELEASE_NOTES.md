# WoWsダッシュボード 正式版（1.0.0）準備メモ

作業コピー `wows_dashboard_v2_formal_work` での準備結果。
現行 `wows_dashboard_v2` は変更していない。正式版Zip/exeの出力・配布は未実施
（ユーザー指示により次回）。

## 変更点

### バージョン統一（1.0.0）
- `server.py` VERSION、`frontend/package.json` / `package-lock.json`（ルート2箇所）、
  `version_info_v2.txt`（FileVersion/ProductVersion/filevers/prodvers）、
  README・API契約の表記を 1.0.0 に統一。
- `launcher_v2.py` の旧サーバー判定は旧版（"v2" / "0.10.0"）も認識したまま。
  上書き更新時に旧常駐サーバーを再起動できる。
- `CHANGELOG.md` を新設し、1.0.0・0.10.0・0.9系以前の主な変更を記録。
  READMEから参照し、通常ビルドの配布フォルダにも同梱する。

### セキュリティ（課題4）
- 新規 `security.py`（純関数）に判定を分離。サーバー起動ごとに
  `secrets.token_urlsafe(32)` でCSRFトークンを生成。
- 全APIで Host がローカル（127.0.0.1/localhost/::1）でなければ403
  （DNSリバインディング対策）。Originが付いていてローカルオリジンで
  なければ403（外部サイトからのCSRF対策。開発時のViteプロキシ
  localhost:5173 → 127.0.0.1:8000 はローカル同士として許可）。
- 状態変更系（POST/PUT）と、設定取得など秘密・個人データを含むGETは
  `X-CSRF-Token` ヘッダ必須。無認証は `GET /api/health`（バージョンのみ）と
  `GET /api/csrf-token`（トークン取得。外部サイトはCORSで応答を読めない）のみ。
  Application IDを含む `/api/settings` はトークン無し・外部Originでは読めない。
- フロント `lib/api.ts` がトークンを取得・キャッシュし全APIリクエストに付与。
  CSVダウンロードもトークン必須化し、素リンクからfetch+Blob保存へ変更
  （`downloadShipsCsv`、ファイル名はContent-Dispositionから取得）。
- ランチャーの旧サーバー停止（`_stop_server`）はトークンを取得して付ける。
  旧版にはトークンAPIが無いため取得失敗時は無トークンで送り、旧版の
  終了（無認証）も従来通り効く。専用ウィンドウ・通常ブラウザ・デモモード・
  終了ボタンは従来導線のまま（テスト＋実サーバースモークで確認）。
- 脅威モデルは「外部Webサイトからブラウザ経由で叩かれること」。
  同一PC上の別プロセスは対象外（設定ファイル自体を読めるため）。

### 自動テスト（課題1）
- `tests/` に36件。計算（PR・調整PR・相関r・戦闘力・連勝・ソロ/プラ判定）、
  DB（重複記録防止・勝敗/区分自動判定・判定不能・旧スキーマ
  マイグレーション・スナップショット）、不明除外、設定保存（未知キー保持）、
  APIセキュリティ（外部Origin/不正Host/トークン無し拒否、正規トークン許可、
  設定取得、終了・toolkit・勝敗記録の保護）、デモ応答（検索/XVM/個人戦績/
  履歴/CSV）をカバー。実API・実データには触れない
  （conftestでデータ保存先を一時フォルダへ向け、デモモードで実行）。
- 実行: `run_tests.bat`（Windows、Pythonテスト＋npm ci＋svelte-check一括）、
  または `pip install -r requirements-dev.txt && python -m pytest`。
- 結果: **36 passed**（警告1件はstarlette TestClientのhttpx非推奨警告のみ）。
  Python compile OK、svelte-check 0 errors / 0 warnings、vite build 成功、
  実サーバー起動スモーク（health 200 / 設定トークン無し403・有り200 /
  外部Origin終了403 / トークン付き終了200→停止）OK。

### 未使用コード・二重化（課題3）
- `analysis_utils.py`（pandas版、未使用）を削除。`core.py` 内の参照コメントを
  整理。specの「同梱しない」コメントも削除。計算ロジックは `core.py` の
  純Python実装に一本化（フロント `lib/combatPower.ts` との同式重複は、
  表示用にフロント側でも計算する必要があるため意図的に残す。
  記録用は固定重みでサーバー側が計算する現行仕様のまま）。

### 依存バージョン（課題5）
- `requirements-v2.txt`: fastapi>=0.110,<1.0 / uvicorn>=0.29,<1.0 /
  requests>=2.31,<3.0（メジャー更新で壊れない上限＋確認済み下限）。
- `requirements-build.txt`: pyinstaller>=6.0,<7.0（従来通り6系固定を明記）。
- `requirements-dev.txt` 新規: pytest>=8,<9 / httpx>=0.27,<1.0（配布物外）。
- フロントは `package-lock.json` で固定、`npm ci` で再現確認済み。
  テスト環境では fastapi 0.168.1 / pytest 8.4.2 / httpx 0.29.0 で通過。

### 大きなファイルの分割（課題2）
実施した低リスク抽出:
- `security.py` 新規（サーバーのセキュリティ判定を分離、テスト可能に）。
  ビルド指紋（server/launcher両方）とPyInstaller spec（datas/hiddenimports）
  にも追加済み。指紋対象が増えたため、旧サーバーとの指紋不一致で
  自動再起動が効く。
- `frontend/src/lib/xvmRecords.ts` 新規: XvmRecords.svelte から
  定数（PLAY_MODE_OPTIONS等）・editLabel・heatStyle・fmtR を抽出
  （1368行→1334行）。

今回は分割しない判断と理由:
- `core.py`（2915行）: 計算・デモデータ・ペイロード構築が相互参照し、
  数値・丸め・並び順を現行版と一致させている部分が多い。正式版準備の
  段階で大規模分割すると、実戦確認済みの数値を静かに変えるリスクが
  保守性向上を上回る。将来候補: 設定（load/save/clamp）→ `config_utils.py`、
  デモデータ → `demo_data.py`、XVM履歴集計（build_xvm_history_payload周辺）
  → `xvm_history.py` の順に、テストを足しながら1つずつ。
- `server.py`（1767行）: 監視スレッド・勝敗ポーリング・キャッシュ等の
  共有状態（_xvm_state等）を抱えており、ルーター分割は状態の持ち方を
  変える設計変更になる。将来候補: 設定サニタイズ（_sanitize_*）→
  `settings_utils.py`、リプレイ系エンドポイントの分離。共有状態を
  クラス化するならそのタイミングで。
- `XvmRecords.svelte`（1334行）: グラフ・ヒートマップ・手動記録UIが
  同じdata状態を共有する単一画面。コンポーネント分割はprops設計を
  伴うため、表示不具合のリスクに対して今回は見送り。将来候補:
  推移グラフ（SVG）・手動記録セクション・プレイヤーr収集セクションを
  子コンポーネント化。

### exe未署名（課題6）
- 署名証明書なしではSmartScreen警告は消せない点をREADMEに明記し、
  配布時の説明（詳細情報→実行）と、将来署名する場合のsigntool手順の
  置き場所（build_exe.batのZip作成前）を用意。署名はビルド必須にしない。

## 配布物への混入確認
- exe配布Zipは `build_exe.bat` が `dist\WoWsDashboardV2` のみを固めるため、
  config.json / DB / log / node_modules / __pycache__ / tests は入らない。
  specのdatasも frontend/dist・server.py・core.py・security.py・READMEのみ。
- ソースZipを次回作る場合は、`.venv-*`・`frontend/node_modules`・
  `__pycache__`・`.pytest_cache`・config.json・*.db・*.log を除外すること。
  作業コピーからは検証用 `.venv-test` と `frontend/node_modules`、
  各種キャッシュを削除済み（npm ci / pip install で再現可能）。

## 残課題
- exe未署名（証明書取得が前提。身内配布では現行運用で可）。
- core.py / server.py / XvmRecords.svelte の本格分割は将来課題（上記）。
- Windows実機での最終確認（exeビルド・起動・専用ウィンドウ・終了・
  実戦XVM記録）は次回出力時に実施。Linux側ではテスト・型チェック・
  ビルド・スモークまで確認済み。

## 次回出力手順
1. この作業コピーを現行フォルダへ反映（または作業コピーから直接出力）。
2. `run_tests.bat` でテスト＋型チェックを通す。
3. `build_exe.bat`（通常ビルド）で exe＋配布Zipを作成。
   依存が変わっていない確認だけなら `build_exe_fast.bat` でも可だが、
   正式版は通常ビルドで配布Zipまで作ること。
4. Windows実機で起動・設定・デモ/実戦・終了を確認してから配布。
