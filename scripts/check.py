#!/usr/bin/env python3
"""Static checks for this single-page data explorer. No dependencies.

The repository had no CI, so nothing held the page to its own security policy.

The specific thing this exists for: the Content-Security-Policy is declared
**twice**, as a `<meta http-equiv>` in index.html and as a header in
netlify.toml. A browser enforces the intersection of the two, so the tighter one
governs and the looser one is invisible. They had drifted: the header was copied
verbatim from the Experiments repository, which hosts many tools, and allowed 17
origins this site never touches. Nothing broke, and nothing would have, until
someone deleted the meta tag believing the header covered it and silently widened
the policy instead.

A CSP that is too tight fails silently too: the script simply does not load, the
chart does not draw, and only the browser console says why.

Run:  python3 scripts/check.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
TOML = (ROOT / "netlify.toml").read_text(encoding="utf-8")

failures = []


def check(name, fn):
    try:
        note = fn()
        print(f"  ok    {name}" + (f" ({note})" if note else ""))
    except AssertionError as e:
        failures.append(name)
        print(f"  FAIL  {name}\n        {e}")


def parse_csp(text):
    out = {}
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        name, *values = part.split()
        out[name] = set(values)
    return out


def origins(urls):
    got = set()
    for u in urls:
        m = re.match(r"(https?://[^/\s]+)", u)
        if m:
            got.add(m.group(1))
    return got


meta_m = re.search(r'http-equiv="Content-Security-Policy"\s+content="([^"]+)"', HTML)
head_m = re.search(r'Content-Security-Policy\s*=\s*"([^"]+)"', TOML)


def _both_present():
    assert meta_m, "index.html has no Content-Security-Policy meta tag"
    assert head_m, "netlify.toml sets no Content-Security-Policy header"
check("the page and the deploy config both declare a CSP", _both_present)

meta = parse_csp(meta_m.group(1)) if meta_m else {}
head = parse_csp(head_m.group(1)) if head_m else {}

# Directives the header adds as hardening; the meta tag has no reason to repeat
# them because they cannot be relaxed by their absence.
HEADER_ONLY = {"object-src", "worker-src", "media-src"}


def _agree():
    shared = (set(meta) | set(head)) - HEADER_ONLY
    diffs = []
    for d in sorted(shared):
        a, b = meta.get(d, set()), head.get(d, set())
        if a != b:
            only_head = sorted(b - a)
            only_meta = sorted(a - b)
            bits = []
            if only_head:
                bits.append(f"header allows {only_head}")
            if only_meta:
                bits.append(f"meta allows {only_meta}")
            diffs.append(f"{d}: " + "; ".join(bits))
    assert not diffs, (
        "the two policies disagree, so the tighter one silently governs:\n        "
        + "\n        ".join(diffs)
    )
    return f"{len(shared)} directives identical in both"
check("the meta CSP and the header CSP say the same thing", _agree)


def _covers_usage():
    """Anything the page loads must be allowed, or it fails with no visible error."""
    checks = [
        ("script-src", origins(re.findall(r'<script[^>]+src="([^"]+)"', HTML))),
        # Only real stylesheets. A Google Fonts <link> pulls CSS from
        # fonts.googleapis.com (style-src) and the font files from
        # fonts.gstatic.com (font-src); lumping them together reports a
        # violation that does not exist.
        ("style-src", origins(
            re.findall(r'<link[^>]+rel="stylesheet"[^>]*href="([^"]+)"', HTML)
            + re.findall(r'<link[^>]+href="([^"]+)"[^>]*rel="stylesheet"', HTML))),
        ("font-src", origins(
            re.findall(r'<link[^>]+href="(https://fonts\.gstatic\.com[^"]*)"', HTML))),
        ("img-src", origins(re.findall(r'<img[^>]+src="([^"]+)"', HTML))),
    ]
    blocked = []
    for directive, used in checks:
        allowed = meta.get(directive, set()) | meta.get("default-src", set())
        for origin in used:
            if origin not in allowed:
                blocked.append(f"{directive}: {origin}")
    assert not blocked, "loaded but not allowed by the CSP: " + ", ".join(blocked)
    return "every subresource origin in the page is allowed"
check("the CSP allows everything the page actually loads", _covers_usage)


def _shared_bar():
    """The ImpactMojo bar is a copy, and the page depends on five things about it."""
    for ref in re.findall(r'(?:src|href)="(site-chrome/[^"]+)"', HTML):
        assert (ROOT / ref).is_file(), f"{ref} is linked and not in the repository"
    for ref in ("site-chrome/site-chrome.js", "site-chrome/site-chrome.css", "site-chrome/data-site.css"):
        assert f'"{ref}"' in HTML, f"the page does not load {ref}"
    slot = re.search(r'<div class="im-bar-slot" data-im-bar data-theme-key="([^"]+)"><a href="https://www\.impactmojo\.in/">', HTML)
    assert slot, "the slot for the bar, with its plain link home, is missing"
    assert f"localStorage.getItem('{slot.group(1)}')" in HTML.split("</head>")[0], (
        "the head script and the bar read different theme keys, so a chosen theme is lost on reload")
    assert "addEventListener('im:theme'" in HTML, "nothing redraws the charts when the bar changes the theme"
    assert "iconify" not in HTML.lower() and "fonts.googleapis.com" not in HTML, (
        "fonts and icons are served from this site; the policy no longer allows their old hosts")
    return "copied files present, one theme key"
check("the shared bar is wired", _shared_bar)


def _site_icon():
    """Every subdomain site shows the ImpactMojo mark, served from this site."""
    for page in sorted(ROOT.glob("*.html")):
        icons = re.findall(r'<link rel="(icon|apple-touch-icon)"[^>]*href="([^"]+)"', page.read_text(encoding="utf-8"))
        assert icons == [("icon", "site-chrome/favicon.png"), ("apple-touch-icon", "site-chrome/logo.png")], (
            f"{page.name}: icons are {icons}")
    for ref in ("favicon.png", "logo.png"):
        assert (ROOT / "site-chrome" / ref).is_file(), f"site-chrome/{ref} is not here"
    return "the ImpactMojo mark"
check("the site icon is the shared one", _site_icon)


def _analytics_consent():
    """Google Analytics loads only after the reader accepts. A tag put back in a
    page would load it for everybody, and nothing on the page would show it."""
    asked = 0
    for page in sorted(ROOT.glob("*.html")):
        text = page.read_text(encoding="utf-8")
        name = page.relative_to(ROOT)
        assert not re.search(r'<script[^>]+src="https://www\.googletagmanager\.com', text), (
            f"{name}: loads Google Analytics before the reader is asked")
        if "gtag('config'" not in text:
            continue
        asked += 1
        assert re.search(r'<script src="[^"]*site-chrome/ga-load\.js" defer>', text), f"{name}: does not load ga-load.js"
        head = text.split("gtag('config'")[0]
        assert "gtag('consent','default'" in head, f"{name}: no consent default before gtag('config')"
    loader = (ROOT / "site-chrome/ga-load.js").read_text(encoding="utf-8")
    assert "if (granted()) window.imLoadGA();" in loader, "ga-load.js no longer waits for the reader"
    bar = (ROOT / "site-chrome/site-chrome.js").read_text(encoding="utf-8")
    assert "if (GUEST) { if (HAS_GA) injectConsent(); return; }" in bar, "the bar no longer asks the reader"
    assert asked, "no page has analytics, so this check looks at nothing"
    return f"{asked} page(s) ask first"
check("analytics waits for consent", _analytics_consent)


def _no_hardcoded_latest_year():
    """A pinned year makes the page quietly stale a year after it is written."""
    pinned = re.findall(r"(?:LATEST|YEAR_MAX|CURRENT_YEAR)\s*=\s*(20\d\d)", HTML)
    assert not pinned, (
        f"a year is hardcoded ({', '.join(pinned)}). The page will show stale data "
        f"from the next release onwards without anything failing."
    )
    if "new Date().getFullYear()" in HTML:
        return "the latest year is derived from the clock, not pinned"
check("no hardcoded 'latest year'", _no_hardcoded_latest_year)


def _page_basics():
    assert re.search(r"<html[^>]+lang=", HTML), "no lang attribute on <html>"
    assert re.search(r'<meta[^>]+name=["\']?viewport', HTML, re.I), (
        "no viewport meta; a phone lays the page out at desktop width")
    assert re.search(r"<title>[^<]+</title>", HTML), "no title"
    m = re.search(r"<title>([^<]+)</title>", HTML)
    return m.group(1)[:48]
check("page basics", _page_basics)


def _inline_handlers_are_permitted():
    """Inline handlers are fine here, and only here, because script-src carries
    'unsafe-inline'. If that is ever tightened to a nonce or hash, every one of
    them stops firing with no error on the page."""
    found = re.findall(r"\son(?:click|change|load|submit|error)\s*=", HTML)
    if not found:
        return "none used"
    allowed = "'unsafe-inline'" in meta.get("script-src", set())
    assert allowed, (
        f"{len(found)} inline event handlers, but script-src no longer allows "
        f"'unsafe-inline', so none of them fire. Move them to addEventListener.")
    return f"{len(found)} used, and script-src still allows 'unsafe-inline'"
check("inline handlers match what the CSP permits", _inline_handlers_are_permitted)


# Claims this page once made that no figure on it supports.
BANNED = ["driven by", "OECD", "Power dominates", "satellite-verified", "NTPC", "Methane matters", "facility-level"]

SCRIPT = re.findall(r"<script>(.*?)</script>", HTML, re.S)[-1]
# What a reader can meet: the markup without styles and comments, and the script
# without its comments.
READER = re.sub(r"<!--.*?-->|<style>.*?</style>", " ", HTML, flags=re.S)
READER = re.sub(r"/\*.*?\*/|(?m:^\s*//.*$)|(?<=[;,{ ]) // .*", " ", READER)


def _pinned_libraries():
    """An exact version and a hash, so a changed file on the CDN does not run."""
    tags = re.findall(r'<script[^>]+src="https://cdn\.jsdelivr\.net/[^>]*>', HTML)
    assert len(tags) == 1, f"expected the chart library from jsDelivr, found {len(tags)}"
    for t in tags:
        assert re.search(r"@\d+\.\d+\.\d+/", t), f"no exact version: {t}"
        assert re.search(r'integrity="sha384-[A-Za-z0-9+/]{64}"', t), f"no integrity hash: {t}"
        assert 'crossorigin="anonymous"' in t, f"integrity needs crossorigin: {t}"
    loader = (ROOT / "site-chrome/ga-load.js").read_text(encoding="utf-8")
    extra = [o for o in meta.get("script-src", set()) if o.startswith("https:")
             and not re.search(r'<script[^>]+src="' + re.escape(o), HTML)
             and f"s.src = '{o}/" not in loader]
    assert not extra, f"script-src allows origins no script comes from: {extra}"
    return "1 pinned with integrity"
check("the chart library is pinned and hashed", _pinned_libraries)


def _sharing():
    url = re.search(r'<link rel="canonical" href="(https://[^"]+/)"', HTML)
    assert url, "no canonical address"
    for p in ("og:url", "og:title", "og:description", "og:image:alt"):
        assert re.search(rf'<meta property="{p}" content="[^"]+"', HTML), f"no {p}"
    assert f'<meta property="og:url" content="{url.group(1)}">' in HTML, "og:url differs from the canonical address"
    img = re.search(r'<meta property="og:image" content="' + re.escape(url.group(1)) + r'([^"]+)"', HTML)
    assert img, "og:image is missing or on another address"
    data = (ROOT / img.group(1)).read_bytes() if (ROOT / img.group(1)).exists() else b""
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{img.group(1)} is not a PNG in this repository"
    size = tuple(int.from_bytes(data[i:i + 4], "big") for i in (16, 20))
    assert size == (1200, 630), f"share image is {size}, and the tags say 1200x630"
    assert len(data) < 300_000, "share image is over 300 KB, which WhatsApp drops"
    return f"{img.group(1)} {size[0]}x{size[1]}, {len(data) // 1024} KB"
check("canonical address and share image", _sharing)


def _prose():
    bad = [c for c in "\u2014\u2013" if c in READER]
    assert not bad, "a dash in text a reader sees; write the sentence without it"
    for phrase in BANNED:
        assert phrase.lower() not in READER.lower(), f"wording the figures do not support: {phrase!r}"
    return f"{len(BANNED)} phrases"
check("no dashes and no unsupported wording", _prose)


def _charts():
    """Every card has a drawing call, a text alternative and both buttons."""
    ids = re.findall(r'data-chart="(\w+)"', HTML)
    wraps = re.findall(r'<div class="chart-wrap[^"]*" data-alt="[^"]{20,}"></div>', HTML)
    assert ids and len(ids) == len(set(ids)) == len(wraps), f"{len(ids)} charts, {len(wraps)} text alternatives"
    undrawn = [i for i in ids if f"'{i}'" not in SCRIPT]
    assert not undrawn, f"nothing draws {undrawn}"
    assert HTML.count('class="dl-csv" type="button"') == HTML.count('class="dl-png" type="button"') == len(ids), "a download button is missing"
    for part in ("renderTable(id, d)", "id=\"dataLine\"", "retrieved on"):
        assert part in HTML, f"missing: {part}"
    # An undefined tick callback makes a category axis print 0, 1, 2.
    assert not re.search(r"ticks:\s*\{[^}]*callback:\s*opts", SCRIPT), "set a tick callback only when there is one"
    return f"{len(ids)} charts"
check("every chart has a drawing, a table and a text alternative", _charts)


def _private_notes_closed():
    for path in ("/CLAUDE.md", "/claude.md"):
        rule = re.search(r'\[\[redirects\]\]\s+from = "' + re.escape(path) + r'"\s+to = "[^"]+"\s+status = 404\s+force = true', TOML)
        assert rule, f"netlify.toml does not answer 404 on {path}, so the maintainer notes are public"
check("maintainer notes are not served", _private_notes_closed)


def _api():
    assert "https://api.climatetrace.org/v7'" in SCRIPT, "the plants, months and sectors come from v7"
    # v6 /assets ignores the year asked for: it gave 2024 plants for 2025.
    assert "/assets" not in SCRIPT, "v6 /assets ignores the year; use v7 /sources"
    assert "a.year === year" in SCRIPT, "a plant must be for the year on its label"
    assert SCRIPT.count("sectors=all_no_forest") == 1, "country totals leave out forestry, so the sectors must too"
    return "v7 for plants, months and sectors"
check("Climate TRACE requests", _api)


def _latest_year_is_complete():
    """On 1 January the year just ended has about ten months of figures."""
    assert "d.count === 12" in SCRIPT, "the latest year must have twelve months"
    assert not re.search(r"LATEST\s*=\s*new Date\(\)", SCRIPT), "the calendar alone cannot say which year is complete"
    assert "function zero()" not in SCRIPT and "missing: true" in SCRIPT, "a year that did not arrive is missing, never zero"
check("the latest year is a complete one", _latest_year_is_complete)


def _sector_and_gas_names():
    names = re.search(r"const SECTORS = \{(.*?)\};", SCRIPT, re.S).group(1)
    assert len(re.findall(r"'[a-z-]+': '", names)) == 9, "Climate TRACE has nine sectors without forestry and land use"
    assert "'fluorinated-gases'" in SCRIPT, "fluorinated gases must not be counted as methane"
    assert "Totals leave out forestry and land use" in SCRIPT, "the page must say what the totals leave out"
check("sectors and gases", _sector_and_gas_names)


print()
if failures:
    print(f"FAIL - {len(failures)} check(s) failed")
    sys.exit(1)
print("PASS - all checks passed")
