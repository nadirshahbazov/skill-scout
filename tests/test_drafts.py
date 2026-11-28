"""Check the portable Agent Skills frontmatter and content limits."""

import pytest
import yaml
from pydantic import ValidationError

from skill_scout.drafts import SkillDraft, render_skill


@pytest.mark.parametrize(
    "name", ["-edge", "edge-", "two--hyphens", "Uppercase", "../escape", "x" * 65]
)
def test_name_must_be_portable(name):
    with pytest.raises(ValidationError):
        SkillDraft(name=name, description="Something useful.", instructions="Write it.")


@pytest.mark.parametrize(
    ("description", "instructions"),
    [
        ("First line\nSecond line", "Finish."),
        ("First line\u2028Second line", "Finish."),
        ("A description.", "Visible with \x00 control."),
        ("A description.", "\n".join(["Line"] * 301)),
        ("A description.", "A" * 12_001),
    ],
)
def test_bounds_reject_invalid_markdown_or_description(description, instructions):
    with pytest.raises(ValidationError):
        SkillDraft(name="something-useful", description=description, instructions=instructions)


def test_render_description_quotes_yaml_syntax_and_preserves_markdown():
    draft = SkillDraft(
        name="write-release-notes",
        description='Use for "quoted" release notes: #public 🎉',
        instructions="## Steps\r\n\r\n1. Check the supplied changes.",
    )
    assert render_skill(draft) == (
        '---\nname: "write-release-notes"\ndescription: "Use for \\"quoted\\" release notes: #public 🎉"\n'
        "---\n\n## Steps\n\n1. Check the supplied changes.\n"
    )


@pytest.mark.parametrize("name", ["yes", "on", "null", "123"])
def test_agent_skills_name_remains_a_string_when_parsed(name):
    draft = SkillDraft(
        name=name, description="Choose the supplied label.", instructions="Check it."
    )
    frontmatter = render_skill(draft).removeprefix("---\n").split("\n---\n", 1)[0]
    assert yaml.safe_load(frontmatter) == {"name": name, "description": draft.description}


def test_export_preserves_markdown_indentation_and_existing_final_newlines():
    draft = SkillDraft(
        name="notes",
        description="Use when a user requests Markdown notes.",
        instructions="    indented code\n\n# Checklist\n",
    )
    assert render_skill(draft).split("\n---\n\n", 1)[1] == draft.instructions
