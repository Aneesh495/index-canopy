"""Capture and verify a redistributable fixture campaign against exact source bytes."""

from importlib.resources import files
from pathlib import Path
from platform import python_version, system, machine
from importlib.metadata import version
from .campaign import workload, check_workload, negative_controls, console_fixture
from .demo import demo
from .dashboard import dashboard
from .verify import require, verify_demo
from .records import fingerprint, save, read
from .urls import digest


def source_files():
    root = Path(str(files("canopy")))
    return {
        p.relative_to(root).as_posix(): digest(p.read_bytes())
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.suffix in (".py", ".css", ".html", ".js")
    }


def capture(directory, revision):
    directory.mkdir(parents=True, exist_ok=False)
    evidence = {
        "version": 1,
        "revision": revision,
        "source": source_files(),
        "runtime": {
            "python": python_version(),
            "system": system(),
            "machine": machine(),
            "playwright": version("playwright"),
            "lxml": version("lxml"),
        },
        "workload": workload(),
        "demo": demo(),
        "exposure": console_fixture(),
    }
    evidence["negatives"] = negative_controls(evidence["demo"])
    evidence["hash"] = fingerprint(evidence)
    save(directory / "evidence.json", evidence)
    verify_campaign(read(directory / "evidence.json"), revision)
    dashboard(directory / "report.html", evidence["demo"], evidence["exposure"])
    return summary(evidence)


def verify_campaign(evidence, revision=None):
    require(evidence["version"] == 1 and evidence["source"] == source_files(), "source-mismatch")
    if revision:
        require(revision == evidence["revision"], "revision-mismatch")
    require(
        fingerprint({k: v for k, v in evidence.items() if k != "hash"}) == evidence["hash"],
        "campaign-hash",
    )
    check_workload(evidence["workload"])
    verify_demo(evidence["demo"])
    require(evidence["exposure"] == console_fixture(), "exposure-mismatch")
    require(evidence["negatives"] == negative_controls(evidence["demo"]), "negative-mismatch")
    return summary(evidence)


def summary(evidence):
    return {
        "revision": evidence["revision"],
        "eligible": [v["audit"]["report"]["eligible"] for v in evidence["demo"]["versions"]],
        "requests": [len(r["log"]) for r in evidence["workload"]],
        "controls": evidence["negatives"],
        "console": "synthetic",
        "site": "loopback",
    }
