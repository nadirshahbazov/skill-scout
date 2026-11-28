# Install and use Skill Scout

## 1. Install

With Python 3.12, Git and uv installed, clone the repository and install the
locked runtime dependencies. Use PowerShell on Windows or a terminal on
macOS and Linux.

```sh
git clone https://github.com/nadirshahbazov/skill-scout.git
cd skill-scout
uv sync --frozen --no-dev
```

If you prefer a Python wheel, download it from the GitHub release, activate a
fresh Python 3.12 virtual environment, and run
`python -m pip install skill_scout-0.1.1-py3-none-any.whl` from the directory
where you saved it. After installing a wheel, use `skill-scout` directly
in place of `uv run --frozen --no-dev skill-scout`.
[Python downloads](https://www.python.org/downloads/) · [Install uv](https://docs.astral.sh/uv/getting-started/installation/) · [Releases](https://github.com/nadirshahbazov/skill-scout/releases)

## 2. Open the browser app

```sh
uv run --frozen --no-dev skill-scout serve
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). If another app occupies that
port, run `skill-scout serve --port 8766` through the same environment and open
the new address. Keep the terminal open while using the app.

![The Skill Scout start page with sample, file and paste options](screenshots/01-start.png)

## 3. Try the fictional sample

Select **Use sample chats** and open the recurring changelog finding. Three of its four
chats ask for changelog notes about the same release. Select the finding to
inspect the source count and excerpts. Chat labels come from the scan, which
keeps titles and paths out of the displayed evidence.

![A recurring changelog request with excerpts from separate chats](screenshots/02-findings.png)

## 4. Review and export a draft

Open the draft editor for the finding. Try the name `release-changelog-helper`. Check the description and
instructions and replace anything too specific to the original chats. Save
your edits and download `SKILL.md`. To use the Agent Skills folder format,
put the file in a folder with the same name as the draft. See your assistant's
installation documentation for where it expects skill folders.

![Editing the name, description and instructions before downloading a skill](screenshots/03-draft.png)

## 5. Scan your own chats

Choose files from the assistant exports or notes you want to scan. For
an assistant without a supported structured export, save each conversation's
user prompts as a separate UTF-8 text file. Use portable JSON or JSONL for
roles and dates. The paste field adds one chat, so multiple messages in a
single pasted conversation still count as one chat.

Run a scan and compare findings with the source counts. Use the dismissed view
to restore a pattern that turns out to be useful. The app keeps the current
report and review decisions in a local browser session on the running server.
Save any draft you want to keep before clearing the session or stopping the app.
[Input examples and limits](FORMATS.md) · [Privacy and security](PRIVACY.md)

## Use the command line

Run the packaged demo and scan files without opening the browser.

```sh
uv run --frozen --no-dev skill-scout demo --json
uv run --frozen --no-dev skill-scout scan examples/portable-chat.jsonl examples/portable-bundle.json examples/labeled-chat.md --json
```

You can export instructions you have already written in UTF-8 Markdown.
Save the body in `instructions.md` before running this command.

```sh
uv run --frozen --no-dev skill-scout export --name public-changelog --description "Draft public release notes from a verified change list." --instructions-file instructions.md --output-dir ./drafts
```

Open `drafts/public-changelog/SKILL.md` to inspect the result. If that file
already exists, choose another name or output folder.
