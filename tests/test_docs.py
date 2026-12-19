"""Exercise local Markdown links and the public lesson map without network access."""

from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from labs.course import LESSONS


ROOT = Path(__file__).resolve().parents[1]


def anchors(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            yield re.sub(r"[^\w\- ]", "", line.lstrip("# ").lower()).replace(" ", "-")


class DocsTest(unittest.TestCase):
    def test_local_links(self):
        paths = list(ROOT.glob("*.md")) + list((ROOT / "docs").glob("*.md"))
        for path in paths:
            if path.name in ("AGENTS.md", "PROJECT.md"):
                continue
            for link in re.findall(r"\[[^\]\n]*\]\(([^)\n]+)\)", path.read_text(encoding="utf-8")):
                parsed = urlsplit(link)
                if parsed.scheme or parsed.netloc:
                    continue
                with self.subTest(page=path.name, link=link):
                    dest = (path.parent / unquote(parsed.path)).resolve() if parsed.path else path
                    self.assertTrue(dest.is_relative_to(ROOT))
                    self.assertTrue(dest.exists(), dest)
                    if parsed.fragment:
                        self.assertIn(unquote(parsed.fragment), set(anchors(dest)))

    def test_numbered_lessons_and_public_charts(self):
        course = (ROOT / "docs/course.md").read_text(encoding="utf-8")
        self.assertEqual([int(s) for s in re.findall(r"^\| \[(\d+)\]", course, re.M)],
                         list(range(1, len(LESSONS) + 1)))
        for path in (ROOT / "docs/images").glob("*.svg"):
            doc = ElementTree.parse(path)
            self.assertTrue(doc.findtext(".//{*}title"))
            self.assertTrue(doc.findall(".//{*}polyline"))
