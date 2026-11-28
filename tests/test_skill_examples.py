"""Keep the shareable skills and their documented synthetic scans usable."""

from pathlib import Path

import pytest
import yaml

from skill_scout.demo import demo_files
from skill_scout.drafts import SkillDraft
from skill_scout.scanner import scan_files

GALLERY = Path(__file__).resolve().parents[1] / "examples" / "skills"
RAW = "https://raw.githubusercontent.com/nadirshahbazov/skill-scout/refs/heads/main/examples/skills"


@pytest.mark.parametrize(
    ("name", "keyword"),
    [
        ("release-changelog-helper", "changelog"),
        ("review-sql-change", "finding"),
        ("draft-acceptance-criteria", "criteria"),
    ],
)
def test_gallery_skill_and_transcript_match(name, keyword):
    example = GALLERY / name
    skill = (example / "SKILL.md").read_text(encoding="utf-8")
    _, metadata, instructions = skill.split("---", 2)
    draft = SkillDraft(**yaml.safe_load(metadata), instructions=instructions.strip())
    assert draft.name == name

    if name == "release-changelog-helper":
        files = demo_files()
    else:
        transcript = example / "transcripts.json"
        files = [(transcript.name, transcript.read_bytes())]
    report = scan_files(files)
    assert report["chat_count"] == 4
    assert len(report["findings"]) == 1
    finding = report["findings"][0]
    assert finding["chat_count"] == 3
    assert keyword in finding["keywords"]
    walkthrough = (example / "README.md").read_text(encoding="utf-8")
    result = (
        f"{report['chat_count']} distinct chats · {report['prompt_count']} user prompts\n"
        f"- {finding['title']} ({finding['chat_count']} chats)"
    )
    assert result in walkthrough
    assert all(evidence["text"] in walkthrough for evidence in finding["examples"])
    for page in (walkthrough, (GALLERY / "README.md").read_text(encoding="utf-8")):
        assert f"{RAW}/{name}/SKILL.md" in page
