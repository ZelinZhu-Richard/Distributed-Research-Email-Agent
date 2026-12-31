# Distributed Research Email Agent

Finds professors and founders worth writing to, works out **what to ask each one**, writes a short
personal email, fact-checks it, and leaves it in your Gmail drafts. Or sends it, in auto mode.

![The dashboard: people on the left, and an email whose every claim is highlighted next to the quote that backs it](docs/dashboard.png)

## How it works

```
scan ──> research ──> assess ──> compose ──────────────────> deliver
who's    read their   worth      choose the ask, write,      Gmail draft,
listed?  page         writing?   fact-check, rewrite         or send
```

**The ask is never hardcoded.** You describe what you want and what you've done in `profile.yaml`.
For each person, the agent picks the goal they're best placed to help with, adapts the ask to their
work, and chooses which facts about you matter to them. `playbooks/` holds the style for each kind
of reader.

**It doesn't make things up.** Every claim must quote a source: the person's page or your profile.
Code checks that the quotes are real and that every number and link is accounted for. Then a second
Claude call, which hasn't seen the writer's reasoning, fact-checks the result. A draft that still
fails after three tries is held for you.

**It won't email anyone twice.** Each delivery is recorded before it starts. If the connection dies
mid-send, the agent asks you instead of guessing.

## Setup

You need Python 3.11+, Docker, a [Claude API key](https://platform.claude.com), and a
[Gmail app password](https://myaccount.google.com/apppasswords) (requires 2-Step Verification; some
school and work accounts don't allow them).

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d

cp .env.example .env                    # add your API key and Gmail app password
cp profile.example.yaml profile.yaml    # describe yourself; this is what makes emails good
python -m src.main check
```

`.env` and `profile.yaml` are git-ignored. An app password can read your whole mailbox, so keep it
out of everything else and revoke it if you stop using this.

## Dashboard

```bash
python -m src.main ui           # opens http://127.0.0.1:8765 in your browser
python -m src.main ui --demo    # sample people in a separate database; no API keys needed
```

Add people, scan a faculty or team page, and start a run: a preview writes the emails without
delivering them, and a full run puts them in your Gmail drafts. Open anyone to read their email. Each
claim is highlighted, and the quote that backs it sits beside it, from their page or your profile.
Click a quote to read it in context, on their whole page. Under each email, "How it was checked"
lists every check it passed or failed, and a postmark shows when it was sent or saved to drafts.

Each email sits on textured letter paper, on a linen desk, both drawn with
[Canvas UI](https://canvasui.dev) (see `frontend/`).

The dashboard listens only on your own machine and accepts changes only from its own page. Sending
directly (auto mode) stays on the command line. The sample people in `--demo` are made up. There,
**Sample run** plays a scripted run over them: nothing is fetched, no model is called, and nothing is
sent. Each sample run starts from the same point, so it can be shown again.

## Use

```bash
# Find people on a faculty list or team page
python -m src.main scan https://cs.example.edu/people/faculty --kind professor --org "Example CS"

# Or add someone yourself. Notes make the biggest difference.
python -m src.main add "Ada Lovelace" --kind founder --url https://engines.example.com \
    --email ada@engines.example.com --notes "Met at a hackathon; asked me about my tool"

python -m src.main run                  # research, write, and put drafts in Gmail
python -m src.main status
python -m src.main show lovelace        # the email, and why it was written that way
```

| Mode | What happens |
|---|---|
| `run --mode preview` | Writes emails, delivers nothing |
| `run` | Puts them in your Gmail drafts |
| `run --mode auto` | Sends them |

Auto mode sends only when the email passed every check, the fit score is at least 8, and the
address clearly belongs to that person. Anything else becomes a draft. People you add by hand skip
the fit score.

| Command | Purpose |
|---|---|
| `import people.csv` | Add many people (columns: name, kind, url, org, email, title, notes, goal) |
| `draft-anyway NAME` | Put a draft that failed its checks in Gmail, for you to fix |
| `retry NAME` | Start over on someone |
| `drop NAME` | Never contact someone |
| `eval evals/fit.yaml` | Measure the fit scorer against your own judgment |
| `ui` | Open the dashboard |

## Limits

Set these in `.env`. The defaults are 10 emails a day, 2 people per organization every 30 days, and
150 Claude calls per run. When a page lists many people, only the best fits are written to. A
department's website counts as one organization.

## Adding a kind of reader

Create `playbooks/investor.md`, add `investor` to a goal's `for:` list, and use `--kind investor`.

## Known gaps

- Pages that need JavaScript to show their content can't be scanned. Use `add` or `import`.
- It doesn't track replies or send follow-ups.

## Development

```bash
pip install -r requirements-dev.txt
docker compose up -d
ruff check . && ruff format --check . && mypy && pytest
```

## License

MIT
