# Skill Scout

**Turn repeated AI chat instructions into reusable `SKILL.md` drafts.**

## Write release notes from a change list

Three fictional chats ask for public release notes. See how Skill Scout
grouped those requests and how the finding became a skill you can use with
your own approved change list.

[See an example](examples/skills/release-changelog-helper/) · [Read `SKILL.md`](examples/skills/release-changelog-helper/SKILL.md) · [Download raw `SKILL.md`](https://raw.githubusercontent.com/nadirshahbazov/skill-scout/refs/heads/main/examples/skills/release-changelog-helper/SKILL.md)

The gallery also shows how to [review a SQL change](examples/skills/review-sql-change/) and [turn requirements into acceptance criteria](examples/skills/draft-acceptance-criteria/). Each walkthrough pairs the finished skill with the fictional chats and the finding behind it. [View all three examples](examples/skills/)

## Install and start

Skill Scout scans transcript files from different assistants on your computer.
You can inspect its findings, edit a draft, and export an Agent Skills file
without an API key.

Install [Python 3.12](https://www.python.org/downloads/) and [uv](https://docs.astral.sh/uv/getting-started/installation/).
Run these commands in PowerShell or a terminal:

```sh
git clone https://github.com/nadirshahbazov/skill-scout.git
cd skill-scout
uv sync --frozen --no-dev
uv run --frozen --no-dev skill-scout serve
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765), select **Use sample chats**, and open the
changelog finding. Its examples come from three fictional chats. Edit the draft
in the browser, inspect it, then download `SKILL.md`. [Illustrated walkthrough](docs/GETTING_STARTED.md)

## Scan chats from your assistant

Select transcripts you want to analyze or paste a single conversation. Use one
text or Markdown file per chat, `User:` and `Assistant:` blocks for mixed roles,
or the portable JSON and JSONL formats. Skill Scout also understands the
`conversations.json` structure used by ChatGPT exports. [Examples and limits](docs/FORMATS.md)

| Feature | What it does |
| --- | --- |
| Repeat detection | Counts similar user prompts across distinct chats and highlights recurring corrections. |
| Evidence review | Shows the match count and a few redacted prompt excerpts. Dismiss a finding or restore it from the dismissed list. |
| Skill drafts | Lets you edit the name, description and Markdown instructions before explicitly exporting a portable Agent Skills file. |
| Local processing | Uses fixed rules on the computer running the app. Browser sessions keep results and drafts in memory. Clear the session or stop the server to discard them. |

## Command line

```sh
uv run --frozen --no-dev skill-scout demo
uv run --frozen --no-dev skill-scout scan examples/portable-chat.jsonl examples/portable-bundle.json examples/labeled-chat.md --json
uv run --frozen --no-dev skill-scout --help
```

Scan inputs you choose and save any output you want to keep. The CLI's
`export` command writes a user-reviewed Markdown draft into a named skill
folder. [Command-line walkthrough](docs/GETTING_STARTED.md#use-the-command-line)

## Data and limits

Skill Scout scans selected files on demand. The browser app binds to
loopback. Scanning uses lexical similarity, so review patterns against
the displayed evidence. Redaction catches common sensitive patterns and
can miss names or business information. Inspect generated excerpts and
drafts before sharing them. [Privacy and security](docs/PRIVACY.md)

## Share what worked

If a skill becomes part of your workflow, tell us which task you used it for
and whether you used it again a week later. You can also suggest a skill or
submit a fictional reproduction of a finding. [Report skill reuse](https://github.com/nadirshahbazov/skill-scout/issues/new?template=report-skill-reuse.yml) · [Contribute](CONTRIBUTING.md) · [Sharing and feedback guide](docs/SHARING_AND_FEEDBACK.md)

## Develop and test

```sh
uv sync --frozen --group dev
uv run --frozen playwright install chromium
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen pytest
uv build
```

Linux CI exercises the Chromium workflow. The portable install jobs run
the core checks on Windows and macOS. The project uses the [MIT License](LICENSE).
