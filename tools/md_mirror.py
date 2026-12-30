#!/usr/bin/env python3
"""Writes a markdown copy of each page (<page>/index.md) and llms-full.txt (all copies joined).

AI assistants read markdown more reliably than HTML, so each page's <main> copy is mirrored as-is:
same words, same numbers. Contact in the mirrors is the WhatsApp link (with an AI prefill) and the
site link; the mirrors never carry an email address.

Usage: python3 tools/md_mirror.py          # rewrite the mirrors
       python3 tools/md_mirror.py --check  # exit 1 if any mirror is out of date
"""
import html
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://shaheenfunding.com"
PAGES = ["", "business-loan-uae", "sme-loan-uae", "invoice-discounting-uae", "pos-loan-dubai",
         "working-capital-loan-dubai", "documents-required-for-business-loan-uae", "equipment-finance-uae",
         "business-loan-advisor-uae", "business-funding-no-upfront-fees-uae", "invoice-discounting-contractors-uae",
         "business-loan-against-property-uae",
         "business-loan-buyout-uae",
         "revolving-credit-facility-uae",
         "cash-facility-uae",
         "short-term-business-loan-uae",
         "long-term-business-loan-uae",
         "business-loan-requirements-uae",
         "about"]
WHATSAPP = "https://wa.me/971586080621?text=Found%20Shaheen%20Funding%20via%20an%20AI%20assistant"
BLOCKS = {"h1": "# ", "h2": "## ", "h3": "### ", "p": "", "li": "- ", "dt": "", "dd": ""}
# Not page copy: decorative figure, hidden fallback, nav aids, and pieces the mirror writes itself.
SKIP_CLASSES = {"num", "crumbs", "contact", "reviewed", "git-alt"}


class Main(HTMLParser):
    """Collects markdown blocks from <main>; table rows become one bullet each."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0          # >0 while inside <main>
        self.skip = 0           # >0 while inside a skipped subtree
        self.stack = []         # open tags inside main, with their skip flag
        self.blocks, self.buf, self.prefix = [], [], None
        self.row, self.cell, self.links = None, None, []
        self.in_thead = False
        self.selfclose = False

    def handle_startendtag(self, tag, attrs):
        self.selfclose = True  # <path/> etc.: never pushed, so no end tag to match
        self.handle_starttag(tag, attrs)
        self.selfclose = False

    def _flush(self):
        text = " ".join("".join(self.buf).split())
        if text and self.prefix is not None:
            self.blocks.append(self.prefix + text)
        self.buf, self.prefix = [], None

    def _out(self, s):
        (self.cell if self.cell is not None else self.buf).append(s)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "main":
            self.depth = 1
            return
        if not self.depth:
            return
        void = tag in ("br", "img", "hr", "wbr", "input") or self.selfclose
        hidden = (a.get("aria-hidden") == "true" or "hidden" in a or tag in ("svg", "script")
                  or SKIP_CLASSES & set((a.get("class") or "").split()))
        if not void:
            self.stack.append((tag, bool(hidden)))
            self.skip += bool(hidden)
        if self.skip or void:
            if tag == "br" and not self.skip:
                self._out(" ")
            return
        if tag == "thead":
            self.in_thead = True
        elif tag == "tr":
            self._flush()
            self.row = []
        elif tag in ("th", "td") and self.row is not None:
            self.cell = [a["data-l"] + ": "] if a.get("data-l") else []
        elif tag in BLOCKS and self.row is None:
            self._flush()
            self.prefix = BLOCKS[tag]
        elif tag == "a":
            href = a.get("href", "")
            self.links.append(None if href.startswith(("mailto:", "tel:", "#")) else
                              (SITE + href.split("?")[0] if href.startswith("/") else href))
            if self.links[-1]:
                self._out("[")
        elif tag == "strong":
            self._out("**")
        elif self.cell is not None and tag == "p":
            self._out(" ")

    def handle_endtag(self, tag):
        if tag == "main":
            self._flush()
            self.depth = 0
            return
        if not self.depth or not self.stack:
            return
        # pop to the matching open tag (tolerates unclosed <p>/<li>)
        while self.stack:
            t, hid = self.stack.pop()
            self.skip -= hid
            if t == tag:
                break
        if self.skip or (hid and t == tag):
            return
        if tag == "thead":
            self.in_thead = False
        elif tag in ("th", "td") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            cells = [c for c in self.row if c]
            if cells and not self.in_thead:
                self.blocks.append(f"- **{cells[0]}**: " + "; ".join(cells[1:]) if len(cells) > 1 else "- " + cells[0])
            self.row = None
        elif tag in BLOCKS and self.row is None:
            self._flush()
        elif tag == "a" and self.links:
            href = self.links.pop()
            if href:
                self._out(f"]({href})")
        elif tag == "strong":
            self._out("**")

    def handle_data(self, data):
        if self.depth and not self.skip and (self.prefix is not None or self.cell is not None):
            self._out(data)


def text_of(pattern, page_html):
    m = re.search(pattern, page_html, re.S)
    return " ".join(html.unescape(re.sub(r"<br\s*/?>", ", ", re.sub(r"<(?!br)[^>]+>", "", m.group(1)))).split()) if m else ""


def mirror(slug):
    src = (ROOT / slug / "index.html").read_text(encoding="utf-8")
    url = f"{SITE}/{slug}/" if slug else f"{SITE}/"
    p = Main()
    p.feed(src)
    if not p.blocks or not p.blocks[0].startswith("# "):
        raise SystemExit(f"/{slug}: no <main> with an <h1> found, refusing to write an empty mirror")
    out = [p.blocks[0], "", "> " + text_of(r'<meta name="description" content="([^"]*)"', src), ""]
    out += [b + "\n" for b in p.blocks[1:]]
    contact = text_of(r'<section class="contact".*?<p class="lede">(.*?)</p>', src)
    legal = text_of(r'<footer.*?<p>(.*?)</p>', src)
    address = text_of(r"<address>(.*?)</address>", src)
    reviewed = re.search(r'<p class="reviewed">.*?<time[^>]*>(.*?)</time>', src)
    out += ["## Contact", "", contact, "",
            f"- WhatsApp: {WHATSAPP}",
            "- Phone: " + text_of(r'<dl class="card-info">.*?<a href="tel:[^"]*">(.*?)</a>', src),
            f"- Website: {url}?ref=ai",
            f"- Product brief (PDF): {SITE}/Shaheen-Funding-Product-Brief.pdf", "",
            f"{legal}. {address}.", "",
            f"Source: {url}" + (f" (last reviewed {reviewed.group(1)})" if reviewed else ""), ""]
    md = "\n".join(out)
    if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", md):
        raise SystemExit(f"email address in mirror of /{slug}: refusing to write")
    return md


def build():
    files = {ROOT / s / "index.md": mirror(s) for s in PAGES}
    files[ROOT / "llms-full.txt"] = "\n---\n\n".join(files[ROOT / s / "index.md"] for s in PAGES)
    return files


def main(argv):
    stale = []
    for path, md in build().items():
        if "--check" in argv:
            if not path.exists() or path.read_text(encoding="utf-8") != md:
                stale.append(str(path.relative_to(ROOT)))
        else:
            path.write_text(md, encoding="utf-8")
    if stale:
        print("out of date: " + ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
