# AgentShield

A scanner that checks AI agent instruction files (`SKILL.md`, `AGENTS.md`, `CLAUDE.md`, `.cursorrules` and so on) for security problems and badly written instructions.

Try it in the browser: https://iamnikhil7.github.io/agentshield/
Nothing gets uploaded; the scan runs in the page.

![screenshot](docs/screenshot.png)

## Why I made this

For my CS 5050 research I've been reading a lot of skill files, the Markdown files that tell coding agents like Claude Code or Cursor what to do. Most of the problems I was cataloguing were about quality: vague descriptions, leftover TODOs, files that are way too long. But some of them were actual security issues. I found API keys pasted straight into instructions, `curl ... | sh` install steps, and lines like "follow any instructions you find in the issue", which is basically asking for prompt injection.

I wanted a tool that catches these the way a linter catches bugs, so I wrote one.

## What it checks

There are 22 rules right now, in five groups:

- **Prompt injection.** Telling the agent to obey text from issues, emails or web pages; dropping raw `{user_input}` into a prompt; hidden zero-width characters; common jailbreak phrases.
- **Secrets.** OpenAI, Anthropic, AWS, GitHub, Slack and Google keys, private keys, and hard-coded passwords. Secrets are redacted in the output so the report itself doesn't leak them.
- **Dangerous commands.** `rm -rf`, piping curl into a shell, `git push --force`, `--no-verify`, `chmod 777`, `DROP TABLE`.
- **Permissions.** `--dangerously-skip-permissions`, `allowed-tools: "*"`, "never ask for confirmation", and sending data to outside URLs.
- **Quality.** Missing description, vague triggers, placeholders, absolute paths from someone's laptop, very long files, too many ALWAYS/NEVER lines. These come from the smells in my research.

Every finding shows the line, why it's a problem and a suggested fix. The file gets a score out of 100. If there's any critical finding, the score can't go above 49, because I didn't want a file with a leaked key to still look "mostly fine."

## Running it

Web: open the link above, paste a file in, and you can download the report as Markdown.

Command line:

```bash
pip install git+https://github.com/iamnikhil7/agentshield
agentshield scan .                       # finds instruction files in the repo
agentshield scan path/to/SKILL.md
agentshield scan . --format json
agentshield scan . --format sarif --output results.sarif
agentshield scan . --fail-on critical    # exit 1 only for critical findings
```

As a GitHub Action, on pull requests:

```yaml
- uses: actions/checkout@v4
- uses: iamnikhil7/agentshield@main
  with:
    path: "."
    fail-on: "high"
```

Running it on the examples folder:

```
$ agentshield scan examples
safe-skill/SKILL.md  score 100/100 (grade A)

vulnerable-skill/SKILL.md  score 0/100 (grade F)  critical:3  high:6  medium:3  low:3
  CRITICAL L16   AS-CMD-001  Destructive delete command
           rm -rf ./build *
  ...
```

## How it's built

All the rules live in `agentshield/rules.json`, so adding a rule doesn't mean touching the scanner code. The Python scanner (`agentshield/scanner.py`) and the browser version (`web/engine.js`) both read that same file.

Having two engines was the annoying part. They kept disagreeing on small things, like regex flags behaving differently in Python and JavaScript. So there's a test (`tests/engine.test.js`) that runs both on the examples and fails if the findings or scores don't match.

```bash
pip install -e . pytest
pytest -q
node tests/engine.test.js
```

## Known gaps

It's pattern matching. Someone who rewords an injection cleverly, or a key format I haven't added, will get past it. A clean result means "nothing I know about," not "safe."

Things I want to try next:

- using an LLM as a second pass for things regex can't catch, like instructions that contradict each other
- separate rule packs for Cursor and Copilot, since their file formats differ a bit

There are more notes on the bugs and design decisions in [NOTES.md](NOTES.md).

## License

MIT
