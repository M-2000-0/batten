"""Command line entry point: python -m batten path.sql [--json]."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .rules import Finding, lint


def render_text(path: str, findings: list[Finding]) -> str:
    lines: list[str] = []
    for f in findings:
        lines.append(f"{path}:{f.line}: {f.rule}: {f.message}")
        lines.append(f"  expand/contract: {f.expand_contract}")
    lines.append(f"{len(findings)} zero-downtime risk(s) in {path}")
    return "\n".join(lines)


def render_json(path: str, findings: list[Finding]) -> str:
    payload = {
        "path": path,
        "count": len(findings),
        "findings": [f.to_dict() for f in findings],
    }
    return json.dumps(payload, indent=2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m batten",
        description="Flag SQL migration statements that break zero-downtime deploys.",
    )
    parser.add_argument("path", help="SQL migration file to lint")
    parser.add_argument("--json", action="store_true", help="emit findings as JSON")
    args = parser.parse_args(argv)

    try:
        sql = Path(args.path).read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"batten: cannot read {args.path}: {exc}", file=sys.stderr)
        return 2

    findings = lint(sql)
    if args.json:
        print(render_json(args.path, findings))
    elif findings:
        print(render_text(args.path, findings))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
