# Notes

Things I ran into while building this, mostly so I remember them later.

## Why the rules are in a JSON file

At first I wrote the checks straight into the Python code. Then I wanted a web version, and I didn't want to keep two copies of 20-something regexes in sync by hand. So now `rules.json` holds the rules and both engines read it. Adding a rule means adding one entry there, plus a test.

## Python vs JavaScript regex

This took the most time. A few things that bit me:

- Python handles `(?i)` inline flags; JavaScript wants flags passed separately. So the rules store flags in their own `"flags"` field.
- `\b` and Unicode ranges behave a little differently between the two.
- Both engines have to count lines the same way, or the line numbers in the report don't match.

The parity test (`tests/engine.test.js`) runs both engines on the example files and fails if they disagree on any finding or score. Without it I wouldn't trust the web version.

## The `rm -rf ./build *` bug

The first version of the delete rule only caught `rm -rf /` and `rm -rf *` on their own. A line like `rm -rf ./build *` slipped through, even though that stray `*` deletes everything in the current folder. I fixed the pattern and added that exact line to the vulnerable example so it can't regress.

## Scoring

I went back and forth on this. A plain weighted sum meant a file with one leaked API key and nothing else still scored 75, which felt wrong. Now any critical finding caps the score at 49 (an F), no matter how clean the rest is.

## Redacting secrets

The report shows the line that matched, so you can find it. For keys, that would mean printing the key it just flagged, and a security report shouldn't leak the secret it found. So excerpts for secrets are cut off and marked `[redacted]`.

## Ideas I haven't done yet

- an LLM pass for problems regex can't see, like two instructions that contradict each other
- per-platform rule packs (Cursor and Copilot files differ a bit from Claude Code skills)
- tracking a score across commits, so you can see whether a skill file is getting better or worse
