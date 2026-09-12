# Operator guide

## Grant and scope

Set the exact origins you control. Include explicit ports for nonstandard services. The following example assumes a site you operate on loopback port 8000. Set the start and end times for your actual window.

```json
{
  "version": 1,
  "origins": ["http://127.0.0.1:8000"],
  "seeds": ["http://127.0.0.1:8000/"],
  "start": "2026-12-26T00:00:00Z",
  "end": "2026-12-27T00:00:00Z",
  "exclude": ["http://127.0.0.1:8000/admin/"],
  "requests": 100,
  "bytes_per_origin": 8000000,
  "duration": 90,
  "delay_ms": 250,
  "retries": 1,
  "render": true,
  "max_render": 20,
  "max_depth": 8
}
```

Save this as `scope.json`. Run `uv run canopy audit scope.json --authorized --out runs/before.json`. The flag confirms permission. Each exclusion is a normalized URL prefix. Explicit exclusions override robots allowances. A cross-origin redirect needs a separate origin grant and a fresh robots decision. Robots and sitemap redirects are limited to the starting origin.

For shared hosting, set `include` to a list of approved directory prefixes ending in a slash. For example, `["https://aneesh495.github.io/voxel/"]` limits the grant to the project directory plus the origin's robots file. The crawler blocks sibling paths and the root sitemap. A 429 response or 503 with Retry-After pauses that origin for the rest of the run.

## Limits and recovery

The example shows default budgets except that rendering defaults to false. The scanner admits up to 16 origins and 16 seeds. The combined request ceiling is 12,000 and the combined response body ceiling is 128 MB. Each origin allows 1 to 10,000 attempts and 512,000 to 64,000,000 body bytes. Duration is 1 to 1,800 seconds. The interval between requests is 0 to 60,000 ms. The retry count is 0 to 3. Page depth is 0 to 32 and the render budget is 1 to 200.

Request accounting covers HTTP response bodies. Headers, transport overhead and browser memory are outside that meter. Each body has a 1 MiB cap. Robots files have a 500 KiB parser cap. A partially read body is discarded. The scheduler checks its window before each attempt. DNS, an active socket read, analysis and browser shutdown can extend wall time. The default socket timeout is at most five seconds. The crawler is sequential. Use an isolated environment for JavaScript from untrusted pages.

An audit can include incomplete observations. Inspect the trace for request, byte, depth and time limits. The `dropped` count includes scheduling denials. A nonzero value signals restricted coverage. A render failure excludes the affected route from eligibility. Missing resources or unfinished scripts can leave a partial DOM. The browser replays up to 16 statically referenced scripts and 16 stylesheets, blocks service workers and network requests, scrolls once and waits 180 ms. Its layout shift is a local sample. Resource limits and incomplete renders can change the graph.

A failed or cancelled run can be retried into a fresh path. Output publication uses an exclusive hard link after a flushed temporary file. Existing files produce `output-exists`. A partially completed campaign directory can retain evidence. Preserve it and restart in a new directory. The cache lives in memory for a single session or explicitly shared Python runs. Every run revalidates robots.

## Read the contract

- `snapshot` carries the grant, limits, timestamps, robots lines and rule hashes, sitemap observations, trace events and per-origin meters. Request attempts and denials have distinct actions. Trace IDs are zero-based.
- `pages` maps public URL identities to HTTP status, redirect target and static or rendered observations. Query keys and values are replaced by a digest. Common credential-bearing paths are masked. Inspect real reports before sharing because arbitrary path names can contain sensitive data.
- `report.routes` includes shortest depth, inbound degree, immediate dominator, link mass and eligibility reasons. Navigation follows observed links and redirects. Sitemap membership alone does not establish reachability. Reachable HTML with status 200, no noindex, no competing canonical and no render failure qualifies.
- `report.issues` contains the action, affected URLs, trace IDs and priority. Priority is the rule weight times 100 plus rounded total link mass times 100. Link mass uses 32 iterations with a 0.85 damping factor and uniform dangling redistribution. Accessibility and JSON-LD checks are targeted heuristics.
- Canonical clusters are connected components of declared canonical edges. Conflicting destinations, duplicate body text and loop membership have distinct checks. Freshness compares the sitemap day to the response Last-Modified day.

## Review edits and re-crawl

Provide a list of typed edits against known URLs. For example, save the following as `edits.json` for an existing page with a competing canonical.

```json
[{"url":"http://127.0.0.1:8000/guide","op":"canonical","value":"http://127.0.0.1:8000/guide"}]
```

```sh
uv run canopy simulate runs/before.json edits.json --out runs/plan.json
uv run canopy verify runs/plan.json --baseline runs/before.json
uv run canopy audit scope.json --authorized --out runs/after.json
uv run canopy compare runs/before.json runs/after.json --out runs/delta.json --min-eligible 4
```

Apply reviewed changes to the owned deployment between the two audits. Set the threshold to your own baseline. Other operations are `link`, `redirect`, `noindex` with a Boolean value, and `remove-sitemap` with null. The simulator requires an audit less than seven days old. The compare command requires matching origins, seeds and limits. Use the comparison exit status in an authorized repository after producing both snapshots. An eligibility regression exits with status 2 and keeps the delta.

Preview a sitemap removal with `uv run canopy sitemap-patch runs/before.json http://127.0.0.1:8000/sitemap.xml sitemap.xml http://127.0.0.1:8000/retired --out runs/patch.json`. Supply a local copy with the same byte hash as the captured URL set. Review the unified diff before applying any change. XML serialization may alter formatting.

## Authorize exposure data

For an offline import, save a version 1 object with `start`, `end`, a `deployments` date-to-version map and `rows` in Search Analytics format. An example row is `{"keys":["2026-11-01"],"clicks":0,"impressions":12}`. A missing row or missing metric remains null.

```sh
uv run canopy import authorized.json --authorized --out runs/exposure.json
uv run canopy report runs/after.json --exposure runs/exposure.json --out runs/after.html
```

For a live query, supply an authorized read-only access token through the `CANOPY_ACCESS_TOKEN` environment variable. Run `uv run canopy console sc-domain:example.org 2026-11-01 2026-11-30 --authorized --out runs/live.json` with your verified property. The CLI checks the exact property permission before requesting finalized daily rows. An optional deployments file maps Pacific dates to release names. The interval is inclusive and limited to 541 days. For at least eight observations per weekday, the export includes historical click medians and quartiles. Missing metrics and incomplete coverage limit interpretation.
