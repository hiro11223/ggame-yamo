# CLAUDE.md

# 言語
- 応答・説明・コミットメッセージ・コメントは常に日本語で書く

# プロジェクト概要
yamo は「実況ネタ探索サイト」の静的ページ生成ツール。Steam と itch.io から実況向けゲーム（ホラー / リミナルスペース など）を集め、
おすすめ順と配信可否つきの一覧ページを作る。GitHub Actions で週2回（月・木 12:17 JST）自動更新し、GitHub Pages で公開する。

- 要件: [doc/REQUIREMENTS.md](doc/REQUIREMENTS.md)
- 設計・実装計画: [doc/PLAN.md](doc/PLAN.md)（段階1〜6 実装済み）
- 利用者向けの手順・設定の書き方: [README.md](README.md)

# 仕様
## 構成
- Python 3.12（3.11 でも動く）。ローカルと Actions で同じコマンドを使う
- 静的 HTML + 素の JS のみ。サーバー・外部 DB は使わない。フロントはビルド不要
- 検索避け: 全ページに `noindex, nofollow`、`robots.txt` で全 Disallow。README 等に Pages の URL は書かない
- 状態（キャッシュ・前回の一覧・`verdict_history.jsonl`）は `data` ブランチに保存。ローカルでは `state/` がその役割。`state/` と `site/` は main では gitignore

## データソース（独立モジュール。1つ失敗しても他は継続）
- Steam IStoreQueryService/Query: タグで候補収集と詳細（価格・言語・レビュー・デモ・タグ）。`sort: 2`（appid 昇順）固定
- Steam IStoreBrowseService/GetItems: 日本語の説明文
- Steam appdetails: 公式サイト URL のみ
- itch.io タグ別 RSS（newest / popular / top_rated）。HTML スクレイピングは原則しない。見つけた作品を蓄積し `retention_days` で外す
- API キー不要。User-Agent にツール名とリポジトリ URL を付ける
- 429/5xx は指数バックオフで再試行、上限超過でそのソースをスキップ。1回の新規取得件数に上限（`fetch.max_new_fetch`）
- Steam と itch の同一作品はタイトル正規化＋開発者名の近さで統合し、Steam 側の行にまとめる

## 絞り込み・スコア
- カテゴリは `config.yaml` の `categories:` で定義（`require_any` / `exclude` / `bonus` タグ、`keywords_any`（タイトル・英語説明文の語で絞る）、価格上限、好評率下限、レビュー数範囲、重み、`max_items`）。`all` は予約語
- 1作品が複数カテゴリに属してよい
- Steam: 好評率・レビュー数の「ちょうど良さ」（`volume_sweet_spot`）・新しさの重み付き。レビューが多すぎる作品は実況され尽くしとして不利
- itch: レビュー数がないため、新しさ・安さ・タグ一致度・フィード加点の別基準。言語条件は適用しない
- 起動時にタグの実在を検証し、存在しないタグは警告（ページにも表示）
- 設定ミス（未知のキー・範囲外の値）は pydantic で検証し、実行時エラーで止める

## 配信可否
- 4段階: ✅ OK / ⚠️ 条件付き / ❌ NG / ❓ 不明。**根拠がなければ OK にしない**
- OK は配信系の語と許可表現が同じ文の中にある場合のみ。`without permission` / `要許可` は条件付き、`prohibited` / `not allowed` / `禁止` は NG
- 探索範囲は限定: Steam ストア説明文・法的表記、公式サイトと `/press` `/presskit` `/press-kit` `/streaming` `/faq`、itch のゲームページ本文
- robots.txt を守る。SNS・リンク集ホスト（`streaming.excluded_hosts`）には行かない
- 根拠は URL + 200字以内の抜粋 + 判定日時。ページ全文は保存しない
- 30日で再判定。期限切れは「要再確認」表示。1回の判定件数はスコア上位 `fetch.max_streaming_checks` 件まで
- 自動判定はページ上で「自動判定」と明示
- `overrides.yaml` の手動確定が最優先（「手動確認済み」表示、巡回もしない）。不正な項目はその項目だけ無視して警告に出す

## 失敗時の挙動
- 全ソース失敗: ジョブ失敗。ページは前回データで表示し「前回データ」と注記
- 一部失敗: ジョブ成功。ヘッダーに「一部失敗」と詳細を表示

# ディレクトリ
- `src/yamo/` — `__main__.py`（CLI: run / check-tags / render）、`config.py`、`http.py`、`state.py`、`models.py`、`merge.py`、`filters.py`、`scoring.py`、`render.py`
- `src/yamo/sources/` — `steam_store.py`、`itch.py`
- `src/yamo/streaming/` — `fetch.py`、`classify.py`（純関数）、`overrides.py`、`runner.py`
- `src/yamo/web/` — `index.html.j2`、`app.js`、`style.css`
- `tests/` — pytest（外部 API はすべて `responses` でモック。ネットワークに出ない）、`tests/js/` は Node のテスト
- `.github/workflows/` — `update.yml`（定期実行＋Pages デプロイ）、`ci.yml`（push/PR で pytest）

# コマンド
```bash
pip install -e ".[dev]"
python -m yamo run --state-dir state --out site --max-new 20   # site/index.html を生成
python -m yamo check-tags                                      # config のタグが実在するか
python -m pytest                                               # テスト（JS テストには Node が必要）
```

# 開発ルール
- 依存はむやみに増やさない（HTTP は requests、バックオフは自前）
- テストは外部ネットワークに出さない。新しい取得処理には fixtures とモックを用意する
- 仕様・設定項目を変えたら README.md（利用者向け）と doc/PLAN.md も合わせて更新する
