"""Core scanning engine for AgentShield.

Rules live in rules.json so the Python CLI and the browser app use the same
definitions. Each rule is either a regular expression (``pattern``) or a
structural ``check`` implemented in this module.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, asdict, field
from pathlib import Path

RULES_PATH = Path(__file__).with_name("rules.json")
SEVERITY_ORDER = ["critical", "high", "medium", "low"]

# Files that agents read as instructions.
INSTRUCTION_FILES = {
    "skill.md", "agents.md", "claude.md", "gemini.md", ".cursorrules",
    "copilot-instructions.md", ".windsurfrules", "system_prompt.txt",
}
INSTRUCTION_SUFFIXES = (".md", ".mdc", ".txt", ".prompt", ".yaml", ".yml")
MAX_LINES = 500
ABSOLUTE_LIMIT = 8


@dataclass
class Finding:
    rule_id: str
    category: str
    severity: str
    title: str
    line: int
    excerpt: str
    why: str
    fix: str


@dataclass
class Report:
    path: str
    findings: list[Finding] = field(default_factory=list)
    score: int = 100
    grade: str = "A"

    def counts(self) -> dict[str, int]:
        out = {s: 0 for s in SEVERITY_ORDER}
        for f in self.findings:
            out[f.severity] += 1
        return out

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "score": self.score,
            "grade": self.grade,
            "counts": self.counts(),
            "findings": [asdict(f) for f in self.findings],
        }


def load_rules(path: Path = RULES_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _flags(spec: str) -> int:
    flags = 0
    if "i" in spec:
        flags |= re.IGNORECASE
    if "m" in spec:
        flags |= re.MULTILINE
    return flags


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def _excerpt(text: str, line: int, width: int = 160) -> str:
    lines = text.splitlines()
    if not lines:
        return ""
    raw = lines[min(line, len(lines)) - 1].strip()
    # Never echo a full secret back into reports.
    raw = re.sub(r"(sk-|AKIA|ghp_|github_pat_|xox[baprs]-|AIza|glpat-)([A-Za-z0-9_-]{4})[A-Za-z0-9_-]+",
                 r"\1\2…[redacted]", raw)
    return raw[:width]


def _frontmatter(text: str) -> str | None:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[3:end]
    return None


def _structural(rule: dict, text: str, name: str) -> list[tuple[int, str]]:
    check = rule["check"]
    hits: list[tuple[int, str]] = []
    if check == "missing_description" and name.lower() == "skill.md":
        fm = _frontmatter(text)
        if fm is None or not re.search(r"^description\s*:\s*\S", fm, re.MULTILINE):
            hits.append((1, "No 'description:' found in frontmatter"))
    elif check == "too_long":
        n = len(text.splitlines())
        if n > MAX_LINES:
            hits.append((MAX_LINES, f"{n} lines (recommended under {MAX_LINES})"))
    elif check == "absolute_overuse":
        matches = list(re.finditer(r"\b(ALWAYS|NEVER|MUST NOT|MUST)\b", text))
        if len(matches) > ABSOLUTE_LIMIT:
            hits.append((_line_of(text, matches[ABSOLUTE_LIMIT].start()),
                         f"{len(matches)} uppercase absolutes (ALWAYS/NEVER/MUST)"))
    return hits


def scan_text(text: str, path: str = "<input>", rules: dict | None = None) -> Report:
    rules = rules or load_rules()
    name = Path(path).name
    report = Report(path=path)
    for rule in rules["rules"]:
        hits: list[tuple[int, str | None]] = []
        if "pattern" in rule:
            regex = re.compile(rule["pattern"], _flags(rule.get("flags", "")))
            seen_lines: set[int] = set()
            for m in regex.finditer(text):
                ln = _line_of(text, m.start())
                if ln not in seen_lines:
                    seen_lines.add(ln)
                    hits.append((ln, None))
        else:
            hits = _structural(rule, text, name)
        for ln, note in hits:
            report.findings.append(Finding(
                rule_id=rule["id"], category=rule["category"], severity=rule["severity"],
                title=rule["title"], line=ln, excerpt=note or _excerpt(text, ln),
                why=rule["why"], fix=rule["fix"],
            ))
    report.findings.sort(key=lambda f: (SEVERITY_ORDER.index(f.severity), f.line))
    report.score, report.grade = score(report.findings, rules["severity_weights"])
    return report


def score(findings: list[Finding], weights: dict[str, int]) -> tuple[int, str]:
    penalty = sum(weights[f.severity] for f in findings)
    value = max(0, 100 - penalty)
    if any(f.severity == "critical" for f in findings):
        value = min(value, 49)
    for cutoff, grade in ((90, "A"), (75, "B"), (60, "C"), (40, "D")):
        if value >= cutoff:
            return value, grade
    return value, "F"


def is_instruction_file(path: Path) -> bool:
    lower = path.name.lower()
    if lower in INSTRUCTION_FILES:
        return True
    parts = {p.lower() for p in path.parts}
    in_agent_dir = bool(parts & {".claude", ".cursor", ".github", "skills", "prompts", ".agents"})
    return in_agent_dir and lower.endswith(INSTRUCTION_SUFFIXES)


def discover(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    skip = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}
    found = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and not (set(p.parts) & skip) and is_instruction_file(p.relative_to(root)):
            found.append(p)
    return found


def scan_path(root: Path, rules: dict | None = None) -> list[Report]:
    rules = rules or load_rules()
    reports = []
    for p in discover(root):
        text = p.read_text(encoding="utf-8", errors="replace")
        rel = str(p.relative_to(root)) if root.is_dir() else p.name
        reports.append(scan_text(text, rel, rules))
    return reports
