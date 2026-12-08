"""Crawl a website (same domain) and write a prioritised technical-SEO audit in markdown.

  python seo_audit.py https://example.com --max-pages 100 --out seo-audit.md [--psi]
Checks: status codes & redirects, titles & meta descriptions (missing/length/duplicates), H1s, canonical,
noindex, image alt text, broken internal/external links, page size & response time, thin content,
Open Graph tags, structured data, mobile viewport, lang, HTTPS & mixed content, robots.txt and sitemap.xml.
--psi adds Google PageSpeed Insights (mobile) scores for the home page (free, no key, rate-limited).
Needs: requests, beautifulsoup4.
"""
import argparse
import collections
import json
import re
import sys
import time
from urllib.parse import urldefrag, urljoin, urlparse
from urllib import robotparser

import requests
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (compatible; seo-audit-skill/1.0)"
SKIP_EXT = re.compile(r"\.(jpg|jpeg|png|gif|webp|svg|pdf|zip|mp4|mp3|css|js|ico|woff2?|ttf|xml|json)$", re.I)


def norm(u):
    u, _ = urldefrag(u)
    p = urlparse(u)
    return p._replace(path=p.path or "/").geturl()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--max-pages", type=int, default=100)
    ap.add_argument("--out", default="seo-audit.md")
    ap.add_argument("--delay", type=float, default=0.3, help="seconds between requests (be polite)")
    ap.add_argument("--no-external", action="store_true", help="don't check external links")
    ap.add_argument("--psi", action="store_true", help="add PageSpeed Insights scores for the start URL")
    a = ap.parse_args()

    start = norm(a.url if "://" in a.url else "https://" + a.url)
    host = urlparse(start).netloc
    s = requests.Session()
    s.headers["User-Agent"] = UA
    site = f"{urlparse(start).scheme}://{host}"

    issues = collections.defaultdict(list)  # (severity, check) -> [detail]

    def flag(sev, check, detail):
        issues[(sev, check)].append(detail)

    # robots + sitemap
    rp = robotparser.RobotFileParser()
    robots_txt = ""
    try:
        r = s.get(site + "/robots.txt", timeout=15)
        robots_txt = r.text if r.status_code == 200 else ""
    except requests.RequestException:
        pass
    rp.parse(robots_txt.splitlines())
    if not robots_txt:
        flag(2, "No robots.txt", site + "/robots.txt")
    if re.search(r"^\s*disallow:\s*/\s*$", robots_txt, re.I | re.M) and re.search(r"user-agent:\s*\*", robots_txt, re.I):
        flag(1, "robots.txt blocks the whole site (Disallow: /)", site + "/robots.txt")
    sitemaps = re.findall(r"^\s*sitemap:\s*(\S+)", robots_txt, re.I | re.M) or [site + "/sitemap.xml"]
    sitemap_urls = set()
    for sm in sitemaps[:3]:
        try:
            r = s.get(sm, timeout=15)
            if r.status_code == 200 and "<" in r.text:
                sitemap_urls |= {norm(u) for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", r.text)}
        except requests.RequestException:
            pass
    if not sitemap_urls:
        flag(2, "No XML sitemap found", ", ".join(sitemaps))

    queue, seen, pages = [start], {start}, {}
    links_to = collections.defaultdict(set)  # target -> source pages
    external = set()
    while queue and len(pages) < a.max_pages:
        url = queue.pop(0)
        if not rp.can_fetch(UA, url) and robots_txt:
            flag(3, "Blocked by robots.txt (not crawled)", url)
            continue
        t0 = time.time()
        try:
            r = s.get(url, timeout=20, allow_redirects=True)
        except requests.RequestException as e:
            flag(1, "Page failed to load", f"{url} ({type(e).__name__})")
            continue
        ms = (time.time() - t0) * 1000
        time.sleep(a.delay)
        final = norm(r.url)
        info = {"status": r.status_code, "ms": ms, "kb": len(r.content) / 1024, "redirects": len(r.history), "final": final}
        pages[url] = info
        if r.history:
            if len(r.history) > 1:
                flag(2, "Redirect chain (more than 1 hop)", f"{url} -> {final} ({len(r.history)} hops)")
            if urlparse(final).netloc != host:
                continue
        if r.status_code >= 400:
            continue
        if "text/html" not in r.headers.get("content-type", ""):
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
        desc_tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        desc = (desc_tag.get("content") or "").strip() if desc_tag else ""
        robots_meta = soup.find("meta", attrs={"name": re.compile("^robots$", re.I)})
        canon = soup.find("link", rel=lambda v: v and "canonical" in v)
        h1s = [h.get_text(" ", strip=True) for h in soup.find_all("h1")]
        text = soup.get_text(" ", strip=True)
        words = len(text.split())
        info.update(title=title, desc=desc, h1=len(h1s), words=words)
        if not title:
            flag(1, "Missing <title>", url)
        elif len(title) > 60:
            flag(3, "Title longer than 60 characters (cut off in Google)", f"{url} ({len(title)}): {title[:80]}")
        elif len(title) < 20:
            flag(3, "Title shorter than 20 characters", f"{url}: {title}")
        if not desc:
            flag(2, "Missing meta description", url)
        elif len(desc) > 160:
            flag(3, "Meta description longer than 160 characters", f"{url} ({len(desc)})")
        elif len(desc) < 70:
            flag(3, "Meta description shorter than 70 characters", f"{url} ({len(desc)})")
        if len(h1s) == 0:
            flag(2, "No H1 heading", url)
        elif len(h1s) > 1:
            flag(3, "More than one H1", f"{url} ({len(h1s)})")
        if robots_meta and "noindex" in (robots_meta.get("content") or "").lower():
            flag(1 if url == start else 2, "Page is noindex (won't appear in Google)", url)
        if "noindex" in r.headers.get("x-robots-tag", "").lower():
            flag(1, "X-Robots-Tag: noindex header", url)
        if not canon:
            flag(3, "No canonical tag", url)
        elif norm(urljoin(url, canon.get("href", ""))) != final:
            flag(3, "Canonical points to another URL", f"{url} -> {canon.get('href')}")
        if not soup.find("meta", attrs={"name": "viewport"}):
            flag(1, "No mobile viewport meta tag", url)
        if url == start:
            if not (soup.html and soup.html.get("lang")):
                flag(3, "No <html lang> attribute", url)
            if not soup.find("meta", property="og:title") or not soup.find("meta", property="og:image"):
                flag(3, "Missing Open Graph tags (og:title/og:image) for social sharing", url)
            if not soup.find("script", type="application/ld+json"):
                flag(3, "No structured data (JSON-LD) on the home page", url)
        if words < 250 and url != start:
            flag(3, "Thin content (under 250 words)", f"{url} ({words} words)")
        if ms > 1500:
            flag(2, "Slow server response (> 1.5 s)", f"{url} ({ms:.0f} ms)")
        if info["kb"] > 500:
            flag(3, "Heavy HTML (> 500 KB)", f"{url} ({info['kb']:.0f} KB)")
        no_alt = [img.get("src", "")[:80] for img in soup.find_all("img") if not (img.get("alt") or "").strip() and img.get("alt") is None]
        if no_alt:
            flag(2, "Images without alt text", f"{url}: {len(no_alt)} (e.g. {no_alt[0]})")
        if urlparse(url).scheme == "https":
            mixed = [t.get("src") for t in soup.find_all(["img", "script", "iframe"]) if (t.get("src") or "").startswith("http://")]
            if mixed:
                flag(1, "Mixed content (http:// resources on an https page)", f"{url}: {mixed[0]}")
        for tag in soup.find_all("a", href=True):
            href = tag["href"].strip()
            if href.startswith(("mailto:", "tel:", "javascript:", "#")):
                continue
            u = norm(urljoin(final, href))
            if urlparse(u).scheme not in ("http", "https"):
                continue
            if urlparse(u).netloc == host:
                links_to[u].add(url)
                if u not in seen and not SKIP_EXT.search(urlparse(u).path):
                    seen.add(u)
                    queue.append(u)
            else:
                external.add((u, url))

    # broken internal links found but not crawled because of the page cap: check them with HEAD
    for u in [u for u in links_to if u not in pages][: 200]:
        if SKIP_EXT.search(urlparse(u).path):
            continue
        try:
            r = s.head(u, timeout=15, allow_redirects=True)
            pages.setdefault(u, {"status": r.status_code, "ms": 0, "kb": 0, "redirects": len(r.history), "final": norm(r.url), "uncrawled": True})
        except requests.RequestException:
            pass
    for u, info in pages.items():
        if info["status"] >= 400:
            srcs = sorted(links_to.get(u, []))[:3]
            flag(1, f"Broken internal link ({info['status']})", f"{u}  linked from: {', '.join(srcs) or 'start URL'}")
        elif info["redirects"] and u in links_to and not info.get("uncrawled"):
            flag(3, "Internal link goes through a redirect (link to the final URL)", f"{u} -> {info['final']}")
    if not a.no_external:
        checked = {}
        for u, src in list(external)[:150]:
            if u not in checked:
                try:
                    r = s.head(u, timeout=10, allow_redirects=True)
                    if r.status_code in (403, 405, 429):
                        r = s.get(u, timeout=10, stream=True)
                    checked[u] = r.status_code
                except requests.RequestException:
                    checked[u] = "error"
            st = checked[u]
            if st == "error" or (isinstance(st, int) and st >= 400 and st not in (401, 403, 429, 999)):
                flag(2, "Broken external link", f"{u} ({st})  on {src}")

    ok_pages = {u: p for u, p in pages.items() if p.get("title") is not None and p["status"] < 400}
    for field, name in (("title", "Duplicate titles"), ("desc", "Duplicate meta descriptions")):
        groups = collections.defaultdict(list)
        for u, p in ok_pages.items():
            if p.get(field):
                groups[p[field]].append(u)
        for val, us in groups.items():
            if len(us) > 1:
                flag(2, name, f'"{val[:70]}" on {len(us)} pages: {", ".join(us[:3])}')
    if sitemap_urls:
        crawled = set(ok_pages)
        orphan = [u for u in sitemap_urls if u not in links_to and u != start]
        if orphan:
            flag(3, "In sitemap but not linked from crawled pages (orphan?)", f"{len(orphan)} e.g. {orphan[0]}")
        missing = [u for u in crawled if u not in sitemap_urls]
        if missing and len(sitemap_urls) > 3:
            flag(3, "Crawled pages missing from the sitemap", f"{len(missing)} e.g. {missing[0]}")
    if urlparse(start).scheme == "https":
        try:
            r = s.get("http://" + host + "/", timeout=15, allow_redirects=True)
            if not r.url.startswith("https://"):
                flag(1, "http:// does not redirect to https://", "http://" + host + "/")
        except requests.RequestException:
            pass

    psi = ""
    if a.psi:
        try:
            r = requests.get("https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
                             params={"url": start, "strategy": "mobile", "category": ["performance", "seo", "accessibility", "best-practices"]}, timeout=120)
            lh = r.json()["lighthouse"]
            sc = {k: round(v["score"] * 100) for k, v in lh["categories"].items()}
            au = lh["audits"]
            psi = (f"\n## PageSpeed (mobile, home page)\n\nPerformance **{sc.get('performance')}**, SEO **{sc.get('seo')}**, "
                   f"Accessibility **{sc.get('accessibility')}**, Best practices **{sc.get('best-practices')}**  \n"
                   f"LCP {au['largest-contentful-paint']['displayValue']}, CLS {au['cumulative-layout-shift']['displayValue']}, "
                   f"TBT {au['total-blocking-time']['displayValue']}\n")
        except Exception as e:  # noqa: BLE001
            psi = f"\n## PageSpeed\n\nPageSpeed Insights call failed ({type(e).__name__}); try again later or run it at pagespeed.web.dev.\n"

    sev_name = {1: "Critical", 2: "Important", 3: "Nice to fix"}
    n_ok = len(ok_pages)
    avg_ms = sum(p["ms"] for p in ok_pages.values()) / max(1, n_ok)
    counts = collections.Counter(sev for sev, _ in issues)
    score = max(0, 100 - 12 * counts[1] - 4 * counts[2] - 1 * counts[3])
    out = [f"# SEO audit: {host}\n",
           f"Crawled **{len(pages)}** URLs ({n_ok} HTML pages) from {start} - avg response {avg_ms:.0f} ms - "
           f"sitemap URLs: {len(sitemap_urls)}\n",
           f"**Health score: {score}/100** - {counts[1]} critical, {counts[2]} important, {counts[3]} minor issue types\n"]
    for sev in (1, 2, 3):
        items = [(c, d) for (sv, c), d in issues.items() if sv == sev]
        if not items:
            continue
        out.append(f"\n## {sev_name[sev]}\n")
        for check, details in sorted(items, key=lambda x: -len(x[1])):
            out.append(f"### {check} ({len(details)})")
            out += [f"- {d}" for d in details[:15]]
            if len(details) > 15:
                out.append(f"- ...and {len(details) - 15} more")
    out.append(psi)
    out.append("\n## Pages crawled\n\n| URL | Status | ms | KB | Words | Title |\n|---|---|---|---|---|---|")
    for u, p in list(pages.items())[:300]:
        out.append(f"| {u} | {p['status']} | {p['ms']:.0f} | {p['kb']:.0f} | {p.get('words', '')} | {(p.get('title') or '')[:50].replace('|', '/')} |")
    report = "\n".join(out)
    open(a.out, "w", encoding="utf-8").write(report)
    print("\n".join(out[:3]))
    for (sev, check), d in sorted(issues.items()):
        print(f"  [{sev_name[sev]}] {check}: {len(d)}")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
