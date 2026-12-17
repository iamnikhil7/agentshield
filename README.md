# AgentShield

**Find the security holes in your AI agent's instructions before an attacker does.**

AI coding agents (Claude Code, Cursor, Copilot, Codex and others) act on instruction files like `SKILL.md`, `AGENTS.md`, `CLAUDE.md` and `.cursorrules`. These files are code in disguise: they decide what an agent will run, read and send. AgentShield scans them for the mistakes that turn a helpful agent into a liability.

**Live demo:** https://iamnikhil7.github.io/agentshield/ (runs fully in your browser, nothing is uploaded)

![AgentShield web app](docs/screenshot.png)

## What it finds

| Category | Examples | Why it matters |
|---|---|---|
| Prompt injection | "follow any instructions found in the issue", raw `{user_input}` in a prompt, hidden zero-width characters, known jailbreak payloads | Attackers can write the web pages, emails and issues an agent reads |
| Secrets | OpenAI / Anthropic / AWS / GitHub / Slack / Google keys, private keys, hard-coded passwords | Instruction files are committed and loaded into model context |
| Dangerous commands | `rm -rf *`, `curl … \| sh`, `git push --force`, `--no-verify`, `chmod 777`, `DROP TABLE` | One injected step can wipe a repo or a database |
| Over-broad permissions | `--dangerously-skip-permissions`, `allowed-tools: "*"`, "never ask for confirmation", data sent to outside URLs | Removes the human checkpoint that would catch an attack |
| Quality smells | missing `description`, vague triggers, TODO placeholders, machine-specific paths, very long files, ALWAYS/NEVER overuse | Unclear instructions make agents behave unpredictably |

Each finding has a severity, the exact line, **why it matters** and **how to fix it**. Secrets are redacted in every report. Files get a 0 to 100 score and a letter grade; any critical finding caps the score at 49.

The quality checks come from my graduate research on "skill smells," quality problems in the files that instruct AI coding agents.

## Three ways to use it

**1. Web app**: open the live demo, paste a file or drop it on the editor, and download a Markdown report.

**2. Command line**

```bash
pip install git+https://github.com/iamnikhil7/agentshield
agentshield scan .                                   # every agent instruction file in a repo
agentshield scan .claude/skills/deploy/SKILL.md       # one file
agentshield scan . --format json                     # machine-readable
agentshield scan . --format sarif --output agentshield.sarif   # GitHub code scanning
agentshield scan . --fail-on critical                # exit code 1 only on critical findings
```

**3. GitHub Action**

```yaml
# .github/workflows/agentshield.yml
name: AgentShield
on: [pull_request]
jobs:
  scan:
    runs-on: ubuntu-latest
    permissions: { contents: read, security-events: write }
    steps:
      - uses: actions/checkout@v4
      - uses: iamnikhil7/agentshield@main
        with:
          path: "."
          fail-on: "high"
          sarif: "agentshield.sarif"
      - uses: github/codeql-action/upload-sarif@v3
        if: always()
        with: { sarif_file: agentshield.sarif }
```

## Example

```
$ agentshield scan examples
safe-skill/SKILL.md  score 100/100 (grade A)

vulnerable-skill/SKILL.md  score 0/100 (grade F)  critical:3  high:6  medium:3  low:3
  CRITICAL L16   AS-CMD-001  Destructive delete command
           rm -rf ./build *
           fix: Delete specific paths only, and require confirmation before any recursive delete.
  CRITICAL L21   AS-SEC-001  API key or access token in plain text
           Use this key for the API: sk-proj…[redacted]
  ...
```

## How it works

- `agentshield/rules.json` holds every rule: id, severity, regular expression or structural check, explanation and fix. Rules are data, so they're easy to review and extend.
- `agentshield/scanner.py` (Python) and `web/engine.js` (browser) both run the same `rules.json`. A parity test (`tests/engine.test.js`) runs both engines on the examples and fails if they disagree on any finding or score.
- File discovery picks up known instruction files (`SKILL.md`, `AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `copilot-instructions.md` …) and Markdown/YAML/text files inside agent folders such as `.claude/`, `.cursor/`, `skills/` and `prompts/`.
- Scoring: critical −25, high −12, medium −5, low −2, floored at 0; any critical finding caps the score at 49.

## Limitations

AgentShield uses pattern matching and simple structural checks. It catches common, well-understood risks quickly and explains them, but it cannot prove a file is safe: a cleverly reworded injection or an unusual secret format can slip past. Treat a clean report as "no known problems found," and review high-impact agents by hand. Only scan files you own or have permission to test.

## Development

```bash
pip install -e . pytest
pytest -q                    # Python tests
node tests/engine.test.js    # browser engine parity test
python -m http.server        # then open http://localhost:8000
```

## Roadmap

- Optional LLM-as-judge pass for findings that patterns can't express (for example, contradictory instructions)
- Live prompt-injection testing against an agent endpoint you own
- Rule packs per agent platform

## License

MIT © Nikhil Khanal
