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

For the standalone package, see [Install a released wheel](#install-a-released-wheel).
[Git downloads](https://git-scm.com/downloads) · [Python downloads](https://www.python.org/downloads/) · [Install uv](https://docs.astral.sh/uv/getting-started/installation/)

## 2. Start and open the browser app

From the `skill-scout` folder, run the server in your terminal.

```sh
uv run --frozen --no-dev skill-scout serve
```

Wait for `Uvicorn running on http://127.0.0.1:8765`. Keep this terminal open.
Copy `http://127.0.0.1:8765` into a browser on the machine running the server.
If the terminal is connected to a remote machine, the loopback address belongs
to that machine. [Troubleshoot startup](#troubleshoot-startup)

![The Skill Scout start page with sample, file and paste options](screenshots/scan-inputs.png)

## 3. Try the fictional sample

Select **Use sample chats**. Three of its four chats ask for changelog notes
about the same release. Skill Scout adds a suggested skill to **To review**.
Open **Evidence and examples** on the finding to inspect the chat count and
excerpts. The scan assigns chat labels to keep titles and paths out of the
displayed evidence.

![A suggested release-notes skill with supporting excerpts from separate chats](screenshots/suggestion-queue.png)

## 4. Review and export a draft

1. Select **Review suggestion** to open the proposed name, description, and
   instructions. Compare them with the evidence and make any changes you need.
2. Choose **Save edits** if you changed the draft. Then select **Approve skill**
   to approve that saved version, or **Reject suggestion** to put it aside.
3. In **Approved**, open the suggestion and select **Export SKILL.md**. Put the
   file in a folder with the same name as the skill and follow your assistant's
   installation instructions.

![Reviewing the draft before approving or rejecting it](screenshots/review-suggestion.png)

Saving changes to an approved draft puts it back in **To review**. To reconsider
a rejected suggestion, open **Rejected** and select **Reopen suggestion**.

## 5. Scan your own chats

Choose files from the assistant exports or notes you want to scan. For
an assistant without a supported structured export, save each conversation's
user prompts as a separate UTF-8 text file. Use portable JSON or JSONL for
roles and dates. The paste field adds one chat, so multiple messages in a
single pasted conversation still count as one chat.

Run a scan and compare the suggestions with their evidence. The app keeps the
current report, draft text, and decisions in a local session on the running
server. If a finding returns with changed evidence, its saved text returns to
**To review**. Approve and export anything you want to keep before clearing the
session or stopping the app.
[Input examples and limits](FORMATS.md) · [Privacy and security](PRIVACY.md)

## Use the command line

Run the packaged demo and scan files without opening the browser.

```sh
uv run --frozen --no-dev skill-scout demo --json
uv run --frozen --no-dev skill-scout scan examples/portable-chat.jsonl examples/portable-bundle.json examples/labeled-chat.md --json
uv run --frozen --no-dev skill-scout --help
```

You can export instructions you have already written in UTF-8 Markdown.
Save the body in `instructions.md` before running this command.

```sh
uv run --frozen --no-dev skill-scout export --name public-changelog --description "Draft public release notes from a verified change list." --instructions-file instructions.md --output-dir ./drafts
```

Open `drafts/public-changelog/SKILL.md` to inspect the result. If that file
already exists, choose another name or output folder.

## Troubleshoot startup

- **The browser cannot connect.** Check the terminal for the `Uvicorn running on`
  line. If you closed the terminal, start the server again from the repository
  folder. Copy the printed `http://` address into a browser on the same machine.
- **Port 8765 is already in use.** Run the command below and open the address on
  its startup line, normally `http://127.0.0.1:18765`.

  ```sh
  uv run --frozen --no-dev skill-scout serve --port 18765
  ```

- **Check the connection.** Open `http://127.0.0.1:8765/healthz` on the same
  machine, adjusting the port if needed. When Skill Scout is running, this route
  returns `{"status":"ok"}`. Remove `/healthz` from the address to use the app.

## Install a released wheel

Download the wheel from GitHub and activate a fresh Python 3.12 virtual
environment. From the directory where you saved the wheel, install it and start
the app with the package's command. The commands below use the v0.2.0 wheel.
[Create and activate a Python environment](https://docs.python.org/3.12/tutorial/venv.html#creating-virtual-environments) · [GitHub releases](https://github.com/nadirshahbazov/skill-scout/releases)

```sh
python -m pip install skill_scout-0.2.0-py3-none-any.whl
skill-scout serve
```

Wait for the server's startup line as in [Step 2](#2-start-and-open-the-browser-app).
