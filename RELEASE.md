# Index Canopy 0.1.0 preview

Run a bounded audit on a site you own, inspect its navigation and metadata, then compare deployments. The attached report is a self-contained HTML file. The wheel includes the CLI and the dashboard. See the README for setup and the operator guide.

This preview uses a loopback site and a synthetic Search Console response. The crawler runs two different robots policies against 3,000 numbered URLs plus boundary cases. The replay changes one redirect and one canonical declaration in separate deployments. The eligibility result describes the lab graph.

## Open gates

Live Search Console permission and data access need an authorized property. External site validation needs an explicit target. Browser replay covers captured HTML and a limited set of scripts. No live search indexing or ranking results are claimed. The requested flagship production and history targets remain open.

## Files

- `report.html` opens offline. The Exposure tab contains synthetic data.
- `evidence.json` holds both policy runs, the three deployments and the independent checks.
- `changes.json` lists simulated edits and measured deltas.
- PNG files show the dashboard at desktop and mobile widths.
- `SHA256SUMS` covers every attached file except itself.
