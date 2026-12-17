// Parity test: the browser engine must agree with the Python engine on the examples.
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const { scanText } = require("../web/engine.js");

const root = path.resolve(__dirname, "..");
const rules = JSON.parse(fs.readFileSync(path.join(root, "agentshield/rules.json"), "utf8"));
const py = JSON.parse(execFileSync("python3", ["-m", "agentshield", "scan", "examples", "--format", "json", "--fail-on", "none"], { cwd: root }));

for (const report of py) {
  const text = fs.readFileSync(path.join(root, "examples", report.path), "utf8");
  const js = scanText(text, path.basename(report.path), rules);
  const key = (f) => `${f.rule_id}@${f.line}`;
  assert.deepStrictEqual(js.findings.map(key), report.findings.map(key), `mismatch in ${report.path}`);
  assert.strictEqual(js.score, report.score);
  console.log(`ok ${report.path}: ${js.findings.length} findings, score ${js.score}`);
}
