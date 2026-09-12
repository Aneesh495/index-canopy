# Index Canopy

Index Canopy audits the routes a site exposes to crawlers. It shows how a redirect, a canonical tag or a client-side link changes the set of reachable pages that meet a defined eligibility policy. Use it on a site you own or have permission to audit.

[Release and evidence](https://github.com/Aneesh495/index-canopy/releases) · [Operator guide](docs/operator.md) · [Methods](docs/methods.md) · [Decisions](docs/decisions.md) · [Walkthroughs](docs/walkthroughs.md) · [Diagrams](docs/diagrams/)

## Observed sites

The [owned-site captures](docs/owned-sites.md) cover Voxel on GitHub Pages and the portfolio at aneeshkrishna.dev. The Voxel inputs matched their deployed source hashes. The portfolio exposed seven internal links after rendering. Both captures are distinct from the local demonstration.

## Try the local site

Use uv 0.12.17, Python 3.14.2 and Chromium. The lock file pins dependencies. On Linux, install browser system packages with `uv run playwright install-deps chromium` if needed.

```sh
git clone https://github.com/Aneesh495/index-canopy.git
cd index-canopy
make bootstrap
make test
make demo
uv run canopy verify runs/demo/demo.json
```

Open `runs/demo/report.html` in a browser. The demo starts a loopback server, deploys three versions and stops the server. Select a finding to see the underlying requests. Use Changes to compare the predicted graph with the fresh crawl. Choose a new output directory for another run with `make demo RUN=runs/second`.

The initial site has two reachable eligible pages. Repairing a redirect adds the leaf. Removing a conflicting canonical adds the guide. The independent check expects the exact sets at each step. The report records the remaining canonical loop and script error. Eligibility is a lab result. Search providers decide what to index and how to rank it.

## Audit a site

Write a version 1 configuration with a time window and exact origins. The [operator guide](docs/operator.md) provides a working configuration and examples for simulation, sitemap patch previews, authorized imports and deployment checks.

```sh
uv run canopy audit scope.json --authorized --out runs/before.json
uv run canopy verify runs/before.json --max-age 7
uv run canopy report runs/before.json --out runs/before.html
```

The CLI defaults to static HTML. Rendering replays captured HTML and same-origin scripts and stylesheets in a fresh browser context. Dynamic API calls and missing assets can cause partial observations. The report shows the blocked resource count and script errors.

## Check a release

```sh
make acceptance RUN=runs/acceptance
make verify RUN=runs/acceptance
```

The campaign includes a changing robots policy across 3,000 numbered routes, server-side request logs, a two-fix browser replay, synthetic daily exposure data and ten semantic mutations. See [methods](docs/methods.md) for the oracle, limits and unresolved coverage. The hosted preview includes the wheel, screenshots and an offline report.

![Architecture](docs/diagrams/01-overview.svg)

## References

- [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.html) defines group selection and rule matching.
- [Sitemaps protocol](https://www.sitemaps.org/protocol.html) defines the XML vocabulary and location rules.
- [Google Search Central](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) describes canonical signals.
- [Search Console site permissions](https://developers.google.com/webmaster-tools/v1/sites) and [Search Analytics](https://developers.google.com/webmaster-tools/v1/searchanalytics/query) describe property access and daily data limits.

The included fixtures are original. The code and fixtures use the [MIT license](LICENSE).
