"""The CLI and standalone report consume the same versioned records."""

import argparse
import json
import os
from pathlib import Path
from .acceptance import capture, verify_campaign
from .audit import audit
from .change import predict, replay, verify_plan
from .dashboard import dashboard
from .demo import demo
from .errors import AuditError
from .exposure import observe, query, verify_exposure
from .records import read, save, fingerprint
from .preview import sitemap_patch
from .verify import verify_audit, verify_demo, require


def arguments():
    cli = argparse.ArgumentParser(prog="canopy")
    commands = cli.add_subparsers(dest="command", required=True)
    for name in (
        "audit",
        "demo",
        "simulate",
        "sitemap-patch",
        "compare",
        "verify",
        "report",
        "acceptance",
        "console",
        "import",
    ):
        command = commands.add_parser(name)
        if name in ("audit", "console", "import"):
            command.add_argument("--authorized", action="store_true", required=True)
        if name in ("audit", "verify", "report", "simulate", "compare", "import", "sitemap-patch"):
            command.add_argument("input", type=Path)
        if name != "verify":
            command.add_argument("--out", type=Path, required=True)
        if name in ("verify", "acceptance"):
            command.add_argument("--revision")
        if name == "verify":
            command.add_argument("--max-age", type=int)
            command.add_argument("--baseline", type=Path)
        if name == "sitemap-patch":
            command.add_argument("source")
            command.add_argument("xml", type=Path)
            command.add_argument("remove", nargs="+")
        if name == "simulate":
            command.add_argument("changes", type=Path)
        if name == "compare":
            command.add_argument("after", type=Path)
            command.add_argument("--min-eligible", type=int)
        if name == "report":
            command.add_argument("--exposure", type=Path)
        if name == "console":
            command.add_argument("property")
            command.add_argument("start")
            command.add_argument("end")
            command.add_argument("--deployments", type=Path)
    return cli.parse_args()


def load_record(path, max_age=None, revision=None):
    record = read(path)
    if "capture_hash" in record:
        require(fingerprint(record["audit"]) == record["capture_hash"], "capture-mismatch")
        record = record["audit"]
    if "workload" in record:
        verify_campaign(record, revision)
        record = record["demo"]
    elif revision:
        raise AuditError("revision-unavailable")
    if record.get("kind") == "fixture":
        verify_demo(record)
        for item in record["versions"]:
            verify_audit(item["audit"], max_age)
    else:
        verify_audit(record, max_age)
    return record


def execute(args):
    action = args.command
    if action == "acceptance":
        return capture(args.out, args.revision or "working-tree")
    if action == "verify":
        candidate = read(args.input)
        if candidate.get("kind") == "simulation":
            require(args.baseline is not None, "baseline-required")
            verify_plan(load_record(args.baseline, args.max_age or 7, args.revision), candidate)
        elif "days" in candidate:
            if args.max_age or args.revision:
                raise AuditError("audit-options-required")
            verify_exposure(candidate)
        else:
            load_record(args.input, args.max_age, args.revision)
        return {"verified": True}
    if args.out.exists():
        raise AuditError("output-exists")
    if action == "demo":
        data = demo()
        verify_demo(data)
    elif action == "audit":
        data = audit(read(args.input))
        verify_audit(data)
    elif action == "report":
        data = load_record(args.input)
        exposure = verify_exposure(read(args.exposure)) if args.exposure else None
        dashboard(args.out, data, exposure)
        return {"report": str(args.out)}
    elif action == "sitemap-patch":
        if args.xml.stat().st_size > 1_048_576:
            raise AuditError("body-limit")
        data = sitemap_patch(
            load_record(args.input, 7), args.source, args.xml.read_bytes(), args.remove
        )
    elif action == "simulate":
        data = predict(load_record(args.input, 7), read(args.changes))
    elif action == "compare":
        data = replay(load_record(args.input), load_record(args.after))
        save(args.out, data)
        if args.min_eligible is not None:
            require(data["eligible_after"] >= args.min_eligible, "eligibility-regression")
        return {"eligible": data["eligible_after"], "changed": len(data["changed_responses"])}
    elif action == "console":
        data = query(
            args.property,
            args.start,
            args.end,
            read(args.deployments) if args.deployments else {},
            os.getenv("CANOPY_ACCESS_TOKEN", ""),
        )
    elif action == "import":
        source = read(args.input)
        require(source["version"] == 1, "import-version")
        data = observe(
            source["rows"],
            source["start"],
            source["end"],
            source.get("deployments", {}),
            "operator-import",
        )
    save(args.out, data)
    result = {"output": str(args.out)}
    if action == "audit":
        result["eligible"] = data["report"]["eligible"]
    if action == "demo":
        result["eligible"] = [v["audit"]["report"]["eligible"] for v in data["versions"]]
    return result


def main():
    try:
        result = execute(arguments())
        print(json.dumps({"status": "ok", **result}))
    except (
        AuditError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        OverflowError,
        RecursionError,
    ) as exc:
        print(json.dumps({"status": "error", "code": getattr(exc, "code", "invalid-input")}))
        return 2
    except KeyboardInterrupt:
        print(json.dumps({"status": "cancelled"}))
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
