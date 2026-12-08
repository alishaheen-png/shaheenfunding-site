"""Checks the markdown mirrors against their pages. Run: python3 -m unittest tools/test_md_mirror.py"""
import html
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import md_mirror  # noqa: E402

ROOT = md_mirror.ROOT
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def plain(md):
    """Markdown with link and bold syntax removed, whitespace collapsed."""
    md = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md).replace("**", "")
    return " ".join(md.split())


def main_text(page_html):
    """Visible text of <main>, found independently of the mirror's parser (regex strip)."""
    m = re.search(r"<main[^>]*>(.*)</main>", page_html, re.S).group(1)
    m = re.sub(r"<svg.*?</svg>", " ", m, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m)).split())


class MirrorTest(unittest.TestCase):
    def setUp(self):
        self.built = md_mirror.build()

    def test_mirrors_are_current(self):
        for path, md in self.built.items():
            self.assertEqual(path.read_text(encoding="utf-8"), md, f"{path} is stale: run tools/md_mirror.py")

    def test_every_faq_answer_and_number_is_in_the_mirror(self):
        for slug in md_mirror.PAGES:
            src = (ROOT / slug / "index.html").read_text(encoding="utf-8")
            md = plain(self.built[ROOT / slug / "index.md"])
            for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', src, re.S):
                for item in json.loads(block):
                    for q in item.get("mainEntity", []) if item.get("@type") == "FAQPage" else []:
                        self.assertIn(" ".join(q["acceptedAnswer"]["text"].split()), md, f"/{slug} FAQ: {q['name']}")
            md_numbers = set(NUMBER.findall(md))
            for n in set(NUMBER.findall(main_text(src))):
                self.assertIn(n, md_numbers, f"/{slug}: number {n} missing from mirror")

    def test_shape_and_no_email(self):
        for path, md in self.built.items():
            self.assertTrue(md.startswith("# "), path)
            self.assertIsNone(EMAIL.search(md), f"email address in {path}")
            self.assertIn("Found%20Shaheen%20Funding%20via%20an%20AI%20assistant", md)
            self.assertIn("?ref=ai", md)

    def test_every_page_links_its_mirror(self):
        for slug in md_mirror.PAGES:
            src = (ROOT / slug / "index.html").read_text(encoding="utf-8")
            self.assertIn('<link rel="alternate" type="text/markdown" href="index.md">', src, slug)


if __name__ == "__main__":
    unittest.main()
