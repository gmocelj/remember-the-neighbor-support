#!/usr/bin/env python3
"""Site-specific sensors for the Remember the Neighbor support site (static Next.js export).

  site_check.py source [FILE ...]   source rules on app/ and components/ (default: all .ts/.tsx there)
  site_check.py dates  [FILE ...]   policy pages changed -> LAST_UPDATED / CONTENT_UPDATED must change too
  site_check.py output [OUT_DIR]    checks the built export (default: out/)

Every finding is one line: `<path>:<line>:<col>: <severity> <rule> — <message>`, followed by one
guidance line per rule that fired. Exit 0 = clean, 1 = findings, 3 = could not check.
Standard library only; Python 3.9+.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urlsplit
from xml.etree import ElementTree

ROOT = Path(os.environ.get("HARNESS_ROOT") or Path(__file__).resolve().parents[2]).resolve()
SITE_TS = ROOT / "lib" / "site.ts"
NEXT_CONFIG = ROOT / "next.config.mjs"
POLICY_PAGES = {"app/privacy/page.tsx", "app/terms/page.tsx"}
SOURCE_DIRS = ("app", "components")

GUIDANCE = {
    "site/hardcoded-constant":
        "Import the constant from `@/lib/site` and interpolate it (e.g. {SUPPORT_EMAIL} in JSX, "
        "`${SUPPORT_EMAIL}` in strings). lib/site.ts is the single source of truth; a copied value "
        "goes stale the next time the address or URL changes. Do not edit lib/site.ts to match a typo.",
    "site/raw-internal-link":
        "Use `<Link href=\"/route/\">` from next/link for internal pages. A raw <a href=\"/...\"> skips "
        "basePath and 404s on GitHub Pages (the site lives under /remember-the-neighbor-support/).",
    "site/policy-date":
        "Policy text changed: set LAST_UPDATED (human date) and CONTENT_UPDATED (ISO date, used by the "
        "sitemap) in lib/site.ts to the date of this change, both the same day. If the edit was purely "
        "cosmetic (typo, markup) and the user agrees the policy did not change, say so in your answer instead.",
    "site/date-mismatch":
        "LAST_UPDATED and CONTENT_UPDATED in lib/site.ts must describe the same day. Fix whichever one is stale.",
    "site/broken-link":
        "The built page links to a file that is not in the export. Fix the href in the source page "
        "(routes end with a slash: /support/), or add the missing page/asset. Do not delete the link to get green.",
    "site/outside-base-path":
        "A root-relative URL that does not start with the basePath breaks on GitHub Pages. Use next/link "
        "(<Link>) or next/image, which add basePath; for other assets build the URL from REPO_BASE_PATH.",
    "site/blank-without-noopener":
        "Links with target=\"_blank\" need rel=\"noopener noreferrer\" (tab-nabbing, referrer leak).",
    "site/missing-title":
        "Every page needs a unique, non-empty <title>: export `metadata` with `title` from the page.",
    "site/canonical":
        "Each page exports `alternates: { canonical: `${SITE_URL}/<route>/` }` pointing at its own URL "
        "(with trailing slash). A canonical pointing elsewhere tells search engines to drop this page.",
    "site/description":
        "Every public page exports its own `description` of 110–160 characters: a one- or two-sentence "
        "promise to a person deciding whether to click, using only facts the page states.",
    "site/duplicate-title":
        "Each public page needs its own title (`metadata.title` in the page). Shared titles make search "
        "results indistinguishable.",
    "site/og-image":
        "Every public page needs og:image as an absolute URL under SITE_URL that exists in the export. "
        "Add `images: [OG_IMAGE]` from @/lib/site to the page's `openGraph`; a page-level openGraph "
        "replaces the layout's, image included. Do not use a relative URL (no preview) or Next's "
        "opengraph-image file (doubles basePath, extensionless on GitHub Pages).",
    "site/json-ld":
        "The application/ld+json block must be valid JSON with @context and @type, and describe only what "
        "the page shows. Build it with components/json-ld.tsx from the same data the page renders.",
    "site/keywords":
        "Remove `keywords` from metadata: search engines ignore <meta name=\"keywords\">.",
    "site/robots":
        "Public pages must be indexable (no noindex) and the 404 page must be noindex without a canonical. "
        "Check `robots` in the page/layout metadata — a noindex shipped to production silently drops traffic.",
    "site/robots-txt":
        "robots.txt (app/robots.ts) must not disallow / or /_next/ — crawlers need the CSS/JS to render "
        "pages — and must point at the sitemap under SITE_URL.",
    "site/sitemap":
        "app/sitemap.ts must list exactly the public routes in the export. Add the new route there (with "
        "lastModified from CONTENT_UPDATED) or remove the stale entry.",
}


def emit(findings: List[Tuple[str, int, str, str, str]]) -> int:
    used: List[str] = []
    for path, line, sev, rule, msg in findings:
        print(f"{path}:{line}:1: {sev} {rule} — {msg}")
        if rule not in used:
            used.append(rule)
    for rule in used:
        print(f"  → [{rule}] {GUIDANCE[rule]}")
    errors = sum(1 for f in findings if f[2] == "error")
    print(f"site-check findings={len(findings)} errors={errors}")
    return 1 if findings else 0


def site_constants() -> Dict[str, str]:
    text = SITE_TS.read_text(encoding="utf-8")
    return dict(re.findall(r"export const (\w+)\s*=\s*'([^']*)'", text))


def base_path() -> str:
    if "REPO_BASE_PATH" in os.environ:
        return os.environ["REPO_BASE_PATH"]
    m = re.search(r"REPO_BASE_PATH\s*\?\?\s*'([^']*)'", NEXT_CONFIG.read_text(encoding="utf-8"))
    if not m:
        raise RuntimeError("could not read the basePath default from next.config.mjs")
    return m.group(1)


def rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return p.as_posix()


# ---------------------------------------------------------------------------- source

def source_files(args: List[str]) -> List[Path]:
    if args:
        files = [(ROOT / a) if not os.path.isabs(a) else Path(a) for a in args]
    else:
        files = [p for d in SOURCE_DIRS for p in (ROOT / d).rglob("*") if p.is_file()]
    return [f for f in files
            if f.suffix in (".ts", ".tsx") and f.exists() and rel(f).split("/")[0] in SOURCE_DIRS]


def check_source(args: List[str]) -> int:
    consts = site_constants()
    watched = {name: value for name, value in consts.items()
               if name in ("SUPPORT_EMAIL", "APP_STORE_URL", "PLAY_STORE_URL") and value}
    host = "gmocelj.github.io"
    raw_link = re.compile(r"<a\b[^>]*\bhref=[\"'{`]+/(?!/)")
    findings = []
    for f in source_files(args):
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for name, value in watched.items():
                if value in line:
                    findings.append((rel(f), n, "error", "site/hardcoded-constant",
                                     f"literal {value!r} — use {name} from @/lib/site"))
            if host in line:
                findings.append((rel(f), n, "error", "site/hardcoded-constant",
                                 f"literal site host {host!r} — build URLs from SITE_URL in @/lib/site"))
            if raw_link.search(line):
                findings.append((rel(f), n, "error", "site/raw-internal-link",
                                 "raw <a href=\"/…\"> for an internal route"))
    return emit(findings)


# ---------------------------------------------------------------------------- dates

def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def check_dates(args: List[str]) -> int:
    from datetime import datetime
    consts = site_constants()
    findings = []
    site_line = 1
    try:
        human = datetime.strptime(consts["LAST_UPDATED"], "%B %d, %Y").date()
        iso = datetime.strptime(consts["CONTENT_UPDATED"], "%Y-%m-%d").date()
        if human != iso:
            findings.append(("lib/site.ts", site_line, "error", "site/date-mismatch",
                             f"LAST_UPDATED={consts['LAST_UPDATED']!r} vs CONTENT_UPDATED={consts['CONTENT_UPDATED']!r}"))
    except (KeyError, ValueError) as exc:
        findings.append(("lib/site.ts", site_line, "error", "site/date-mismatch", f"cannot parse dates: {exc}"))
    changed = {rel((ROOT / a) if not os.path.isabs(a) else Path(a)) for a in args}
    touched = sorted(changed & POLICY_PAGES)
    if touched:
        diff = git("diff", "HEAD", "--unified=0", "--", "lib/site.ts")
        if not re.search(r"^\+.*\b(LAST_UPDATED|CONTENT_UPDATED)\b", diff, re.M):
            for page in touched:
                findings.append((page, 1, "warning", "site/policy-date",
                                 "policy page changed but LAST_UPDATED/CONTENT_UPDATED in lib/site.ts did not"))
    return emit(findings)


# ---------------------------------------------------------------------------- output

class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.refs: List[Tuple[int, str, str, Dict[str, str]]] = []
        self.title = ""
        self._in_title = False
        self.canonical: Optional[str] = None
        self.meta: Dict[str, List[str]] = {}
        self.json_ld: List[str] = []
        self._in_ld = False

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        line = self.getpos()[0]
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            key = a.get("name") or a.get("property")
            if key:
                self.meta.setdefault(key.lower(), []).append(a.get("content", ""))
        if tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld = True
            self.json_ld.append("")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href", "")
        for attr in ("href", "src"):
            if attr in a and tag in ("a", "link", "script", "img", "source"):
                self.refs.append((line, tag, a[attr], a))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "script":
            self._in_ld = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_ld:
            self.json_ld[-1] += data


def resolve(out: Path, url_path: str) -> bool:
    target = out / url_path.lstrip("/")
    if url_path.endswith("/"):
        return (target / "index.html").is_file()
    return target.is_file() or target.with_suffix(".html").is_file() or (target / "index.html").is_file()


def route_of(out: Path, page: Path) -> str:
    r = page.relative_to(out).as_posix()
    return "/" if r == "index.html" else "/" + r[: -len("index.html")]


def source_of(route: str) -> str:
    if route.startswith(("/404", "/_not-found")):
        return "app/not-found.tsx"
    return f"app{route}page.tsx"


def check_output(args: List[str]) -> int:
    out = (ROOT / (args[0] if args else "out")).resolve()
    if not (out / "index.html").is_file():
        print(f"COULD NOT CHECK: {rel(out)}/index.html missing — run `npm run build` first")
        return 3
    bp = base_path()
    consts = site_constants()
    site_url = f"https://gmocelj.github.io{bp}"
    findings = []
    pages = sorted(p for p in out.rglob("index.html") if "_next" not in p.parts)
    titles: Dict[str, List[str]] = {}
    public_routes: Set[str] = set()
    for page in pages:
        route = route_of(out, page)
        is_404 = route.startswith("/404") or route.startswith("/_not-found")
        if not is_404:
            public_routes.add(route)
        parser = PageParser()
        parser.feed(page.read_text(encoding="utf-8"))
        where = f"{rel(page)} (source: {source_of(route)})"
        for line, tag, url, attrs in parser.refs:
            parts = urlsplit(url)
            if parts.scheme or url.startswith(("#", "mailto:", "tel:", "data:")) or not url:
                if tag == "a" and attrs.get("target") == "_blank" and "noopener" not in attrs.get("rel", ""):
                    findings.append((where, line, "error", "site/blank-without-noopener", f"{url}"))
                continue
            if not url.startswith("/"):
                continue  # relative URLs are not produced by this site; skip rather than guess
            if bp and not (parts.path == bp or parts.path.startswith(bp + "/")):
                findings.append((where, line, "error", "site/outside-base-path", f"<{tag}> {url}"))
                continue
            if not resolve(out, parts.path[len(bp):] or "/"):
                findings.append((where, line, "error", "site/broken-link", f"<{tag}> {url} → no such file in export"))
        robots = " ".join(parser.meta.get("robots", [])).lower()
        if parser.meta.get("keywords"):
            findings.append((where, 1, "error", "site/keywords", "<meta name=\"keywords\"> present"))
        for block in parser.json_ld:
            try:
                data = json.loads(block)
                if not isinstance(data, dict) or "@context" not in data or not ("@type" in data or "@graph" in data):
                    raise ValueError("missing @context or @type/@graph")
            except ValueError as exc:
                findings.append((where, 1, "error", "site/json-ld", f"invalid structured data: {exc}"))
        if is_404:
            if "noindex" not in robots or "index, follow" in robots.replace("noindex, follow", ""):
                findings.append((where, 1, "error", "site/robots", f"404 robots meta {robots!r}, expected noindex only"))
            if parser.canonical:
                findings.append((where, 1, "error", "site/robots", f"404 has canonical {parser.canonical!r}"))
        if not is_404:
            if "noindex" in robots:
                findings.append((where, 1, "error", "site/robots", f"public page has robots {robots!r}"))
            desc = (parser.meta.get("description") or [""])[0].strip()
            if not 110 <= len(desc) <= 160:
                findings.append((where, 1, "error", "site/description", f"description is {len(desc)} chars (110–160)"))
            titles.setdefault(parser.title.strip(), []).append(route)
            images = parser.meta.get("og:image", [])
            if not images:
                findings.append((where, 1, "error", "site/og-image", "no og:image"))
            for img in images:
                ip = urlsplit(img)
                if not img.startswith(site_url + "/"):
                    findings.append((where, 1, "error", "site/og-image", f"og:image {img!r} is not an absolute URL under {site_url}"))
                elif not resolve(out, ip.path[len(bp):]):
                    findings.append((where, 1, "error", "site/og-image", f"og:image {img!r} → no such file in export"))
            if not parser.title.strip():
                findings.append((where, 1, "error", "site/missing-title", "empty or missing <title>"))
            expected = f"{site_url}{route}"
            if parser.canonical != expected:
                findings.append((where, 1, "error", "site/canonical",
                                 f"canonical {parser.canonical!r}, expected {expected!r}"))
    for title, routes in titles.items():
        if title and len(routes) > 1:
            findings.append(("out", 1, "error", "site/duplicate-title", f"{title!r} on {', '.join(sorted(routes))}"))
    robots_txt = out / "robots.txt"
    if not robots_txt.is_file():
        findings.append(("app/robots.ts", 1, "error", "site/robots-txt", "robots.txt missing from export"))
    else:
        rt = robots_txt.read_text(encoding="utf-8")
        for m in re.finditer(r"^Disallow:\s*(\S*)\s*$", rt, re.M | re.I):
            if m.group(1) in ("/", "/_next/", "/_next") or m.group(1).startswith(bp + "/_next"):
                findings.append(("app/robots.ts", 1, "error", "site/robots-txt", f"Disallow: {m.group(1)}"))
        if f"Sitemap: {site_url}/sitemap.xml" not in rt:
            findings.append(("app/robots.ts", 1, "error", "site/robots-txt", "no Sitemap line pointing at the site's sitemap.xml"))
    sitemap = out / "sitemap.xml"
    if not sitemap.is_file():
        findings.append((rel(sitemap), 1, "error", "site/sitemap", "sitemap.xml missing from export"))
    else:
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = {e.text.strip() for e in ElementTree.parse(sitemap).getroot().findall("s:url/s:loc", ns) if e.text}
        listed = {loc[len(site_url):] or "/" for loc in locs if loc.startswith(site_url)}
        for loc in sorted(l for l in locs if not l.startswith(site_url)):
            findings.append(("app/sitemap.ts", 1, "error", "site/sitemap", f"entry {loc} is not under {site_url}"))
        for r in sorted(public_routes - listed):
            findings.append(("app/sitemap.ts", 1, "error", "site/sitemap", f"route {r} is missing from the sitemap"))
        for r in sorted(listed - public_routes):
            findings.append(("app/sitemap.ts", 1, "error", "site/sitemap", f"sitemap lists {r}, which is not in the export"))
    if not consts.get("SUPPORT_EMAIL"):
        findings.append(("lib/site.ts", 1, "error", "site/hardcoded-constant", "SUPPORT_EMAIL is empty"))
    print(f"site-output pages={len(pages)} routes={len(public_routes)}")
    return emit(findings)


def main(argv: List[str]) -> int:
    if not argv or argv[0] not in ("source", "dates", "output"):
        print(__doc__)
        return 3
    try:
        return {"source": check_source, "dates": check_dates, "output": check_output}[argv[0]](argv[1:])
    except (OSError, RuntimeError, subprocess.CalledProcessError, ElementTree.ParseError) as exc:
        print(f"COULD NOT CHECK: {exc}")
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
