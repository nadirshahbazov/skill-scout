"""Run Skill Scout against its actual loopback server in Chromium."""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pytest
import yaml
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


@pytest.fixture
def server(tmp_path):
    log_path = tmp_path / "server.log"
    with log_path.open("wb") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "skill_scout.app:app",
                "--host",
                "127.0.0.1",
                "--port",
                "0",
                "--no-access-log",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline and process.poll() is None:
                text = log_path.read_text(encoding="utf-8", errors="replace")
                listening = re.search(r"Uvicorn running on (http://127\.0\.0\.1:\d+)", text)
                if listening is not None:
                    base_url = listening[1]
                    try:
                        with urlopen(f"{base_url}/healthz", timeout=0.5) as response:
                            if response.status == 200:
                                break
                    except (URLError, TimeoutError):
                        pass
                time.sleep(0.05)
            else:
                pytest.fail(f"Skill Scout server did not start:\n{log_path.read_text()}")
            yield base_url
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def capture(page: Page, filename: str, *, full_page: bool = False) -> None:
    """Save genuine synthetic workflow screenshots only when explicitly requested."""
    destination = os.getenv("SKILL_SCOUT_CAPTURE_DIR")
    if destination:
        folder = Path(destination)
        folder.mkdir(parents=True, exist_ok=True)
        page.screenshot(
            path=folder / filename,
            animations="disabled",
            caret="hide",
            full_page=full_page,
        )


def button(page: Page, label: str):
    return page.get_by_role("button", name=label, exact=True)


def status_tab(page: Page, label: str):
    return page.get_by_role("button", name=re.compile(rf"^{re.escape(label)}(?:\s+\d+)?$"))


def finding(page: Page, title: str):
    heading = page.get_by_role("heading", name=re.compile(title, re.I))
    return page.locator(".finding").filter(has=heading)


def open_evidence(card) -> None:
    details = card.get_by_text("Evidence and examples", exact=True)
    expect(details).to_be_visible()
    details.click()


def test_sample_review_draft_download_and_reset(page, server, tmp_path):
    page.set_viewport_size({"width": 1440, "height": 1000})
    external_requests = []

    def observe_request(request):
        if request.url.startswith(("http://", "https://")) and not request.url.startswith(
            f"{server}/"
        ):
            external_requests.append(request.url)

    page.on("request", observe_request)
    page.goto(server)
    expect(page.get_by_role("heading", level=1)).to_have_text("Find the instructions you repeat.")
    example = button(page, "Use sample chats")
    expect(example).to_be_enabled(timeout=10_000)
    capture(page, "01-start.png")
    example.click()

    changelog = finding(page, "changelog")
    expect(changelog).to_have_count(1)
    expect(changelog).to_contain_text(
        re.compile(r"3\s+(?:distinct\s+)?(?:chats|conversations)", re.I)
    )
    expect(status_tab(page, "To review")).to_have_attribute("aria-pressed", "true")
    expect(changelog.locator(".proposal-brief")).to_have_text(re.compile(r"\S"))
    expect(button(page, "Review suggestion")).to_be_visible()
    open_evidence(changelog)
    expect(
        changelog.get_by_text(re.compile("fictional Orchard Clock release", re.I)).first
    ).to_be_visible()
    expect(changelog).to_contain_text("Chat 01")
    changelog.scroll_into_view_if_needed()
    capture(page, "02-findings.png", full_page=True)

    button(page, "Review suggestion").click()

    name = page.get_by_label("Name", exact=True)
    description = page.get_by_label("Description", exact=True)
    instructions = page.get_by_label("Instructions", exact=True)
    expected_download = button(page, "Export SKILL.md")
    expect(name).to_be_visible()
    expect(name).not_to_have_value("")
    expect(expected_download).to_be_disabled()
    draft_slug = "release-changelog-helper"
    draft_description = "Prepare concise changelog entries from approved release details."
    draft_instructions = (
        "## Procedure\n\nRead the approved release notes. Include a summary and user impact."
    )
    name.fill(draft_slug)
    description.fill(draft_description)
    instructions.fill(draft_instructions)

    def observe_save(route):
        # Verify inputs cannot change while this real save is in flight.
        for field in (name, description, instructions):
            assert field.evaluate("(input) => input.readOnly")
        route.continue_()

    page.route("**/api/findings/*/draft", observe_save, times=1)
    button(page, "Save edits").click()
    expect(button(page, "Approve skill")).to_be_enabled()
    assert not instructions.evaluate("(input) => input.readOnly")
    expect(expected_download).to_be_disabled()
    instructions.scroll_into_view_if_needed()
    capture(page, "03-draft.png")

    button(page, "Approve skill").click()
    expect(status_tab(page, "Approved")).to_have_attribute("aria-pressed", "true")
    expect(expected_download).to_be_enabled()
    instructions.scroll_into_view_if_needed()
    capture(page, "04-approved.png", full_page=True)
    with page.expect_download() as pending:
        expected_download.click()
    download = pending.value
    assert download.suggested_filename == "SKILL.md"
    exported = tmp_path / "SKILL.md"
    download.save_as(exported)
    draft = exported.read_text(encoding="utf-8")
    opening, metadata, body = draft.split("---\n", maxsplit=2)
    assert not opening
    assert yaml.safe_load(metadata) == {"name": draft_slug, "description": draft_description}
    assert body.strip() == draft_instructions
    assert "Orchard Clock" not in draft

    page.reload()
    status_tab(page, "Approved").click()
    button(page, "Review suggestion").click()
    expect(page.get_by_label("Name", exact=True)).to_have_value(draft_slug)
    expect(expected_download).to_be_enabled()

    page.once("dialog", lambda dialog: dialog.accept())
    button(page, "Clear session").click()
    expect(changelog).to_have_count(0)
    expect(example).to_be_enabled()
    state = page.request.get(f"{server}/api/session").json()["state"]
    assert state == {"report": None, "reviews": {}}
    assert not external_requests


