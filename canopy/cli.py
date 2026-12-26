import argparse
import json
from pathlib import Path

from .errors import AuditError
from .policy import Policy
from .session import Session


def main():
    parser = argparse.ArgumentParser(prog="canopy")
    parser.add_argument("config", type=Path)
    parser.add_argument("--authorized", action="store_true")
    args = parser.parse_args()
    try:
        if not args.authorized:
            raise AuditError("authorization-required")
        policy = Policy.parse(json.loads(args.config.read_text()))
        session = Session(policy)
        for site in policy.origins:
            session.load_rules(site)
        for url in policy.seeds:
            session.request(url, "page")
        print(
            json.dumps(
                {
                    "trace": session.trace,
                    "robots": session.robots,
                    "budget": session.budget.report(),
                }
            )
        )
    except (AuditError, ValueError, OSError) as exc:
        print(json.dumps({"error": getattr(exc, "code", "invalid-input")}))
        return 2
