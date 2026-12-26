# Owned-site captures

Two audits used the regular CLI on December 26, 2026. The release includes redacted captures, HTML dashboards and screenshots. Each captured record carries the tool revision used at capture time. The release job re-verifies the records offline. It does not make fresh requests to either live site.

## Voxel

The [Voxel Pages deployment](https://github.com/Aneesh495/voxel/deployments) was successful at [3ae6c54](https://github.com/Aneesh495/voxel/tree/3ae6c5447241a69ac28da971a04136b7ad49e94f). The grant allowed the project directory on the shared origin. Only the root robots path was exempt from that directory restriction.

The crawler initially stopped because Python lacked a trusted certificate chain. Native system trust resolved that failure. A later run added the stylesheet to the isolated replay, eliminating the earlier 94 px overflow measurement. The final audit used four requests, including the 404 robots response. The root sitemap and external documentation URL were denied. The document, script and CSS matched the independently calculated digests from the deployed revision. The Page workflow adds a synthetic-mode attribute to the HTML before publishing.

The captured static and rendered documents had different serialization hashes but the extracted links, headings and directives agreed. One input failed the label heuristic. This is a review finding, not an accessibility certification.

## Portfolio

The [portfolio repository](https://github.com/Aneesh495/portfolio) lists the audited domain. Its deployed homepage returned an empty application root in the static HTML. The browser revealed seven internal links, including the writing index and six essays. All eight routes qualified in the captured graph. The browser denied third-party resources. The capture measured 50 requests, 33 cache hits and no out-of-origin sends.

A first attempt exposed a verifier bug involving denied third-party resources. After the fix, a 30-request run reached five pages. The final grant raised the request ceiling to 60 and covered all eight. The released capture is the full run. Its layout observations are limited by blocked assets. No claims about the production deployment commit are inferred from the current repository head.

## Reproduce the check

Use the [release files](https://github.com/Aneesh495/index-canopy/releases) in an empty directory. From the matching Index Canopy checkout, run the following commands.

```sh
uv run --locked canopy verify /path/to/owned-site.json
uv run --locked canopy verify /path/to/portfolio.json
uv run --locked python scripts/owned.py runs/rechecked-sites
uv run --locked python scripts/verify_release.py /path/to/downloaded-assets "$(git rev-parse HEAD)"
```

The first two commands check the downloaded records. The third checks the source-controlled inputs against the frozen expected values and produces new offline reports. The last checks the full manifest, campaign, change list and three dashboards. To repeat the HTTP observations, use a fresh authorization window and the [operator guide](operator.md). Website updates can change the result.
