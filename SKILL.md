---
name: website-seo-audit
description: Run a real technical SEO audit on any website - crawls the site, checks every page for broken links, missing or duplicate titles and meta descriptions, H1s, canonicals, noindex, image alt text, slow or heavy pages, thin content, mobile viewport, HTTPS and mixed content, robots.txt and sitemap, Open Graph and structured data, plus optional Google PageSpeed scores - then writes a prioritised fix list with exact URLs and ready-to-paste fixes. Use when the user asks for an SEO audit, site health check, why their site doesn't rank, or a client SEO report.
---

# Website SEO audit

A good audit is specific: **which URL, what's wrong, why it matters, the exact fix.** No generic SEO
advice and no ranking promises.

## 1. Scope

Ask for the start URL, roughly how big the site is, and whether this is the user's own site or a client's
(client → produce a clean report they can send). Only audit sites the user owns or has permission to
audit, and keep the crawl polite (default 0.3 s between requests, robots.txt respected).

## 2. Crawl

```
python scripts/seo_audit.py https://example.com --max-pages 200 --out seo-audit.md --psi
```
Needs `requests` and `beautifulsoup4`. It crawls internal links breadth-first from the start URL and checks:

| Area | Checks |
|---|---|
| Indexing | robots.txt present / not blocking everything, XML sitemap, noindex meta or header, canonical tag, http→https redirect |
| Links | broken internal links (with the pages linking to them), broken external links, redirect chains, internal links through redirects, sitemap vs crawled pages |
| On-page | title missing / too long / too short / duplicate, meta description missing / length / duplicate, H1 missing or multiple, thin content (<250 words), images without alt |
| Tech | server response time, HTML weight, mobile viewport, `<html lang>`, mixed http content, Open Graph tags, JSON-LD structured data |
| Speed | `--psi`: Google PageSpeed Insights mobile scores + LCP / CLS / TBT for the home page |

Output: a health score, issues grouped **Critical → Important → Nice to fix** with the affected URLs,
and a table of every crawled page (status, ms, KB, words, title).

JavaScript-only sites (content rendered in the browser) show up as near-empty pages: say so, and check
a few pages in a browser before concluding they're thin.

## 3. Turn findings into fixes

Read `seo-audit.md`, then for the top issues write the actual fix, e.g.:
- **Titles/descriptions**: write new ones for each flagged page (title 50-60 chars with the main keyword
  first and the brand last; description 140-155 chars with a reason to click). Give them as a table:
  URL | new title | new description.
- **Broken links**: list source page → broken URL → suggested replacement or a 301 redirect rule
  (for nginx, Apache `.htaccess`, Netlify `_redirects`, or Vercel, depending on their host).
- **Missing alt**: suggest alt text per image from its file name and context.
- **Structured data**: a ready JSON-LD block (Organization / LocalBusiness / Article / Product) filled
  with their real details; ask for anything you don't know.
- **Speed**: the 3 biggest wins from the PageSpeed audits (images to WebP/AVIF, lazy-loading, render-blocking
  JS/CSS, caching), not a list of 20.

## 4. Deliver

`seo-audit.md` (raw findings) and `seo-fixes.md`: a one-page summary for the owner (score, top 5 fixes in
plain words, effort and impact for each), then the detailed fixes. For a client, offer it as a PDF.
Suggest re-running the script after fixes to show the score going up.
