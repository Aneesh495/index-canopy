"""Recheck the downloaded release against the published revision and archived inputs."""

from pathlib import Path
import sys

from canopy.acceptance import verify_campaign
from canopy.dashboard import html
from canopy.records import read
from canopy.verify import require
from manifest import manifest
from owned import verify_portfolio, verify_voxel


def verify(directory, revision):
    require((directory / "SHA256SUMS").read_text() == manifest(directory), "manifest-mismatch")
    evidence = read(directory / "evidence.json")
    summary = verify_campaign(evidence, revision)
    require(read(directory / "changes.json") == evidence["demo"]["transitions"], "change-list")
    require(
        (directory / "report.html").read_bytes() == html(evidence["demo"], evidence["exposure"]),
        "dashboard-mismatch",
    )
    for name, source, checker in (
        ("owned-site", "voxel", verify_voxel),
        ("portfolio", "portfolio", verify_portfolio),
    ):
        archived = read("evidence/" + source + ".json")
        proof = read(directory / (name + ".json"))
        require(proof == checker(archived), "owned-evidence")
        require((directory / (name + ".html")).read_bytes() == html(archived), "owned-dashboard")
    print("Verified campaign, change list and both owned-site reports at", summary["revision"])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print("Usage: verify_release.py DIRECTORY REVISION")
        raise SystemExit(0)
    if len(sys.argv) != 3 or sys.argv[1].startswith("-"):
        raise SystemExit("Usage: verify_release.py DIRECTORY REVISION")
    verify(Path(sys.argv[1]), sys.argv[2])
