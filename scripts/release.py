"""Stage a hosted prerelease only after the captured revision passes verification."""

import sys
from pathlib import Path
from shutil import copyfile
from canopy.records import read, save
from canopy.acceptance import verify_campaign
from canopy.dashboard import html
from owned import stage as stage_owned


def stage(directory, revision):
    evidence = read(directory / "evidence.json")
    summary = verify_campaign(evidence, revision)
    if (directory / "report.html").read_bytes() != html(evidence["demo"], evidence["exposure"]):
        raise SystemExit("report mismatch")
    stage_owned(directory)
    save(directory / "changes.json", evidence["demo"]["transitions"])
    copyfile("RELEASE.md", directory / "RELEASE.md")
    with (directory / "RELEASE.md").open("a") as notes:
        notes.write(f"\n## Captured run\n\nSource commit `{revision}`.\n\n")
        notes.write(f"HTTP attempts on the two policy runs were {summary['requests']}.\n\n")
        notes.write(f"Reachable eligible pages by deployment were {summary['eligible']}.\n\n")
        notes.write(f"Rejected semantic controls include {', '.join(summary['controls'])}.\n")


if __name__ == "__main__":
    stage(Path(sys.argv[1]), sys.argv[2])
