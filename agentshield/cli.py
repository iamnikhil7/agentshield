"""Command-line interface: ``agentshield scan <path>``."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .scanner import SEVERITY_ORDER, load_rules, scan_path

COLORS = {"critical": "\033[1;31m", "high": "\033[31m", "medium": "\033[33m", "low": "\033[36m"}
RESET = "\033[0m"


def _text(reports, color: bool) -> str:
    lines = []
    for r in reports:
        c = r.counts()
        lines.append(f"\n{r.path}  score {r.score}/100 (grade {r.grade})  "
                     + "  ".join(f"{k}:{v}" for k, v in c.items() if v))
        for f in r.findings:
            sev = f"{COLORS[f.severity]}{f.severity.upper():8}{RESET}" if color else f"{f.severity.upper():8}"
            lines.append(f"  {sev} L{f.line:<4} {f.rule_id}  {f.title}")
            lines.append(f"           {f.excerpt}")
            lines.append(f"           fix: {f.fix}")
    if not reports:
        lines.append("No agent instruction files found.")
    total = sum(len(r.findings) for r in reports)
    lines.append(f"\nScanned {len(reports)} file(s), {total} finding(s).")
    return "\n".join(lines)


def _sarif(reports, rules) -> dict:
    level = {"critical": "error", "high": "error", "medium": "warning", "low": "note"}
    results = []
    for r in reports:
        for f in r.findings:
            results.append({
                "ruleId": f.rule_id,
                "level": level[f.severity],
                "message": {"text": f"{f.title}. {f.why} Fix: {f.fix}"},
                "locations": [{"physicalLocation": {
                    "artifactLocation": {"uri": r.path},
                    "region": {"startLine": f.line}}}],
            })
    return {
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [{
            "tool": {"driver": {
                "name": "AgentShield", "version": __version__,
                "informationUri": "https://github.com/iamnikhil7/agentshield",
                "rules": [{"id": x["id"], "shortDescription": {"text": x["title"]},
                           "help": {"text": x["fix"]}} for x in rules["rules"]]}},
            "results": results,
        }],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="agentshield",
                                 description="Scan AI agent instruction files for security and quality risks.")
    ap.add_argument("--version", action="version", version=f"agentshield {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="scan a file or directory")
    s.add_argument("path", type=Path)
    s.add_argument("--format", choices=["text", "json", "sarif"], default="text")
    s.add_argument("--fail-on", choices=SEVERITY_ORDER + ["none"], default="high",
                   help="exit with code 1 if a finding at this severity or worse exists (default: high)")
    s.add_argument("--output", type=Path, help="write the report to a file instead of stdout")
    args = ap.parse_args(argv)

    if not args.path.exists():
        print(f"error: {args.path} does not exist", file=sys.stderr)
        return 2
    rules = load_rules()
    reports = scan_path(args.path, rules)

    if args.format == "json":
        out = json.dumps([r.to_dict() for r in reports], indent=2)
    elif args.format == "sarif":
        out = json.dumps(_sarif(reports, rules), indent=2)
    else:
        out = _text(reports, color=sys.stdout.isatty() and not args.output)

    if args.output:
        args.output.write_text(out, encoding="utf-8")
    else:
        print(out)

    if args.fail_on == "none":
        return 0
    worst = SEVERITY_ORDER.index(args.fail_on)
    failing = any(SEVERITY_ORDER.index(f.severity) <= worst for r in reports for f in r.findings)
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
