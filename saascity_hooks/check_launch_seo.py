"""Validate local robots.txt and sitemap.xml files for SaaS launch readiness."""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterable, List, Optional, Sequence
from urllib.parse import urlparse

VALID_ROBOTS_DIRECTIVES = {
    "user-agent",
    "allow",
    "disallow",
    "sitemap",
    "crawl-delay",
    "host",
    "clean-param",
}

KNOWN_AI_CRAWLERS = {
    "gptbot",
    "oai-searchbot",
    "chatgpt-user",
    "claudebot",
    "claude-web",
    "anthropic-ai",
    "perplexitybot",
    "google-extended",
    "ccbot",
}

MAX_SITEMAP_URLS = 50_000


def validate_robots_txt(
    content: str,
    *,
    allow_global_disallow: bool = False,
    require_sitemap: bool = False,
    disallow_ai_block: bool = False,
) -> List[str]:
    """Validate robots.txt text and return a list of human-readable errors."""
    errors: List[str] = []
    current_agents: List[str] = []
    saw_any_group = False
    saw_sitemap = False

    for line_no, raw_line in enumerate(content.splitlines(), start=1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue

        if ":" not in line:
            errors.append(f"line {line_no}: missing ':' separator in '{line}'")
            continue

        key, value = (part.strip() for part in line.split(":", 1))
        key_lower = key.lower()

        if key_lower not in VALID_ROBOTS_DIRECTIVES:
            errors.append(f"line {line_no}: unknown directive '{key}'")
            continue

        if key_lower == "user-agent":
            if not value:
                errors.append(f"line {line_no}: empty User-agent value")
                continue
            saw_any_group = True
            current_agents.append(value.lower())
            continue

        if key_lower == "sitemap":
            parsed = urlparse(value)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                errors.append(
                    f"line {line_no}: Sitemap must be an absolute http(s) URL, got '{value}'"
                )
            else:
                saw_sitemap = True
            continue

        if not current_agents and key_lower in ("allow", "disallow", "crawl-delay"):
            errors.append(
                f"line {line_no}: '{key}' directive appears before any User-agent"
            )
            continue

        if key_lower == "disallow":
            if value == "/" and "*" in current_agents and not allow_global_disallow:
                errors.append(
                    f"line {line_no}: 'Disallow: /' under 'User-agent: *' blocks all search crawlers"
                )
            if (
                value == "/"
                and disallow_ai_block
                and any(agent in KNOWN_AI_CRAWLERS for agent in current_agents)
            ):
                blocked = sorted(
                    a for a in current_agents if a in KNOWN_AI_CRAWLERS
                )
                errors.append(
                    f"line {line_no}: AI crawler(s) {', '.join(blocked)} blocked with 'Disallow: /'"
                )
        elif key_lower == "crawl-delay":
            if not re.fullmatch(r"\d+(\.\d+)?", value):
                errors.append(
                    f"line {line_no}: Crawl-delay must be numeric, got '{value}'"
                )

    if not saw_any_group:
        errors.append("robots.txt defines no User-agent group")

    if require_sitemap and not saw_sitemap:
        errors.append("robots.txt is missing a Sitemap directive")

    return errors


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def validate_sitemap_xml(content: str, *, require_https: bool = True) -> List[str]:
    """Validate sitemap.xml content and return a list of human-readable errors."""
    errors: List[str] = []
    try:
        root = ET.fromstring(content)
    except ET.ParseError as exc:
        return [f"XML parse error: {exc}"]

    root_name = _strip_ns(root.tag)
    if root_name not in ("urlset", "sitemapindex"):
        return [
            f"invalid root element <{root_name}>; expected <urlset> or <sitemapindex>"
        ]

    entry_tag = "url" if root_name == "urlset" else "sitemap"
    entries = [child for child in root if _strip_ns(child.tag) == entry_tag]

    if not entries:
        errors.append(f"<{root_name}> contains no <{entry_tag}> entries")
        return errors

    if len(entries) > MAX_SITEMAP_URLS:
        errors.append(
            f"<{root_name}> contains {len(entries)} entries (protocol max is {MAX_SITEMAP_URLS})"
        )

    seen_locs: set[str] = set()
    for idx, entry in enumerate(entries, start=1):
        loc_el = next(
            (child for child in entry if _strip_ns(child.tag) == "loc"), None
        )
        if loc_el is None or not (loc_el.text and loc_el.text.strip()):
            errors.append(f"<{entry_tag}> #{idx}: missing or empty <loc>")
            continue

        loc = loc_el.text.strip()
        parsed = urlparse(loc)
        allowed_schemes = ("https",) if require_https else ("http", "https")
        if parsed.scheme not in allowed_schemes or not parsed.netloc:
            errors.append(
                f"<{entry_tag}> #{idx}: invalid <loc> URL '{loc}' (expected {'/'.join(allowed_schemes)})"
            )
            continue

        if loc in seen_locs:
            errors.append(f"<{entry_tag}> #{idx}: duplicate <loc> URL '{loc}'")
        seen_locs.add(loc)

    return errors


def _run_robots(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="check-robots-txt",
        description="Validate robots.txt syntax and AI-crawler/search launch rules.",
    )
    parser.add_argument("filenames", nargs="*", help="robots.txt file paths to check")
    parser.add_argument(
        "--allow-global-disallow",
        action="store_true",
        help="Allow 'Disallow: /' under 'User-agent: *' (e.g. staging repos).",
    )
    parser.add_argument(
        "--require-sitemap",
        action="store_true",
        help="Require at least one absolute Sitemap URL.",
    )
    parser.add_argument(
        "--disallow-ai-block",
        action="store_true",
        help="Fail if known AI search crawlers (GPTBot, ClaudeBot, PerplexityBot, etc.) are blocked.",
    )
    args = parser.parse_args(argv)

    exit_code = 0
    for filename in args.filenames:
        path = Path(filename)
        try:
            content = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"{filename}: unable to read file: {exc}", file=sys.stderr)
            exit_code = 1
            continue

        errors = validate_robots_txt(
            content,
            allow_global_disallow=args.allow_global_disallow,
            require_sitemap=args.require_sitemap,
            disallow_ai_block=args.disallow_ai_block,
        )
        for err in errors:
            print(f"{filename}: {err}", file=sys.stderr)
            exit_code = 1

    return exit_code


def _run_sitemap(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="check-sitemap-xml",
        description="Validate sitemap.xml well-formedness, URLs, and protocol limits.",
    )
    parser.add_argument("filenames", nargs="*", help="sitemap XML file paths to check")
    parser.add_argument(
        "--allow-http",
        action="store_true",
        help="Allow http:// URLs in addition to https:// URLs.",
    )
    args = parser.parse_args(argv)

    exit_code = 0
    for filename in args.filenames:
        path = Path(filename)
        try:
            content = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"{filename}: unable to read file: {exc}", file=sys.stderr)
            exit_code = 1
            continue

        errors = validate_sitemap_xml(content, require_https=not args.allow_http)
        for err in errors:
            print(f"{filename}: {err}", file=sys.stderr)
            exit_code = 1

    return exit_code


def main_robots(argv: Optional[Sequence[str]] = None) -> int:
    return _run_robots(argv)


def main_sitemap(argv: Optional[Sequence[str]] = None) -> int:
    return _run_sitemap(argv)


if __name__ == "__main__":
    raise SystemExit(main_robots())
