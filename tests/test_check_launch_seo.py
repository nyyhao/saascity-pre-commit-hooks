import tempfile
import unittest
from pathlib import Path

from saascity_hooks.check_launch_seo import (
    main_robots,
    main_sitemap,
    validate_robots_txt,
    validate_sitemap_xml,
)


class TestRobotsValidation(unittest.TestCase):
    def test_valid_robots(self) -> None:
        text = (
            "User-agent: *\n"
            "Allow: /\n"
            "Disallow: /admin/\n"
            "Sitemap: https://saascity.io/sitemap.xml\n"
        )
        self.assertEqual(validate_robots_txt(text, require_sitemap=True), [])

    def test_blocks_global_disallow(self) -> None:
        text = "User-agent: *\nDisallow: /\n"
        errors = validate_robots_txt(text)
        self.assertTrue(any("blocks all search crawlers" in e for e in errors))

    def test_flags_ai_crawler_block_when_enabled(self) -> None:
        text = "User-agent: GPTBot\nDisallow: /\n"
        errors = validate_robots_txt(text, disallow_ai_block=True)
        self.assertTrue(any("gptbot" in e.lower() for e in errors))

    def test_invalid_sitemap_url(self) -> None:
        text = "User-agent: *\nAllow: /\nSitemap: /sitemap.xml\n"
        errors = validate_robots_txt(text)
        self.assertTrue(any("absolute http(s) URL" in e for e in errors))

    def test_cli_robots_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ok = Path(tmp) / "robots.txt"
            ok.write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
            self.assertEqual(main_robots([str(ok)]), 0)

            bad = Path(tmp) / "bad_robots.txt"
            bad.write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
            self.assertEqual(main_robots([str(bad)]), 1)


class TestSitemapValidation(unittest.TestCase):
    def test_valid_urlset(self) -> None:
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>https://saascity.io/</loc></url>
          <url><loc>https://saascity.io/free-tools/robots-txt-generator</loc></url>
        </urlset>
        """
        self.assertEqual(validate_sitemap_xml(xml), [])

    def test_rejects_duplicate_and_http(self) -> None:
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>http://example.com/</loc></url>
          <url><loc>https://example.com/a</loc></url>
          <url><loc>https://example.com/a</loc></url>
        </urlset>
        """
        errors = validate_sitemap_xml(xml)
        self.assertEqual(len(errors), 2)

    def test_cli_sitemap_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ok = Path(tmp) / "sitemap.xml"
            ok.write_text(
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                "<url><loc>https://saascity.io/</loc></url></urlset>",
                encoding="utf-8",
            )
            self.assertEqual(main_sitemap([str(ok)]), 0)

            bad = Path(tmp) / "bad_sitemap.xml"
            bad.write_text("<not-a-sitemap></not-a-sitemap>", encoding="utf-8")
            self.assertEqual(main_sitemap([str(bad)]), 1)


if __name__ == "__main__":
    unittest.main()
