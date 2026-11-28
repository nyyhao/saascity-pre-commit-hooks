# saascity-pre-commit-hooks

Zero-dependency [pre-commit](https://pre-commit.com) hooks for SaaS and web teams to catch accidental SEO regressions (`Disallow: /` staging leaks, broken `robots.txt` AI-crawler rules, malformed or duplicate `sitemap.xml` URLs) before they ship to production.

Built by [SaaSCity](https://saascity.io).

## Hooks

| Hook ID | Target Files | What It Checks |
| :--- | :--- | :--- |
| `check-robots-txt` | `robots.txt` | Directive syntax, accidental `User-agent: *` + `Disallow: /`, absolute `Sitemap:` URLs, optional AI-crawler block guard (`--disallow-ai-block`) and `--require-sitemap`. |
| `check-sitemap-xml` | `sitemap*.xml` | Well-formed XML, `<urlset>` / `<sitemapindex>` root element, valid `https://` `<loc>` entries, duplicate detection, and the 50,000-URL protocol cap. |

## Usage

Add to your repository's `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/nyyhao/saascity-pre-commit-hooks
    rev: v1.0.0
    hooks:
      - id: check-robots-txt
        args: ["--require-sitemap", "--disallow-ai-block"]
      - id: check-sitemap-xml
```

## Local Development & Tests

```bash
python3 -m unittest discover -s tests -v
```

## Related Free Tools

- [SaaSCity Launch Directory](https://saascity.io)
- [Free `robots.txt` Generator](https://saascity.io/free-tools/robots-txt-generator)
- [Free Domain Rating Checker](https://saascity.io/free-tools/domain-rating-checker)
- [SaaSCity MCP Server](https://saascity.io/mcp)

## License

MIT © [SaaSCity](https://saascity.io)
