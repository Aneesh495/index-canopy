# Index Canopy 0.1.0 preview

Run a bounded audit on a site you own, inspect its navigation and metadata, then compare deployments. The attached report is a self-contained HTML file. The wheel includes the CLI and the dashboard. See the README for setup and the operator guide.

This preview uses a loopback site and a synthetic Search Console response. The crawler runs two different robots policies against 3,000 numbered URLs plus boundary cases. The replay changes one redirect and one canonical declaration in separate deployments. The eligibility result describes the lab graph.

## Open gates

Live Search Console permission and data access need an authorized property. Browser replay covers captured HTML, same-origin scripts and stylesheets. The requested flagship production size remains open. The lab graph cannot determine live indexing or ranking.

## Files

- `report.html` opens offline. The Exposure tab contains synthetic data.
- `evidence.json` holds both policy runs, the three deployments and the independent checks.
- `changes.json` lists simulated edits and measured deltas.
- `owned-site.json` and `owned-site.html` include the real Voxel Pages audit and its deployed source hashes.
- `portfolio.json` and `portfolio.html` include a live capture of the eight portfolio routes. The homepage exposed seven internal links after rendering. The capture used 50 HTTP requests and 33 conditional cache hits. External assets remained blocked.
- PNG files show the dashboard at desktop and mobile widths.
- `SHA256SUMS` covers every attached file except itself.
