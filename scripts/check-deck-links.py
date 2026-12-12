#!/usr/bin/env python3
"""公開資料（public/index.html）のページ参照・リンクの整合を検査する。0 件なら終了コード 0。

HTML パーサー（標準ライブラリ）で、ブラウザが実際に解釈する要素だけを集めて検査する
（コメントアウトされた部分や、<script>・<style> の中は含まない。シングルクォートの属性も読む）。

検査する内容:
1. data-toc（ページの識別子）が重複していない。id も重複していない
2. data-toc-target / data-toc-num の参照先が、どれかのページの data-toc に存在する
3. href="#..." の参照先 id が存在する
4. リンクの中に data-toc-target がある場合、そのリンクの href が指すページの data-toc と一致する
   （表示される「p.N」と、飛ぶ先のページが食い違わない）
5. 手書きの「p.N」（P.・全角・「pp.」の書き方、title・aria-label・alt の属性を含む）が本文に残っていない
   （ページ番号は data-toc-target / data-toc-num で自動生成する）
6. 出典の参照 href="#rN" の参照先が存在し、本文から一度も参照されない出典が、許可リスト（理由つき）以外にない

使い方（リポジトリのルートで）: python3 -I scripts/check-deck-links.py [HTMLのパス。省略時は public/index.html]
依存: Python 3 の標準ライブラリのみ。ファイルは書かない。
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

DECK = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "public" / "index.html"
# 本文から参照されない出典の許可リスト（番号: 理由）
UNREFERENCED_OK = {
    "43": "台帳 N14・N16 の根拠。本文の主張の根拠にはならない（現在のURLはBusiness版の保存場所を記載しない）ため参照しないが、番号を維持して残している",
}
HAND_PAGE_REF = re.compile(r"[pPｐＰ]{1,2}[.．]\s*[0-9０-９]+")
# 閉じタグのない要素（スタックに積まない）
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class Deck(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []  # 開いている要素 (tag, state)
        self.skip = 0  # <script>・<style> の中
        self.pages = []  # (id, data-toc)
        self.ids = []
        self.hrefs = []  # href の「#」の後ろ
        self.toc_refs = []  # data-toc-target / data-toc-num の値
        self.links = []  # (href, [その中の data-toc-target の値])
        self.text = []
        self.attr_text = []
        self.cur_links = []  # 開いている <a> の中身を集める
        self.cur_page = None  # いま開いているページ (id, data-toc)
        self.id_page = {}  # id -> そのidを含むページの data-toc（ページの外なら None）
        self.href_pages = []  # (href の # の後ろ, そのリンクがあるページの id)

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        if tag in ("script", "style"):
            self.skip += 1
        if tag == "section" and "page" in a.get("class", "").split():
            self.pages.append((a.get("id"), a.get("data-toc")))
            self.cur_page = (a.get("id"), a.get("data-toc"))
        if "id" in a:
            self.ids.append(a["id"])
            self.id_page[a["id"]] = self.cur_page[1] if self.cur_page else None
        for k in ("title", "aria-label", "alt"):
            if k in a:
                self.attr_text.append(a[k])
        # 先に、この <a> 自身を登録する（<a data-toc-target="..."> のように、リンク自身が表示の参照を持つ場合も検査するため）
        if tag == "a":
            if a.get("href", "").startswith("#"):
                self.hrefs.append(a["href"][1:])
                self.href_pages.append((a["href"][1:], self.cur_page[0] if self.cur_page else None))
                link = (a["href"][1:], [])
                self.links.append(link)
                self.cur_links.append(link)
            else:
                self.cur_links.append(("", []))
        for k in ("data-toc-target", "data-toc-num"):
            if k in a:
                self.toc_refs.append(a[k])
                for link in self.cur_links:
                    link[1].append(a[k])
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        # <br/> など。要素を開いたままにしない
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1] == tag:
            self.stack.pop()
            if tag in ("script", "style"):
                self.skip -= 1
            if tag == "a":
                self.cur_links.pop()

    def handle_endtag(self, tag):
        if tag == "section" and self.cur_page is not None and self.stack and self.stack[-1] == "section":
            self.cur_page = None
        if tag in ("script", "style") and self.skip:
            self.skip -= 1
        if tag == "a" and self.cur_links:
            self.cur_links.pop()
        if tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)


def page_count(html):
    """ブラウザが解釈するページ（section.page）の数。コメントの中は数えず、class の書き方（引用符・他のclass）によらない"""
    d = Deck()
    d.feed(html)
    d.close()
    return len(d.pages)


def main():
    h = DECK.read_text(encoding="utf-8")
    d = Deck()
    d.feed(h)
    d.close()
    errors = []

    toc_keys = [k for _, k in d.pages if k]
    for k in sorted({k for k in toc_keys if toc_keys.count(k) > 1}):
        errors.append("data-toc が重複: %s" % k)
    for i in sorted({i for i in d.ids if d.ids.count(i) > 1}):
        errors.append("id が重複: %s" % i)
    for key in d.toc_refs:
        if key not in toc_keys:
            errors.append("data-toc-target/num の参照先がありません: %s" % key)
    idset = set(d.ids)
    for href in d.hrefs:
        if href not in idset:
            errors.append("href の参照先 id がありません: #%s" % href)

    # 表示される「p.N」（data-toc-target）と、リンクが飛ぶ先のページが一致するか。
    # 飛び先がページ自身のidでなくても（出典の項目 #rN など）、そのidを含むページで比べる
    for href, targets in d.links:
        if targets and href in d.id_page and d.id_page[href] is not None and any(t != d.id_page[href] for t in targets):
            errors.append("リンクの表示と参照先が食い違い: href=#%s（%s のページ内）の中身は %s" % (href, d.id_page[href], ",".join(targets)))
        elif targets and href in d.id_page and d.id_page[href] is None:
            errors.append("ページ番号つきのリンクの飛び先が、どのページの中にもありません: href=#%s" % href)

    text = "".join(d.text)
    attrs = " ".join(d.attr_text)
    for src, label in ((text, "本文"), (attrs, "属性")):
        for m in HAND_PAGE_REF.finditer(src):
            errors.append("手書きのページ参照が残っています（%s）: %s（%s）" % (
                label, m.group(), src[max(0, m.start() - 15):m.end() + 10].replace("\n", " ")))

    # 本文から引用されているかは、出典一覧のページ（sec-refs〜）の中のリンクを除いて数える
    cited = {m for href, pid in d.href_pages if not (pid or "").startswith("sec-refs") for m in re.findall(r"^r(\d+)$", href)}
    cited_any = {m for href in d.hrefs for m in re.findall(r"^r(\d+)$", href)}
    listed = {i[1:] for i in d.ids if re.fullmatch(r"r\d+", i)}
    for n in sorted(listed - cited - set(UNREFERENCED_OK), key=int):
        errors.append("本文から参照されない出典: [%s]" % n)
    for n in sorted(cited_any - listed, key=int):
        errors.append("参照先の出典がありません: [%s]" % n)

    if errors:
        print("検査に失敗しました（%d 件）:" % len(errors))
        for e in errors:
            print("  - " + e)
        sys.exit(1)
    print("OK: ページ %d、data-toc %d、リンク・出典 %d 件を検査し、問題なし（許可リスト: 出典 %s）" % (
        len(d.pages), len(toc_keys), len(cited), ",".join(sorted(UNREFERENCED_OK, key=int)) or "なし"))


if __name__ == "__main__":
    main()
