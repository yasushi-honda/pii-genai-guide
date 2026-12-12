#!/usr/bin/env python3
"""公開資料（public/index.html）の本文を、ページ単位のプレーンテキストで取り出す。

ファクトチェックで「どのページに何が書いてあるか」を、台帳の主張と突き合わせるために使う。
ページ番号は、PDF の物理ページ番号（表紙＝1、目次＝2）。台帳の「p.N」と同じ数え方。
id のないページ（目次など）も、番号に数える。

使い方（リポジトリのルートで）:
  python3 -I scripts/deck-text.py --list            # 全ページの番号・id・見出し
  python3 -I scripts/deck-text.py 7                 # p.7 の本文
  python3 -I scripts/deck-text.py 7 8 20-21         # 複数ページ・範囲
  python3 -I scripts/deck-text.py sec-crossborder   # id でも指定できる
依存: Python 3 の標準ライブラリのみ。読み取り専用（ファイルを書かない）。
"""
import html
import re
import sys
from pathlib import Path

DECK = Path(__file__).resolve().parents[1] / "public" / "index.html"


def load_pages():
    h = DECK.read_text(encoding="utf-8")
    pages = []
    for attrs, body in re.findall(r'<section class="page"([^>]*)>(.*?)</section>', h, flags=re.S):
        m = re.search(r'\bid="([^"]+)"', attrs)
        k = re.search(r'\bdata-toc="([^"]+)"', attrs)
        t = re.search(r"<h2[^>]*>(.*?)</h2>", body, flags=re.S)
        title = re.sub(r"<[^>]+>", "", t.group(1)).strip() if t else ""
        pages.append((m.group(1) if m else "-", title, body, k.group(1) if k else None))
    return pages


def to_text(body, toc):
    b = re.sub(r"<(script|style).*?</\1>", "", body, flags=re.S)
    # 本文のJSが後から埋める「p.N」（data-toc-target）を、公開資料と同じ規則で解決する
    b = re.sub(r'<span\b[^>]*\bdata-toc-target=["\']([^"\']+)["\'][^>]*></span>', lambda m: "p.%d" % toc[m.group(1)] if m.group(1) in toc else "p.?", b)
    # 数字だけの参照（data-toc-num）も同じ規則で解決する（「p.7・12・18」の 12・18 の部分）
    b = re.sub(r'<span\b[^>]*\bdata-toc-num=["\']([^"\']+)["\'][^>]*></span>', lambda m: "%d" % toc[m.group(1)] if m.group(1) in toc else "?", b)
    b = re.sub(r"<(br|/p|/li|/tr|/div|/h[1-6]|/figcaption)[^>]*>", "\n", b)
    b = re.sub(r"<[^>]+>", " ", b)
    b = html.unescape(b)
    b = re.sub(r"[ \t]+", " ", b)
    return re.sub(r"\n\s*\n+", "\n", b).strip()


def resolve(args, pages):
    want = []
    ids = {pid: i + 1 for i, (pid, _, _, _) in enumerate(pages) if pid != "-"}
    for a in args:
        if re.fullmatch(r"\d+", a):
            want.append(int(a))
        elif re.fullmatch(r"\d+-\d+", a):
            lo, hi = map(int, a.split("-"))
            if not (1 <= lo <= hi <= len(pages)):
                sys.exit("ページ範囲が不正: %s（1〜%d、小さい方を先に）" % (a, len(pages)))
            want.extend(range(lo, hi + 1))
        elif a in ids:
            want.append(ids[a])
        else:
            sys.exit("不明な指定: %s（--list で番号と id を確認）" % a)
    for n in want:
        if not 1 <= n <= len(pages):
            sys.exit("ページ番号が範囲外: %d（1〜%d）" % (n, len(pages)))
    return want


def main(argv):
    pages = load_pages()
    if not argv or argv == ["--list"]:
        print("全%dページ" % len(pages))
        for i, (pid, title, _, _) in enumerate(pages, 1):
            print("p.%d\t%s\t%s" % (i, pid, title[:60]))
        return
    toc = {k: i + 1 for i, (_, _, _, k) in enumerate(pages) if k}
    for n in resolve(argv, pages):
        pid, title, body, _ = pages[n - 1]
        print("===== p.%d %s =====" % (n, pid))
        print(to_text(body, toc))
        print()


if __name__ == "__main__":
    main(sys.argv[1:])
