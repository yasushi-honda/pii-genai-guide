<!-- page-refs: deck=46 pages, last shift +1 at p.22 (2026-12-29) -->
# pii-genai-guide

個人情報×生成AI 実務ガイド — 介護・福祉分野の民間事業者向けに、生成AI利用時の判定フローと、要配慮個人情報を実名で扱う場合の技術構成をまとめた実務資料。

公開URL: https://yasushi-honda.github.io/pii-genai-guide/

方針: 対象は主に介護・福祉分野の民間事業者。医療情報は別枠で要点のみ、自治体・行政機関等は参考情報にとどめる。公式一次情報に基づく整理と推奨水準であり、法的助言ではない（資料 p.5「この資料の方針」）。

## 開発

```bash
pnpm install
pnpm dev
```

## ビルド

```bash
pnpm check
pnpm build
```

`main` への push で GitHub Actions（`.github/workflows/deploy.yml`）が自動的に GitHub Pages へデプロイします。

## サイト構成

`public/index.html` がサイトのルート（`/`）そのものであり、元PDF「個人情報×生成AI
実務ガイド」（A4横。元PDFは36ページ、現行の配布PDFは要点2ページ・付録A〜E・奥付を加えた46ページ）と同一の固定レイアウトHTMLです。Astroの`src/pages/`は
存在せず、`public/`配下の静的ファイルがそのまま配信されます。本文はこのファイルが
唯一のソースで、二重管理はありません。

## PDF版の生成（`public/downloads/pii-genai-guide.pdf`）

`public/index.html` を変更したら、必ず以下を実行してPDFを再生成し、生成物をコミットしてください。

```bash
pnpm exec playwright install chromium   # 初回のみ
pnpm generate:pdf
```

**このコマンドは macOS でのみ正しく動作します。** 元PDFは macOS 上でレンダリングされており、
本文中の日本語等幅テキストは JetBrains Mono に日本語グリフがないため OS のフォント
（Osaka-Mono 等）へフォールバックします。Linux で実行するとフォント監査が異常終了します
（意図した安全装置です）。

CIは PDF を生成せず、`public/downloads/pii-genai-guide.pdf.source-sha256`（`public/index.html`と
PDF自身、両方のSHA-256を記録したマニフェスト）と実ファイルを突き合わせるだけです。
本文を直したのに再生成を忘れた場合や、PDFだけを誤って削除・置換した場合、
どちらもビルドが失敗します。

## ライセンス

資料（本文・図表・PDF。筆者が作成した部分）は **CC BY 4.0**（[LICENSE](LICENSE)）で、出典を表示すれば、転載・改変・商用利用ができます（ライセンスの条件に従います。改変して共有するときは、改変したことを示してください）。引用している第三者の文書、各社の名称・ロゴ等の権利は各権利者に帰属し、許諾の対象外です。`scripts/` は資料の制作・検査用の補助で、許諾の対象外です。版・改訂履歴・利用条件・問い合わせ先は、資料の奥付（最終ページ）にあります。

## 検証台帳

資料中の主要な主張と一次情報の対応は [docs/claim-source-ledger.md](docs/claim-source-ledger.md) にまとめています（2026-12-29時点。ISMAPは12-12・12-17の確認のまま。全体の再確認は§44、介護の加算とAI事業者ガイドラインの追加は§43、公式情報の再確認と本文の変更は§42、デジタル庁 DS-930 の確認記録は§41、前回の再確認は§34、第1〜14章の全行の独立再検証は台帳§26、第13章のGemini Notebookは§16、第15〜17章のAntigravity・Claude・ChatGPTは§27〜§29）。本文を更新したら、対応する行も更新してください。
法務担当者に確認してほしい論点は [docs/legal-review-issues.md](docs/legal-review-issues.md) に絞って整理しています。

本文のページ参照・リンクの整合は `pnpm check:deck`（CIでも実行）で検査します。ページを挿入したときの台帳・論点シートのページ番号の振り直しは `scripts/shift-page-refs.py` です（手順は [docs/factcheck-runbook.md](docs/factcheck-runbook.md) §7）。要点ページ（p.3〜4）の対応表は台帳§36です。

公式情報の再確認（ファクトチェック）の手順は [docs/factcheck-runbook.md](docs/factcheck-runbook.md) にまとめています（本文のページ別抽出は `python3 -I scripts/deck-text.py --list`）。
