#!/usr/bin/env python3
"""公開資料にページを挿入したとき、台帳・論点シート・README の「現行の本文ページ」を指す参照 p.N を振り直す。

背景: 台帳（docs/claim-source-ledger.md）と論点シート（docs/legal-review-issues.md）の p.N は手書きで、
PDF の物理ページ番号（表紙＝1、目次＝2。scripts/deck-text.py と同じ）。ページを挿入すると、
それ以降の参照が 1 つずつ（挿入ページ数ぶん）ずれる。

何を振り直すか（許可リスト方式。行の形式だけで判定しない）:
- 台帳: 冒頭の概要行（「対象: 公開資料」で始まる行）、主張の表（§1〜§11・§16・§19・§22・§23・§27〜§29・§35・§36 の表の行）、
  現行の記述（§1〜§11・§16・§35 の表以外の行）。1行に現行と履歴が混ざるときは、現行を先に書き、履歴を
  「（履歴: …）」に続ける（この区切りより後ろは振り直さない）。
- 論点シート: 「資料の扱い」など現行の参照の行。
何を振り直さないか（履歴。当時のページのまま残す。台帳冒頭の注記の方針）:
- 日付つきの検証記録の節（§12〜§15・§17・§18・§20・§21・§24〜§26・§30〜§34）と、§36 の「**ページの挿入**」の段落（挿入の履歴）。
- 論点シートの履歴文（「2026-10-29にp.22を…揃えた」の行）、先頭の再実行防止の目印（<!-- page-refs -->）。
- 資料の本文ページを指さない参照（ガイダンス等の出典PDF側のページ。除外する形は EXTERNAL_BEFORE）。

使い方（リポジトリのルートで）:
  python3 -I scripts/shift-page-refs.py --at 3 --by 2 --date 2026-12-12            # dry-run（変更せず、対象を全件表示）
  python3 -I scripts/shift-page-refs.py --at 3 --by 2 --date 2026-12-12 --apply    # 書き換える
再実行の防止: 適用すると各ファイルの先頭に <!-- page-refs: deck=N pages, ... --> を書く（N は適用後の資料のページ数）。
目印の N が「現在のページ数 − --by」と一致しなければ（適用済み、または順序違い）、どのファイルも書き換えず拒否する。
先に public/index.html にページを挿入してから実行する（現在のページ数を public/index.html から数える）。
依存: Python 3 の標準ライブラリのみ。
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "docs" / "claim-source-ledger.md"
LEGAL = ROOT / "docs" / "legal-review-issues.md"
README = ROOT / "README.md"

# 台帳の節番号 → 振り直す範囲
LEDGER_TABLE_SECTIONS = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 16, 19, 22, 23, 27, 28, 29, 35}
LEDGER_TEXT_SECTIONS = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 16, 27, 28, 29, 35}  # §36 は ledger_scope で別に扱う（表も文章も現行）
# 資料の本文ページではない参照（出典PDF側のページ）の目印。台帳の「ガイダンス Ⅰ-3（p.2）」の形だけを除外する。
# 「ガイダンス」「Q&A」などの語が近くにあるだけでは除外しない（本文のページを指す参照が多いため）。
EXTERNAL_BEFORE = re.compile(r"(ガイダンス\s*[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ][^|。]{0,15}|決定資料)$")
# 日付つきの検証記録の小節（見出しにこの語を含む「###」から、次の見出しまで）は、振り直さない
HISTORY_SUBSECTION_WORDS = ("二次確認", "外部回答との照合")
# 1行の中に、現行の参照と履歴が混ざるときの区切り。この文字列より後ろは履歴として、振り直さない。
# 台帳・論点シートに、現行の参照を先に、履歴を「（履歴: …）」に書く（手順書 §7）。
HISTORY_SPLIT = "（履歴:"
# 論点シートで、履歴を述べる行（行番号ではなく、文言で指定する）
LEGAL_HISTORY_MARKERS = ("2026-10-29にp.22を",)

# p.N、p.N・N・N、p.N〜N、p.N・p.N のまとまり
REF = re.compile(r"p\.\d+(?:[・〜](?:p\.)?\d+)*")
NUM = re.compile(r"\d+")


def shift_ref(ref, at, by):
    # 先頭の「p.」は残し、まとまり内のすべての数字を、挿入位置以降なら by だけ進める
    return re.sub(NUM, lambda m: str(int(m.group()) + by if int(m.group()) >= at else int(m.group())), ref)


def is_external(line, start):
    return bool(EXTERNAL_BEFORE.search(line[max(0, start - 30):start]))


def process_line(line, at, by):
    """1行の p.N を振り直す。戻り値: (新しい行, [(前, 後)...], [除外した参照...])"""
    changes, skipped = [], []

    cut = line.find(HISTORY_SPLIT)
    cut = len(line) if cut < 0 else cut

    def repl(m):
        if m.start() >= cut or is_external(line, m.start()):
            skipped.append(m.group())
            return m.group()
        new = shift_ref(m.group(), at, by)
        if new != m.group():
            changes.append((m.group(), new))
        return new

    return REF.sub(repl, line), changes, skipped


def ledger_scope(lines):
    """台帳の各行について、振り直す対象かどうかを返す"""
    sec, out, history_sub = None, [], False
    for i, line in enumerate(lines, 1):
        m = re.match(r"## (\d+)\.", line)
        if m:
            sec = int(m.group(1))
        if line.startswith("#"):  # 見出しごとに、履歴の小節かどうかを判定し直す
            history_sub = line.startswith("###") and any(w in line for w in HISTORY_SUBSECTION_WORDS)
        is_table = line.startswith("|")
        if history_sub:
            out.append(False)
        elif line.startswith("<!--"):
            out.append(False)
        elif line.startswith("対象: 公開資料"):  # 概要行（付録A〜Cのページ等）。行番号でなく、先頭の語で探す
            out.append(True)
        elif sec is None:
            out.append(False)
        elif sec == 36:  # 要点ページの対応表: 見出し・表・説明は現行の参照。「**ページの挿入**」の段落だけが挿入の履歴なので対象外
            out.append(not line.startswith("**ページの挿入**"))
        elif is_table:
            out.append(sec in LEDGER_TABLE_SECTIONS)
        else:
            out.append(sec in LEDGER_TEXT_SECTIONS)
    return out


def legal_scope(lines):
    return [not any(mk in line for mk in LEGAL_HISTORY_MARKERS) and not line.startswith("<!--") for line in lines]


def readme_scope(lines):
    return [not line.startswith("<!--") for line in lines]


MARKER_RE = re.compile(r"^<!-- page-refs: deck=(\d+) pages, last shift \+(\d+) at p\.(\d+) \((.+?)\) -->$")


def deck_page_count():
    # ページ数は、検査スクリプトと同じ HTML パーサーで数える（ブラウザの解釈と同じにするため）
    import importlib.util
    spec = importlib.util.spec_from_file_location("check_deck_links", ROOT / "scripts" / "check-deck-links.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.page_count((ROOT / "public" / "index.html").read_text(encoding="utf-8"))


def marker(pages, at, by, date):
    return "<!-- page-refs: deck=%d pages, last shift +%d at p.%d (%s) -->" % (pages, by, at, date)


def transform(path, scope_fn, at, by, date, pages):
    """書き換え後の本文と、報告を返す（ファイルは書かない）。目印が合わなければ SystemExit。"""
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    # 目印（先頭の数行）は、ページ数の整合で再実行を防ぐ: 目印の deck= は「前回の適用後のページ数」。
    # 今回の適用後のページ数（pages）から by を引いたものと一致しなければ、適用済み・順序違いとして拒否する。
    existing = [(i, MARKER_RE.match(l.strip())) for i, l in enumerate(lines[:5]) if l.startswith("<!-- page-refs:")]
    if existing:
        i0, m = existing[0]
        if not m:
            sys.exit("%s: 先頭の page-refs の目印を読めません。手で確認してください。" % path.name)
        if int(m.group(1)) != pages - by:
            sys.exit("%s: すでに適用済み、または順序が違います（目印のページ数 %s ≠ 挿入前のページ数 %d = 現在 %d − %d）。再実行しません。"
                     % (path.name, m.group(1), pages - by, pages, by))
        del lines[i0]
    scope = scope_fn(lines)
    total, skipped_total, report = 0, 0, []
    for i, line in enumerate(lines):
        if not scope[i]:
            continue
        new, changes, skipped = process_line(line, at, by)
        skipped_total += len(skipped)
        if changes:
            lines[i] = new
            total += len(changes)
            report.append((i + 1, changes))
        for sk in skipped:
            report.append((i + 1, [(sk, "（除外: 履歴、または出典PDF側のページ）")]))
    lines.insert(0, marker(pages, at, by, date))
    return "\n".join(lines), report, total, skipped_total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--at", type=int, required=True, help="新しいページの挿入位置（このページ番号以降をずらす）")
    ap.add_argument("--by", type=int, required=True, help="挿入したページ数")
    ap.add_argument("--date", required=True, help="挿入日（目印に書く）")
    ap.add_argument("--apply", action="store_true", help="書き換える（既定は dry-run）")
    a = ap.parse_args()
    pages = deck_page_count()
    # 引数の検査: 挿入したページ数は1以上、挿入位置は 1〜(現在のページ数+1)（+1は、末尾にページを足した場合）
    if a.by < 1:
        sys.exit("--by は1以上を指定してください（挿入したページ数）。")
    if not (1 <= a.at <= pages + 1):
        sys.exit("--at は 1〜%d を指定してください（現在 %d ページ。末尾にページを足した場合は %d）。" % (pages + 1, pages, pages + 1))
    results = []
    for path, fn in ((LEDGER, ledger_scope), (LEGAL, legal_scope), (README, readme_scope)):
        # すべてのファイルを先に検査する（途中で拒否されて、一部だけ適用された状態を作らない）
        results.append((path,) + transform(path, fn, a.at, a.by, a.date, pages))
    grand = 0
    for path, text, report, total, skipped in results:
        for ln, ch in report:
            print("%s:%d  %s" % (path.name, ln, " / ".join("%s → %s" % c for c in ch)))
        print("== %s: 振り直し %d 件、除外 %d 件" % (path.name, total, skipped))
        grand += total
    if a.apply:
        for path, text, *_ in results:
            path.write_text(text, encoding="utf-8")
    print("合計 %d 件（%s）" % (grand, "適用済み" if a.apply else "dry-run。変更していません"))


if __name__ == "__main__":
    main()
