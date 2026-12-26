# Measurement and evidence

## G01. Two policy runs

The fixture schedules 3,000 numbered sitemap routes and four probes. The policy oracle classifies each path independently of the robots parser. An exact-agent group overrides the wildcard on the first run. The second run uses the wildcard and reverses which numbered routes can be fetched. The fixture returns one 503 per run, a cross-origin redirect and an unchanged ETag for reusable bodies.

The server records arrival order. The verifier compares the expected sequence, server log and sent events, then checks denied paths, winning rule lines, robots and sitemap input hashes, cache hits and per-origin counters. The first run uses a cold in-memory cache. The second shares the cache and receives fresh robots rules. Elapsed seconds include setup of the policy, HTTP requests, parsing and graph computation. They describe one ordered pair on the recorded runtime. There is no throughput comparison.

## G02 and G03. Render and replay

The loopback site has a server-rendered homepage with a script that adds a link to a client route. That route injects a canonical and throws a controlled error. A separate redirect loop prevents reaching the leaf. The guide declares two canonicals. The sitemap lists excluded routes and stale dates. A second cycle remains in all versions to exercise persistent findings.

| Deployment | Metadata change | Expected eligible routes |
| --- | --- | --- |
| v0 | Initial site | /, /spa |
| v1 | /bounce redirects to /leaf | /, /spa, /leaf |
| v2 | /guide keeps only its self-canonical | /, /spa, /leaf, /guide |

Each deployment uses a fresh crawl and browser context. The verifier compares the exact sets with this independent oracle. A response counts as changed if the status, redirect target or raw HTML hash changes on a URL observed in both runs. A removed URL is recorded separately. Browser timing and the ephemeral port can vary. The replay runs locally. The [owned-site checks](owned-sites.md) cover two actual sites in separate captures.

The graph tests use a fixed seed of 935 and sizes 1 through 24. A dense transition calculation checks link mass, closure checks reachability and vertex removal checks dominance. These are correctness tests on small graphs. They support no performance claim.

## G04. Observed exposure

The fixture uses a simulated permission response and two observed days across a four-day interval. One recorded zero, two absent days and missing position values remain distinct. The deployment marker changes on the third day. The daily chart marks gaps. The API path requires an associated property and access token. Live access is open.

## G05. Failure cases

Each negative control changes a record and recomputes its snapshot and report hashes. The verifier rejects an altered suggestion trace, a concealed denial, asserted index coverage, a mismatched HTML digest, a changed request total and an expired snapshot. Four additional controls alter the DOM difference, leak a query string, inject a contradictory directive and move a request out of scope. The fixture server log is a second witness for the actual policy runs. A fully fabricated record could imitate internal consistency. The release manifest and trusted source revision provide an external anchor.

## G06. Delivery

The hosted job checks a tagged commit, tests the normal CLI, captures the actual dashboard, installs the wheel outside the checkout and replays the evidence. The release contains the verified assets. Fixtures are original and distributed under the repository license. Review the release notes for outstanding coverage.
