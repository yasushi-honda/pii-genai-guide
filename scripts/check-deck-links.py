#!/usr/bin/env python3
"""公開資料（public/index.html）のページ参照・リンクの整合を検査する。0 件なら終了コード 0。

検査する内容:
1. data-toc（ページの識別子）が重複していない。id も重複していない
2. data-toc-target / data-toc-num の参照先が、どれかのページの data-toc に存在する
3. href="#..." の参照先 id が存在する
4. リンクの中に data-toc-target がある場合、そのリンクの href が指すページの data-toc と一致する
   （表示される「p.N」と、飛ぶ先のページが食い違わない）
5. 手書きの「p.N」（P.・全角・「pp.」の書き方、title・aria-label・alt の属性を含む）が本文に残っていない（ページ番号は data-toc-target / data-toc-num で自動生成する）
6. 出典の参照 href="#rN" の参照先が存在し、本文から一度も参照されない出典が、許可リスト（理由つき）以外にない

使い方（リポジトリのルートで）: python3 -I scripts/check-deck-links.py [HTMLのパス。省略時は public/index.html]
依存: Python 3 の標準ライブラリのみ。ファイルは書かない。
"""
import re
import sys
from pathlib import Path

DECK = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "public" / "index.html"
# 本文から参照されない出典の許可リスト（番号: 理由）
UNREFERENCED_OK = {
    "43": "台帳 N14・N16 の根拠。番号と参照経路を維持するため残している",
}


def main():
    h = DECK.read_text(encoding="utf-8")
    errors = []

    pages = re.findall(r'<section\b([^>]*\bclass="page"[^>]*)>(.*?)</section>', h, flags=re.S)
    toc_keys = []
    for attrs, _ in pages:
        k = re.search(r'\bdata-toc="([^"]+)"', attrs)
        if k:
            toc_keys.append(k.group(1))
    for k in sorted({k for k in toc_keys if toc_keys.count(k) > 1}):
        errors.append("data-toc が重複: %s" % k)

    body = re.sub(r"<script\b.*?</script>", "", h, flags=re.S)
    body = re.sub(r"<style\b.*?</style>", "", body, flags=re.S)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)

    ids = re.findall(r'\bid="([^"]+)"', body)
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        errors.append("id が重複: %s" % i)

    for key in re.findall(r'data-toc-(?:target|num)="([^"]+)"', body):
        if key not in toc_keys:
            errors.append("data-toc-target/num の参照先がありません: %s" % key)

    idset = set(ids)
    for href in re.findall(r'href="#([^"]+)"', body):
        if href not in idset:
            errors.append("href の参照先 id がありません: #%s" % href)

    # リンクの表示（p.N）と飛ぶ先の一致。リンク内の data-toc-target を探す
    page_of_id = {}
    for attrs, _ in pages:
        i = re.search(r'\bid="([^"]+)"', attrs)
        k = re.search(r'\bdata-toc="([^"]+)"', attrs)
        if i and k:
            page_of_id[i.group(1)] = k.group(1)
    for m in re.finditer(r'<a\b[^>]*\bhref="#([^"]+)"[^>]*>(.*?)</a>', body, flags=re.S):
        tgt = re.search(r'data-toc-target="([^"]+)"', m.group(2))
        if tgt and m.group(1) in page_of_id and page_of_id[m.group(1)] != tgt.group(1):
            errors.append("リンクの表示と参照先が食い違い: href=#%s の中身は %s" % (m.group(1), tgt.group(1)))

    # 手書きのページ参照（p.12・P.12・ｐ．12・p. 12・pp.12）。本文テキストと、読み上げ・ツールチップの属性（title・aria-label・alt）を見る
    pat = re.compile(r"[pPｐＰ]{1,2}[.．]\s*[0-9０-９]+")
    text = re.sub(r"<[^>]+>", " ", body)
    attrs = " ".join(re.findall(r'\b(?:title|aria-label|alt)="([^"]*)"', body))
    for src, label in ((text, "本文"), (attrs, "属性")):
        for m in pat.finditer(src):
            errors.append("手書きのページ参照が残っています（%s）: %s（%s）" % (label, m.group(), src[max(0, m.start() - 15):m.end() + 10].replace("\n", " ")))

    cited = set(re.findall(r'href="#r(\d+)"', body))
    listed = set(re.findall(r'<li id="r(\d+)"', body))
    for n in sorted(listed - cited - set(UNREFERENCED_OK), key=int):
        errors.append("本文から参照されない出典: [%s]" % n)
    for n in sorted(cited - listed, key=int):
        errors.append("参照先の出典がありません: [%s]" % n)

    if errors:
        print("検査に失敗しました（%d 件）:" % len(errors))
        for e in errors:
            print("  - " + e)
        sys.exit(1)
    print("OK: ページ %d、data-toc %d、リンク・出典 %d 件を検査し、問題なし（許可リスト: 出典 %s）" % (
        len(pages), len(toc_keys), len(cited), ",".join(sorted(UNREFERENCED_OK, key=int)) or "なし"))


if __name__ == "__main__":
    main()