def test_reopen_and_approved_edits_require_a_fresh_approval(page, server):
    page.goto(server)
    button(page, "Use sample chats").click()
    button(page, "Review suggestion").click()
    description = page.get_by_label("Description", exact=True)
    expected_download = button(page, "Export SKILL.md")
    reviewed_description = "Explain approved release changes for a public audience."
    description.fill(reviewed_description)
    button(page, "Save edits").click()
    button(page, "Reject suggestion").click()

    expect(status_tab(page, "Rejected")).to_have_attribute("aria-pressed", "true")
    expect(expected_download).to_have_count(0)
    button(page, "Reopen suggestion").click()
    expect(status_tab(page, "To review")).to_have_attribute("aria-pressed", "true")
    expect(description).to_have_value(reviewed_description)
    expect(expected_download).to_be_disabled()

    button(page, "Approve skill").click()
    expect(status_tab(page, "Approved")).to_have_attribute("aria-pressed", "true")
    expect(expected_download).to_be_enabled()
    edited_description = "Explain approved release changes for workspace administrators."
    description.fill(edited_description)
    expect(expected_download).to_be_disabled()
    button(page, "Save edits").click()
    expect(status_tab(page, "To review")).to_have_attribute("aria-pressed", "true")
    expect(description).to_have_value(edited_description)
    expect(expected_download).to_be_disabled()
    button(page, "Approve skill").click()
    expect(status_tab(page, "Approved")).to_have_attribute("aria-pressed", "true")
    expect(expected_download).to_be_enabled()


def test_explicit_file_and_paste_import_at_narrow_width(page, server, tmp_path):
    page.set_viewport_size({"width": 390, "height": 844})
    prompt = (
        "Compare deployment checklists, validation outcomes, stakeholder notices, "
        "rollback preparations, and release tickets."
    )
    malicious = "<img src=x onerror=alert(1)>"
    files = []
    for filename, row in [
        (
            "alpha.jsonl",
            {
                "role": "user",
                "content": f"{prompt} {malicious}",
                "timestamp": "2026-10-12T10:00:00Z",
            },
        ),
        (
            "bravo.jsonl",
            {
                "role": "user",
                "message": {
                    "content": [{"type": "text", "text": f"<user_query>{prompt}</user_query>"}]
                },
                "timestamp": "2026-10-13T10:00:00Z",
            },
        ),
    ]:
        path = tmp_path / filename
        path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        files.append(path)
    text = tmp_path / "charlie.txt"
    text.write_text(f"{prompt.replace('notices', 'notes')} {malicious}", encoding="utf-8")
    files.append(text)
    original = {path: path.read_bytes() for path in files}

    page.goto(server)
    chooser = page.get_by_label("Choose chat files", exact=True)
    pasted = page.get_by_label("Paste a conversation", exact=True)
    expect(chooser).to_be_attached()
    expect(pasted).to_be_visible()
    chooser.set_input_files(files)
    pasted.fill(f"{prompt} For the change review.")
    expect(page.locator(".finding")).to_have_count(0)

    scan = button(page, "Scan chats")
    expect(scan).to_be_enabled()
    scan.focus()
    expect(scan).to_be_focused()
    scan.press("Enter")
    reviewed = finding(page, "deployment")
    expect(reviewed).to_have_count(1)
    expect(reviewed).to_contain_text("Found in 4 distinct chats.")
    open_evidence(reviewed)
    expect(
        reviewed.get_by_text(re.compile("Compare deployment checklists", re.I)).first
    ).to_be_visible()
    expect(reviewed.get_by_text(malicious, exact=False).first).to_be_visible()
    expect(reviewed.locator("img[onerror]")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), (
        "the 390px layout must not overflow horizontally"
    )
    state = page.request.get(f"{server}/api/session").json()["state"]
    assert state["report"]["chat_count"] == state["report"]["prompt_count"] == 4
    assert all(path.name not in json.dumps(state) for path in files)
    assert {path: path.read_bytes() for path in files} == original


def test_invalid_file_keeps_ui_available_for_a_fresh_scan(page, server, tmp_path):
    invalid = tmp_path / "unsupported.pdf"
    invalid.write_text("This file format is outside the scanner contract.", encoding="utf-8")
    page.goto(server)
    page.get_by_label("Choose chat files", exact=True).set_input_files(invalid)
    button(page, "Scan chats").click()

    alert = page.get_by_role("alert")
    expect(alert).to_be_visible()
    expect(alert).to_contain_text(re.compile(r"format|upload|file type|extension|support", re.I))
    expect(page.locator(".finding")).to_have_count(0)

    malformed = tmp_path / "malformed.jsonl"
    malformed.write_text('{"role":"user","content":"synthetic-private-marker"\n', encoding="utf-8")
    page.get_by_label("Choose chat files", exact=True).set_input_files(malformed)
    with page.expect_response(lambda response: response.url == f"{server}/api/scan") as result:
        button(page, "Scan chats").click()
    assert result.value.status == 422
    expect(alert).to_contain_text(re.compile("JSONL|JSON", re.I))
    expect(alert).not_to_contain_text("synthetic-private-marker")

    button(page, "Use sample chats").click()
    expect(alert).not_to_be_visible()
    expect(finding(page, "changelog")).to_have_count(1)
