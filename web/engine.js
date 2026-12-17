// AgentShield scanning engine for the browser (and Node, for tests).
// Mirrors agentshield/scanner.py and uses the same rules.json.
(function (root) {
  const SEVERITY_ORDER = ["critical", "high", "medium", "low"];
  const MAX_LINES = 500;
  const ABSOLUTE_LIMIT = 8;

  function lineOf(text, index) {
    let n = 1;
    for (let i = 0; i < index; i++) if (text.charCodeAt(i) === 10) n++;
    return n;
  }

  function redact(s) {
    return s.replace(/(sk-|AKIA|ghp_|github_pat_|xox[baprs]-|AIza|glpat-)([A-Za-z0-9_-]{4})[A-Za-z0-9_-]+/g, "$1$2…[redacted]");
  }

  function excerpt(text, line) {
    const lines = text.split("\n");
    return redact((lines[Math.min(line, lines.length) - 1] || "").trim()).slice(0, 160);
  }

  function frontmatter(text) {
    if (!text.startsWith("---")) return null;
    const end = text.indexOf("\n---", 3);
    return end === -1 ? null : text.slice(3, end);
  }

  function structural(rule, text, name) {
    const hits = [];
    if (rule.check === "missing_description" && name.toLowerCase() === "skill.md") {
      const fm = frontmatter(text);
      if (fm === null || !/^description\s*:\s*\S/m.test(fm)) hits.push([1, "No 'description:' found in frontmatter"]);
    } else if (rule.check === "too_long") {
      const n = text.split("\n").length;
      if (n > MAX_LINES) hits.push([MAX_LINES, `${n} lines (recommended under ${MAX_LINES})`]);
    } else if (rule.check === "absolute_overuse") {
      const m = [...text.matchAll(/\b(ALWAYS|NEVER|MUST NOT|MUST)\b/g)];
      if (m.length > ABSOLUTE_LIMIT) hits.push([lineOf(text, m[ABSOLUTE_LIMIT].index), `${m.length} uppercase absolutes (ALWAYS/NEVER/MUST)`]);
    }
    return hits;
  }

  function score(findings, weights) {
    let value = Math.max(0, 100 - findings.reduce((s, f) => s + weights[f.severity], 0));
    if (findings.some((f) => f.severity === "critical")) value = Math.min(value, 49);
    const grade = value >= 90 ? "A" : value >= 75 ? "B" : value >= 60 ? "C" : value >= 40 ? "D" : "F";
    return { score: value, grade };
  }

  function scanText(text, name, rules) {
    const findings = [];
    for (const rule of rules.rules) {
      let hits = [];
      if (rule.pattern) {
        // Python-only inline syntax is not used in rules.json, so patterns compile in both engines.
        const re = new RegExp(rule.pattern, "g" + (rule.flags || "").replace(/[^im]/g, "") + "u");
        const seen = new Set();
        for (const m of text.matchAll(re)) {
          const ln = lineOf(text, m.index);
          if (!seen.has(ln)) { seen.add(ln); hits.push([ln, null]); }
          if (m[0].length === 0) break;
        }
      } else {
        hits = structural(rule, text, name);
      }
      for (const [ln, note] of hits) {
        findings.push({ rule_id: rule.id, category: rule.category, severity: rule.severity, title: rule.title,
          line: ln, excerpt: note || excerpt(text, ln), why: rule.why, fix: rule.fix });
      }
    }
    findings.sort((a, b) => SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity) || a.line - b.line);
    return { path: name, findings, ...score(findings, rules.severity_weights) };
  }

  const api = { scanText, SEVERITY_ORDER };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.AgentShield = api;
})(typeof window !== "undefined" ? window : globalThis);
