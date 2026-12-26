# Source walkthroughs

## 1. Follow a denied redirect

Start with [the policy workload](../canopy/campaign.py). The server responds to /away with a redirect to a different origin. [Crawl.visit](../canopy/crawl.py) records the destination. [Frontier.offer](../canopy/frontier.py) rejects it and [Session.deny](../canopy/session.py) records the reason. The independent log comparison checks the absence of any outbound request. Inspect `workload[0].audit.snapshot.trace` in the evidence.

## 2. Find a client-only route

The [site](../canopy/site.py) returns a script reference from its homepage. [Extraction](../canopy/extract.py) collects the script URL. [Renderer.capture](../canopy/render.py) requests it through the policy session, then replays its bytes. A new anchor appears in the DOM. [Analysis](../canopy/analysis.py) flags the navigation difference and cites both the document and script. Open the Render links finding in the report to see the evidence.

## 3. Review a predicted fix

[Demo](../canopy/demo.py) edits the redirect metadata and starts another audit. [Prediction](../canopy/change.py) changes a copy of the previous graph while [dominance](../canopy/graph.py) recalculates which routes depend on the redirect. [Verification](../canopy/verify.py) independently computes the reachable set and checks the changed response count. The Changes view shows the actual result next to the prediction.

## 4. Follow a missing observation

[Query](../canopy/exposure.py) checks the property association before it asks for final daily observations. The response goes through the same normalization as an authorized file import. [The campaign](../canopy/campaign.py) simulates a zero on the first day and an absent second day. [The dashboard](../canopy/web/report.js) leaves a gap in the impressions chart and displays Missing in the table. The report labels this fixture synthetic.
