"""Independent checks against the successful Voxel Pages deployment, using redacted observations."""

import sys
from pathlib import Path
from canopy.records import read, fingerprint, save
from canopy.verify import verify_audit, require
from canopy.dashboard import dashboard

BASE = "https://aneesh495.github.io"
START = BASE + "/voxel/"
PUBLISHED = "3ae6c5447241a69ac28da971a04136b7ad49e94f"
SOURCE = "70f72e0e600cc21da032748203b9c213c1707845"
INPUTS = {
    START: "473d52bd71a9dc366af38f8b3521d022b0c20bc4cb915a33ce8c37d561b06e7b",
    START + "app.js": "83ebc320f6d96f59f418e6733d740753e1565956bc77fefb8950f24f14c18fbe",
    START + "styles.css": "a5c18e4a68ef96ec49a2a443c471a89ed5db686708844078a89fb5ccc823a880",
}


def verify_voxel(record):
    require(verify_audit(record) == {START}, "voxel-eligibility")
    raw = record["snapshot"]
    require(raw["origins"] == [BASE] and raw["inclusions"] == [START], "voxel-scope")
    sent = [e for e in raw["trace"] if e["action"] == "sent"]
    require([e["url"] for e in sent] == [BASE + "/robots.txt", *INPUTS], "voxel-requests")
    require([e["status"] for e in sent] == [404, 200, 200, 200], "voxel-status")
    require({e["url"]: e["sha256"] for e in sent[1:]} == INPUTS, "voxel-input")
    require(any(t.get("reason") == "path-scope" for t in raw["trace"]), "voxel-boundary")
    page = raw["pages"][START]
    require(
        page["experience"]["blocked_resources"] == 0 and page["experience"]["script_errors"] == 0,
        "voxel-render",
    )
    require(
        page["dom_diff"]
        == {"edges": {}, "fields": [], "changed_elements": 0, "changed_headings": 0},
        "voxel-difference",
    )
    require(page["static"]["dom_hash"] != page["rendered"]["dom_hash"], "voxel-snapshots")
    return {
        "repository": "Aneesh495/voxel",
        "deployment": PUBLISHED,
        "capture_source": SOURCE,
        "input_hashes": INPUTS,
        "capture_hash": fingerprint(record),
        "audit": record,
    }


def verify_portfolio(record):
    base = "https://aneeshkrishna.dev/"
    internal = {
        base + "writing/" + path
        for path in ("", "caissa/", "cathode/", "cinder/", "planck/", "splice/", "stratum/")
    }
    require(verify_audit(record) == internal | {base}, "portfolio-eligibility")
    raw = record["snapshot"]
    require(raw["seeds"] == [base] and raw["inclusions"] == [base], "portfolio-scope")
    require(all(url.startswith(base) for url in raw["pages"]), "portfolio-origin")
    home = raw["pages"][base]
    require("link" not in home["static"]["edges"], "portfolio-static")
    links = home["rendered"]["edges"]["link"]
    require(set(url for url in links if url.startswith(base)) == internal, "portfolio-render")
    require(all("rendered" in page for page in raw["pages"].values()), "portfolio-incomplete")
    require(
        any(e.get("reason") == "cross-origin-resource" for e in raw["trace"]), "portfolio-policy"
    )
    require(
        all(e["url"].startswith(base) for e in raw["trace"] if e["action"] == "sent"),
        "portfolio-outside-origin",
    )
    require(raw["budget"][base[:-1]]["requests"] == 50, "portfolio-count")
    return {
        "repository": "Aneesh495/portfolio",
        "capture_source": "4227c59c593cc1bd4c8fa2eab45aaca1dba8be9c",
        "capture_hash": fingerprint(record),
        "audit": record,
    }


def stage(directory):
    record = read("evidence/voxel.json")
    proof = verify_voxel(record)
    save(directory / "owned-site.json", proof)
    dashboard(directory / "owned-site.html", record)
    record = read("evidence/portfolio.json")
    save(directory / "portfolio.json", verify_portfolio(record))
    dashboard(directory / "portfolio.html", record)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print("Usage: owned.py DIRECTORY")
        raise SystemExit(0)
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        raise SystemExit("Usage: owned.py DIRECTORY")
    stage(Path(sys.argv[1]))
