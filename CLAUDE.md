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

## Libraries

Chart.js and iconify-icon come from jsDelivr at an exact version with an
`integrity` hash. To move a version, take the hash from the file itself
(`openssl dgst -sha384 -binary FILE | openssl base64 -A`, on the copy in the npm
package) and change the address and the hash together. A wrong hash stops the
script, and the charts give way to their tables. The Iconify hosts belong in
`connect-src` only, because the page fetches icon data from them and loads no
script from them.

Give Chart.js a tick `callback` only when there is one. `callback: undefined`
replaces the default, and a category axis then prints 0, 1, 2 in place of its
names. No error is raised; it was found in a screenshot.

## Watch out for

- **A CSP that is too tight fails silently.** The script does not load, the
  chart does not draw, and only the browser console says why. If you add a CDN,
  add it to **both** policies, and remember that `<iconify-icon>` fetches its
  icon data at runtime from `api.iconify.design`, with `api.simplesvg.com` and
  `api.unisvg.com` as fallbacks, so those belong in `connect-src` rather than
  `script-src`.
- **Inline event handlers work here only because `script-src` carries
  `'unsafe-inline'`.** Tighten that to a nonce or a hash and every one of them
  stops firing with nothing on the page to show it. A check pairs the two.
- **Google Fonts spans two directives.** The stylesheet comes from
  `fonts.googleapis.com` under `style-src`, the font files from
  `fonts.gstatic.com` under `font-src`. Putting both in one is a common way to
  end up with a page in a fallback typeface.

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
