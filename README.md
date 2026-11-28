# Skill Scout

**Turn repeated AI chat instructions into reusable `SKILL.md` drafts.**

## Find a suggested skill

![Skill Scout suggesting a release-notes skill with evidence from three fictional chats](docs/screenshots/suggestion-queue.png)

Three fictional chats ask for public release notes. Skill Scout groups the
repeat and proposes a reusable skill. The excerpts show why it made the
suggestion. [See how the example was made](examples/skills/release-changelog-helper/)

## Review the suggestion

![Skill Scout’s editor showing the proposed skill, with actions to save edits, approve, or reject](docs/screenshots/review-suggestion.png)

Review the evidence, edit the draft, and decide whether to approve or reject it.
You can export `SKILL.md` once you approve the saved version.
[Read the finished release-notes skill](examples/skills/release-changelog-helper/SKILL.md) · [Save the raw skill file](https://raw.githubusercontent.com/nadirshahbazov/skill-scout/refs/heads/main/examples/skills/release-changelog-helper/SKILL.md)

## Export the approved skill

![An approved skill in Skill Scout with the Export SKILL.md action available](docs/screenshots/approved-export.png)

Saving changes puts the draft back in **To review**. You can also reopen a rejected
suggestion if you change your mind.

## Examples and documentation

- See how similar instructions become reusable drafts for release notes, SQL review, and acceptance criteria. [Example gallery](examples/skills/)
- Scan selected chat files or paste a conversation. Skill Scout runs locally without an API key. [Setup guide](docs/GETTING_STARTED.md) · [Supported formats](docs/FORMATS.md) · [Privacy and security](docs/PRIVACY.md)
- Suggest a skill, share a fictional reproduction, or report how you reused a draft. [Contributing](CONTRIBUTING.md) · [Report skill reuse](https://github.com/nadirshahbazov/skill-scout/issues/new?template=report-skill-reuse.yml)

[MIT License](LICENSE)
