"""Check the portable Agent Skills frontmatter and content limits."""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from skill_scout.demo import demo_files
from skill_scout.drafts import SkillDraft, draft_for_finding, render_skill
from skill_scout.scanner import scan_files


def test_demo_proposes_a_reviewable_release_notes_procedure():
    (finding,) = scan_files(demo_files())["findings"]
    draft = draft_for_finding(finding)
    assert draft.name == "draft-release-notes"
    assert "what each change means for users" in draft.instructions
    assert "flag missing details" in draft.instructions
    assert "Orchard Clock" not in render_skill(draft)
    assert "3 chats" not in draft.instructions
    assert draft == draft_for_finding({**finding, "chat_count": 7})


@pytest.mark.parametrize(
    ("example", "procedure"),
    [
        ("review-sql-change", "Inspect the SQL as text"),
        ("draft-acceptance-criteria", "link it to its source requirement"),
    ],
)
def test_gallery_findings_propose_the_corresponding_procedure(example, procedure):
    source = Path(__file__).parents[1] / "examples" / "skills" / example / "transcripts.json"
    (finding,) = scan_files([(source.name, source.read_bytes())])["findings"]
    draft = draft_for_finding(finding)
    assert draft.name == example
    assert procedure in draft.instructions


@pytest.mark.parametrize(
    ("keywords", "kind", "expected"),
    [
        (["warehouse", "inventory"], "request", "repeat-a-task"),
        (["query", "review"], "request", "repeat-a-task"),
        (["changelog", "acceptance", "criteria"], "request", "repeat-a-task"),
        (["changelog", "notes"], "correction", "apply-confirmed-correction"),
    ],
)
def test_unsupported_ambiguous_or_corrective_patterns_stay_conservative(keywords, kind, expected):
    draft = draft_for_finding(
        {
            "kind": kind,
            "title": "Synthetic person Alice Example",
            "keywords": [*keywords, "privateprojectname"],
            "examples": [
                {"text": "Temporarily place this phrase private text fixture in a draft."}
            ],
        }
    )
    assert draft.name == expected
    rendered = render_skill(draft)
    assert "Alice Example" not in rendered
    assert "privateprojectname" not in rendered
    assert "private text fixture" not in rendered


def test_one_excerpt_mentioning_sql_does_not_supply_recurring_domain_evidence():
    draft = draft_for_finding(
        {
            "kind": "request",
            "keywords": ["review", "query", "line"],
            "examples": [{"text": "Review query report."}, {"text": "Review this SQL query."}],
        }
    )
    assert draft.name == "repeat-a-task"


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
