# Architecture decisions

Each decision applies to this preview. The linked implementation is the executable reference. The editable and rendered diagrams live in [diagrams](diagrams/).

## 01. Exact origin grants

A host suffix would let an unrelated service inherit permission. [Policy](../canopy/policy.py) requires an explicit scheme, host and port for every origin. The cost is a separate grant for a legitimate subdomain. The cross-host redirect in the campaign must produce a denial with no corresponding server request.

## 02. Keep route identity separate from export identity

Dropping all queries would merge distinct routes. [URL handling](../canopy/urls.py) canonicalizes octets, omits fragments and hashes the complete query for export. Known credential paths are masked. This preserves equality and prevents replaying a sensitive query from a report. Hashes can reveal low-entropy values through guessing, so treat real reports as private.

## 03. Refresh robots per run

Reusing a cached allow decision could authorize a path after a rule change. [Session](../canopy/session.py) rechecks robots before any page or map, merges matching product groups and records the winning line. Only a 404 or 410 permits the absent-file fallback. Server errors and ambiguous access fail closed. The second workload changes the winning group while retaining validators.

## 04. Make each attempt visible

An automatic redirect client would hide the intermediate request. [HTTP](../canopy/http.py) performs one GET and [budget](../canopy/budget.py) charges each retry and redirect separately. The cost is an explicit scheduler for each resource class. The fixture server log must match the ordered send events exactly.

## 05. Separate discovery and navigation

Sitemap links are candidates for fetching. Treating them as inbound links could hide orphans. [Discovery](../canopy/discovery.py) queues listed routes while [navigation](../canopy/graph.py) uses links and redirects. The baseline must find the leaf in the sitemap while leaving it unreachable.

## 06. Use a bounded frontier

A global FIFO lets one large origin dominate. [Frontier](../canopy/frontier.py) rotates pending origins, deduplicates on admission and uses a FIFO per origin. Depth measures first discovery and can differ from computed graph distance. Sitemap loading occurs before the page frontier, so origin fairness applies to page scheduling.

## 07. Replay captured scripts

A live browser would introduce requests outside the crawl trace. [Renderer](../canopy/render.py) serves captured bytes to a fresh context, denies unknown resources and counts failures. Applications that need an API can render partially. The isolated fetch test checks that an external resource produces a block without entering the HTTP transport.

## 08. Preserve directive layers

A rendered snapshot can inject a canonical or change a robots tag. [Extraction](../canopy/extract.py) retains header and HTML directives separately and exposes the effective combination. [Analysis](../canopy/analysis.py) records differences for review. A noindex flag wins over an index flag in the lab policy. The eligibility test checks the actual set.

## 09. Use graph measurements with explicit meaning

Raw inbound counts miss dependency bottlenecks. [Graph](../canopy/graph.py) computes immediate dominators and a damped walk. It includes known unreachable and denied nodes in the distribution, so mass is a measure of this captured network. Seeded tests check dominance by deleting each vertex and compare scores against a dense transition matrix.

## 10. Model edits before re-crawling

A successful simulation can miss a previously unknown destination. [Change](../canopy/change.py) copies a verified snapshot and restricts edits to known nodes. [Demo](../canopy/demo.py) deploys actual metadata changes to a loopback server and re-crawls. The report distinguishes changed responses, added routes and predicted eligibility.

## 11. Preserve observed intervals

Aggregating sparse daily data with zeros would fabricate traffic. [Exposure](../canopy/exposure.py) checks the property association before querying finalized dates. Missing measurements remain null. Weekday quartiles require eight observations per weekday. This describes historical variation and cannot identify the effect of a release.

## 12. Verify evidence beyond file hashes

A rewritten report can have a valid checksum. [Verification](../canopy/verify.py) rebuilds findings, checks response associations and computes reachability by fixed-point closure. [Campaign](../canopy/campaign.py) checks a separate truth table and injects six rehashed faults. The published manifest anchors the exact files. A local hash alone cannot prove who produced a capture.
