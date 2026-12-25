# India Climate Emissions

Shared engineering standard: @.claude/engineering-standards.md. It applies to all work in this repository. This file adds what is specific to the project, and wins where the two disagree.

Emissions by sector and subsector for India, drawn live from the Climate TRACE API. Single page, no build step, deployed on Netlify.

## Commands

```bash
python3 scripts/check.py        # static checks, run by CI
python3 -m http.server 8000     # then open http://localhost:8000
```

Note that a local server does **not** send the `netlify.toml` headers, so the
Content-Security-Policy you see locally is only the `<meta http-equiv>` one.

## The CSP is declared twice, and that is the thing to get right

`index.html` carries a `<meta http-equiv="Content-Security-Policy">` and
`netlify.toml` sets the same header. A browser enforces the **intersection**, so
whichever is tighter governs and the looser one is invisible.

They had drifted. The header was carried over verbatim when this site was split
out of the Experiments repository, which hosts many tools, so it allowed ten
origins this site never touches: unpkg, cdnjs, openlibrary.org, the three
open-meteo endpoints, api.dhsprogram.com, tessdata.projectnaptha.com,
basemaps.cartocdn.com and licensebuttons.net.

Nothing broke, and nothing would have. The meta policy was a strict subset of
the header for every directive, so the intersection already equalled the meta
policy. The hazard ran the other way: delete the meta tag believing the header
covered it, and the policy silently widens by ten origins.

The header is now the meta policy verbatim, plus `object-src`, `worker-src` and
`media-src`, which a meta tag has no reason to carry. `scripts/check.py` fails
if the two drift apart again.

## The top bar and the look come from ImpactMojo

Since 25 December 2026 the page opens with the ImpactMojo top bar. It fills
`<div class="im-bar-slot" data-im-bar data-theme-key="ct.theme">`; without
JavaScript the slot shows one link to impactmojo.in. `site-chrome/` is a copy.
Edit the originals in the ImpactMojo repository, run
`python3 scripts/sync-guest-chrome.py` there, and commit the result here.

- The bar owns the theme and the reading font. It keeps `light`, `dark` or
  `system` under `ct.theme`, sets `data-theme` on `<html>` and sends `im:theme`.
  A script in `<head>` that sets the theme before first paint must treat
  `system` as no choice.
- Google Analytics loads only after the reader presses Accept on the notice the
  bar shows (`site-chrome/ga-load.js`). The choice is kept in `im-analytics-consent`, and
  "Cookie settings" in the bar's Aa panel asks again. A page with analytics needs
  `ga-load.js` and the consent default before `gtag('config')`. Never put a
  googletagmanager tag in a page. `scripts/check.py` checks this.
- Log in always looks signed out here, because the session belongs to
  www.impactmojo.in.
- `data-site.css` is the page's design, shared by Climate Emissions, Development
  Indicators and SDG Progress: Source Serif 4 and Inter, a ruled page, light and
  dark tokens. Put a rule in `index.html` only when it belongs to this page.
- `data-forms.js` draws the forms that replaced long bar charts, at the owner's
  request (25 December 2026: no endless bar charts). They are drawn on canvas,
  redraw on `im:theme`, and each keeps its data table, CSV and PNG. Do not bring
  the bar lists back.
- `india-outline.js` is DataMeet's state map (CC BY 4.0), simplified. Keep the
  credit on the page.
- The site icon is ImpactMojo's and comes from the same script. `_site_icon` in
  `scripts/check.py` fails if a page stops naming it.
- `_shared_bar` in `scripts/check.py` fails if the slot, a file or the theme key
  goes missing. It was fault-injected.

## Libraries

Chart.js comes from jsDelivr at an exact version with an
`integrity` hash. To move a version, take the hash from the file itself
(`openssl dgst -sha384 -binary FILE | openssl base64 -A`, on the copy in the npm
package) and change the address and the hash together. A wrong hash stops the
script, and the charts give way to their tables.

Give Chart.js a tick `callback` only when there is one. `callback: undefined`
replaces the default, and a category axis then prints 0, 1, 2 in place of its
names. No error is raised; it was found in a screenshot.

