# Skill Scout

**Turn repeated AI chat instructions into reusable `SKILL.md` drafts.**

## Write release notes from a change list

Three fictional chats ask for public release notes. See how Skill Scout
grouped those requests and how the finding became a skill you can use with
your own approved change list.

[See an example](examples/skills/release-changelog-helper/) · [Read `SKILL.md`](examples/skills/release-changelog-helper/SKILL.md) · [Download raw `SKILL.md`](https://raw.githubusercontent.com/nadirshahbazov/skill-scout/refs/heads/main/examples/skills/release-changelog-helper/SKILL.md)

The gallery also shows how to [review a SQL change](examples/skills/review-sql-change/) and [turn requirements into acceptance criteria](examples/skills/draft-acceptance-criteria/). Each walkthrough pairs the finished skill with the fictional chats and the finding behind it. [View all three examples](examples/skills/) · [Run the sample on your computer](#run-the-sample-on-your-computer)

![Skill Scout shows the recurring changelog request and its evidence from three sample chats](docs/screenshots/02-findings.png)

## Run the sample on your computer

The sample runs locally without an API key. Use PowerShell on Windows or a
terminal on macOS or Linux.

### 1. Install Skill Scout

Install Git, Python 3.12, and uv, then run the setup commands below. [Git](https://git-scm.com/downloads) · [Python](https://www.python.org/downloads/) · [uv](https://docs.astral.sh/uv/getting-started/installation/)

```sh
git clone https://github.com/nadirshahbazov/skill-scout.git
cd skill-scout
uv sync --frozen --no-dev
```

### 2. Start the local server

From the `skill-scout` folder, run the server and keep the terminal open.

```sh
uv run --frozen --no-dev skill-scout serve
```

Wait for `Uvicorn running on http://127.0.0.1:8765` in the terminal.

### 3. Open the app and export a draft

Copy `http://127.0.0.1:8765` into a browser **on the computer running the server**.
That address points to the machine the browser is on. If you started Skill Scout
on a remote machine, use a browser there or run the setup on your computer.

1. Select **Use sample chats** and open **Evidence and examples** on the changelog finding.
2. Select **Create draft**. Check the name, description, and instructions.
3. Select **Save draft**, then **Export SKILL.md**. [Illustrated walkthrough](docs/GETTING_STARTED.md)

![The draft editor with Save draft and Export SKILL.md controls](docs/screenshots/03-draft.png)

### If the page does not open

Check Step 2 for the `Uvicorn running on` line. If the terminal reports that
port `8765` is already in use, start Skill Scout on another port.

```sh
uv run --frozen --no-dev skill-scout serve --port 18765
```

Use the address shown on the new startup line. [Startup troubleshooting](docs/GETTING_STARTED.md#troubleshoot-startup) · [Command-line demo](#command-line)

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
