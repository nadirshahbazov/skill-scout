# Contributing to Skill Scout

## Share a skill or a result

- **Offer a reusable skill.** Describe the task that repeats, share a small draft, and include a fictional input with an expected result. [Suggest a reusable skill](https://github.com/nadirshahbazov/skill-scout/issues/new?template=share-a-skill.yml)
- **Help reproduce a problem.** Include the Skill Scout version, operating system, a few fictional messages and the steps to see the problem. Say what you expected and what happened. [Report a bug with synthetic inputs](https://github.com/nadirshahbazov/skill-scout/issues/new?template=synthetic-reproduction.yml)
- **Tell us where you reused a skill.** Describe the later task you tried and what you observed, including edits you made or instructions you still had to repeat. [Report actual skill reuse](https://github.com/nadirshahbazov/skill-scout/issues/new?template=report-skill-reuse.yml)

For other bugs, choose **Open a blank issue** in the issue chooser and
describe the behavior you saw. [New issue chooser](https://github.com/nadirshahbazov/skill-scout/issues/new/choose)

GitHub issues are public. Use invented messages and placeholder filenames.
Share drafts you have permission to publish and note any attribution.
Keep original chats, private documents and credentials on your device.
[Privacy and security reporting](docs/PRIVACY.md#reporting-issues)

For ways to share examples and collect feedback, see the [sharing guide](docs/SHARING_AND_FEEDBACK.md).

## Develop and test

Use Python 3.12 and the locked dependencies.

```sh
uv sync --frozen --group dev
uv run --frozen playwright install chromium
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen pytest
uv build
```

Use synthetic data in tests, screenshots and public issues. Changes to
transcript handling should keep source files read-only, use bounded parsing,
and cover the intended behavior and a nearby case that should stay separate.
Run the browser tests when changing the review flow. CI exercises Chromium on
Linux and runs portable install checks on Windows and macOS.
