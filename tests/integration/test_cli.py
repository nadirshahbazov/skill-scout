import json
from pathlib import Path

import yaml

from skill_scout.cli import main


def test_packaged_demo_reports_distinct_chats(capsys):
    assert main(["demo", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["chat_count"] == 4
    assert any(
        finding["chat_count"] == 3 and "changelog" in str(finding) for finding in report["findings"]
    )


def test_scan_explicit_text_files(tmp_path, capsys):
    files = []
    for number, edition in enumerate(("summer", "autumn", "winter")):
        chat = tmp_path / f"chat-{number}.txt"
        chat.write_text(
            f"Draft accessible public changelog notes for the {edition} edition.",
            encoding="utf-8",
        )
        files.append(str(chat))
    assert main(["scan", *files, "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["chat_count"] == 3
    assert report["findings"][0]["chat_count"] == 3


def test_scan_jsonl_preserves_unicode_inside_records(tmp_path, capsys):
    files = []
    for index, separator in enumerate(("\u2028", "\u2029", " ")):
        chat = tmp_path / f"chat-{index}.jsonl"
        row = json.dumps(
            {
                "role": "user",
                "content": f"Draft release notes{separator}for the public calendar update.",
                "timestamp": f"2026-11-{20 + index}T10:00:00Z",
            },
            ensure_ascii=False,
        )
        chat.write_bytes((row + "\r\n").encode())
        files.append(str(chat))
    assert main(["scan", *files, "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["chat_count"] == report["prompt_count"] == 3
    (finding,) = report["findings"]
    assert finding["chat_count"] == 3


def test_export_writes_a_portable_skill_once(tmp_path, capsys):
    source = tmp_path / "instructions.md"
    source.write_text(
        "## Instructions\n\nVerify the change list before drafting notes.", encoding="utf-8"
    )
    args = [
        "export",
        "--name",
        "public-changelog",
        "--description",
        'Draft release notes: explain each "what changed" item.',
        "--instructions-file",
        str(source),
        "--output-dir",
        str(tmp_path / "drafts"),
    ]
    assert main(args) == 0
    destination = Path(capsys.readouterr().out.strip())
    assert destination == tmp_path / "drafts/public-changelog/SKILL.md"
    original = destination.read_text(encoding="utf-8")
    _, frontmatter, body = original.split("---", 2)
    assert yaml.safe_load(frontmatter) == {
        "name": "public-changelog",
        "description": 'Draft release notes: explain each "what changed" item.',
    }
    assert "Verify the change list" in body
    assert main(args) == 2
    assert destination.read_text(encoding="utf-8") == original


def test_scan_rejects_missing_file(tmp_path, capsys):
    assert main(["scan", str(tmp_path / "missing.txt"), "--json"]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "regular file" in output.err