## Watch out for

- **A CSP that is too tight fails silently.** The script does not load, the
  chart does not draw, and only the browser console says why. If you add a CDN,
  add it to **both** policies.
- **Inline event handlers work here only because `script-src` carries
  `'unsafe-inline'`.** Tighten that to a nonce or a hash and every one of them
  stops firing with nothing on the page to show it. A check pairs the two.
- **Fonts and icons are served from this site** since 25 December 2026, so
  `font-src` is `'self'` and Google Fonts and Iconify are out of both policies.

## Data

The page reads two versions of the API, both checked on 24 December 2026
(release 5.13.0, dated 24 November 2026):

| what | from |
|---|---|
| country and world totals by gas, and the rank | v6 `/country/emissions` |
| months and sectors | v7 `/sources/emissions` |
| the largest plants | v7 `/sources` |

v7 is the documented version. v6 still answers and gives the world total and rank
in one call, which v7 does not. The two agree: for India the v6 total equals the
v7 total without forestry and land use, for 2024, 2025 and 2026. That is why the
sector request asks for `all_no_forest`. v7 allows requests from any origin.

- **v6 `/assets` ignores the year asked for.** It gave plant figures for 2024
  under a 2025 heading (Vindhyachal 36.2 million tonnes; its 2025 figure is 33.4).
  Do not go back to it.
- **The latest year is the last one with twelve months of data.** The year before
  the current one has about ten months of figures on 1 January, so the calendar
  alone would show a false fall. If v7 does not answer, the page waits until
  April before it moves to the new year.
- **A year that did not arrive is missing.** It is never drawn as zero.
- **The gas chart must add to the total.** Nitrous oxide is converted at 273
  (AR6, 100 years), fluorinated gases come from the sector figures, and methane is
  what remains. Until 24 December 2026 the remainder was all called methane.
- **Say "estimate".** Climate TRACE models many sources, so the page no longer
  says "satellite-verified" or "facility-level" of the whole dataset.
- **Months of the current year are compared with the same months of the year
  before.** Both change when Climate TRACE publishes a release.

The page derives its most recent year from the clock rather than pinning one, so
it advances on its own. A check fails if a literal year is introduced, because
that is how a live explorer becomes quietly stale a year later without anything
erroring.

## Testing

`.github/workflows/ci.yml` runs `scripts/check.py` on every push and pull
request. Before 2026-09-22 there was no CI in this repository at all.

On 24 December 2026 checks were added for the pinned libraries, the canonical
address and share image, dashes and unsupported wording, the text alternative and
downloads of every chart, the closed maintainer notes, and the API
versions, the complete-year rule and the sector and gas names.
Each was fault-injected, 18 faults in all, and each fault failed. The check for a
pinned year used to pass as soon as the page called `getFullYear()` anywhere; it
now looks for a pinned year first.

The checks need no network and cannot see what an API answers. After changing the
page, open it in a browser at 390x844 and 1280x900 in both themes, and also with
the API blocked and with the CDN blocked.

## One row, one footer and full width across the ImpactMojo sites (25 December 2026)

The ten sites listed on impactmojo.in/live-projects.html share the ImpactMojo
bar, the row under it (mark, name, this site's pages) and the footer, at the
owner's request. The row and footer rules are `.sr-row` and `.sr-foot`, from
`css/site-row.css` in the ImpactMojo repository, which `sync-guest-chrome.py`
adds to the end of the copied `site-chrome.css`. Change them there.
- `.sr-nav` holds links to the page's own sections, so a renamed section id breaks one.
- Everything runs the width of the window with `--im-edge` at each side, so the
  bar, the row, the page and the footer line up. Do not bring back a centred
  container. Introductions and notes stop at 72rem.
- The device, light and dark buttons are always visible in the bar, except
  under 380px where one button steps through them. The bar's menu folds at 1220px.
- The list of sister sites in the footer is filled by the bar's script into
  `[data-im-family]`; without JavaScript it is one link to the list.
