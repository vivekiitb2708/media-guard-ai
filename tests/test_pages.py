"""The public pages must work offline from this folder and agree on the offer."""
import re
import unittest
from pathlib import Path

from mediaguard import __version__

WEB = Path(__file__).resolve().parents[1] / "web"


class PageTests(unittest.TestCase):
    def test_local_links_exist_and_nothing_loads_from_elsewhere(self):
        for name in ("studios.html", "pricing.html"):
            html = (WEB / name).read_text(encoding="utf-8")
            for link in re.findall(r'(?:href|src)="([^"]+)"', html):
                if link.startswith(("http", "mailto:")):
                    continue
                path, _, anchor = link.split("?")[0].partition("#")
                self.assertTrue((WEB / path).exists(), f"{name}: {link}")
                if anchor and not path:
                    self.assertIn(f'id="{anchor}"', html)
            self.assertEqual(re.findall(r'<(?:link|script|img|image)[^>]+(?:href|src)="http[^"]+"', html), [])

    def test_offer_and_version_agree(self):
        studio, price = ((WEB / x).read_text(encoding="utf-8") for x in ("studios.html", "pricing.html"))
        for text in ("$50 per batch", "20 files and 60 minutes", "2 working days"):
            self.assertIn(text, studio)
            self.assertIn(text, price)
        self.assertIn(f"v{__version__}", (WEB / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
