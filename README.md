# India Climate Emissions

Live at **https://climatetrace.impactmojo.in/**

Greenhouse gas emissions of India from [Climate TRACE](https://climatetrace.org),
read live from its API when the page opens: the national total and trend, the
mix of gases, emissions by sector and by month, India beside other countries,
and the plants that emit the most. Climate TRACE publishes its data under
CC BY 4.0. Its figures are estimates, and it revises past years with each release.

## Stack

- HTML, CSS and JavaScript in one file, with no build step
- Chart.js 4.6.3 from jsDelivr, pinned and hashed
- The ImpactMojo top bar, design and fonts in `site-chrome/`, copied from the
  ImpactMojo repository

## Development

```bash
python3 -m http.server 8000     # then open http://localhost:8000
python3 scripts/check.py        # static checks, run by CI
```

`CLAUDE.md` describes which API version each figure comes from.
