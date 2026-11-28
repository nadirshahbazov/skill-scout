"""Exercise local session safety, no-retention behavior and review transitions."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from skill_scout.app import COOKIE_NAME, CSRF_HEADER, create_app
from skill_scout.inputs import MAX_FILE_BYTES
from skill_scout.review import Sessions

LOOPBACK = "http://127.0.0.1:8765"
EMPTY = {"report": None, "reviews": {}}
REVIEW_REVISION = "X-Review-Revision"
EDITED_DRAFT = {
    "name": "public-change-notes",
    "description": 'Draft notes for "Clock & Leaf": a public release',
    "instructions": "# Draft notes\n\nPrüfe die Änderungen und die vorgesehene Zielgruppe.",
}


def session(client):
    result = client.get("/api/session")
    assert result.status_code == 200
    return {CSRF_HEADER: result.json()["csrf_token"]}


def demo(client, csrf):
    result = client.post("/api/demo", headers=csrf)
    assert result.status_code == 200, result.text
    return result.json()


def demo_request(client, csrf):
    state = demo(client, csrf)
    cluster = next(item for item in state["report"]["findings"] if item["kind"] == "request")
    identity = cluster["id"]
    return identity, state["reviews"][identity]


def at_revision(csrf, revision):
    return {**csrf, REVIEW_REVISION: str(revision)}


def expect_error(response, status, code):
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code


def test_changed_draft_requires_new_approval_and_exports_exact_saved_text():
    with TestClient(create_app(), base_url=LOOPBACK) as client:
        csrf = session(client)
        key, pending = demo_request(client, csrf)
        route = f"/api/findings/{key}"
        assert pending["status"] == "pending"
        assert type(pending["revision"]) is int and pending["revision"] > 0
        assert pending["draft"]["name"]
        assert "Procedure" in pending["draft"]["instructions"]
        expect_error(client.post(f"{route}/export", headers=csrf), 409, "APPROVAL_REQUIRED")

        invalid = client.post(
            f"{route}/draft",
            json={**EDITED_DRAFT, "name": "../escape"},
            headers=at_revision(csrf, pending["revision"]),
        )
        expect_error(invalid, 422, "INVALID_DRAFT")
        approved = client.post(f"{route}/approve", headers=at_revision(csrf, pending["revision"]))
        assert approved.status_code == 200, approved.text
        first_approval = approved.json()["reviews"][key]
        assert first_approval["status"] == "approved"
        assert first_approval["draft"] == pending["draft"]
        assert first_approval["revision"] > pending["revision"]
        original_export = client.post(f"{route}/export", headers=csrf)
        assert original_export.status_code == 200

        unchanged = client.post(
            f"{route}/draft",
            json=first_approval["draft"],
            headers=at_revision(csrf, first_approval["revision"]),
        )
        assert unchanged.status_code == 200, unchanged.text
        assert unchanged.json()["reviews"][key] == first_approval

        saved = client.post(
            f"{route}/draft",
            json=EDITED_DRAFT,
            headers=at_revision(csrf, first_approval["revision"]),
        )
        assert saved.status_code == 200, saved.text
        edited = saved.json()["reviews"][key]
        assert edited["status"] == "pending"
        assert edited["draft"] == EDITED_DRAFT
        assert edited["revision"] > first_approval["revision"]
        expect_error(
            client.post(f"{route}/export", headers=at_revision(csrf, first_approval["revision"])),
            409,
            "REVIEW_SUPERSEDED",
        )
        expect_error(client.post(f"{route}/export", headers=csrf), 409, "APPROVAL_REQUIRED")

        approved = client.post(f"{route}/approve", headers=at_revision(csrf, edited["revision"]))
        assert approved.status_code == 200, approved.text
        approved_edit = approved.json()["reviews"][key]
        assert approved_edit["status"] == "approved"
        exported = client.post(
            f"{route}/export", headers=at_revision(csrf, approved_edit["revision"])
        )
        assert exported.status_code == 200
        assert exported.headers["content-disposition"] == 'attachment; filename="SKILL.md"'
        assert exported.headers["content-type"] == "text/markdown; charset=utf-8"
        assert exported.content != original_export.content
        header, body = exported.text.removeprefix("---\n").split("\n---\n\n", 1)
        name, description = header.splitlines()
        assert json.loads(name.removeprefix("name: ")) == EDITED_DRAFT["name"]
        assert json.loads(description.removeprefix("description: ")) == EDITED_DRAFT["description"]
        assert body == EDITED_DRAFT["instructions"] + "\n"
        assert demo(client, csrf)["reviews"][key] == approved_edit

        cleared = client.delete("/api/state", headers=csrf)
        assert cleared.json() == EMPTY
        assert client.get("/api/session").json()["state"] == EMPTY
        expect_error(client.post(f"{route}/export", headers=csrf), 404, "UNKNOWN_FINDING")


def test_rejection_survives_identical_scan_until_explicit_restore():
    with TestClient(create_app(), base_url=LOOPBACK) as client:
        csrf = session(client)
        key, pending = demo_request(client, csrf)
        route = f"/api/findings/{key}"
        rejected = client.post(f"{route}/reject", headers=at_revision(csrf, pending["revision"]))
        assert rejected.status_code == 200, rejected.text
        decision = rejected.json()["reviews"][key]
        assert decision["status"] == "rejected"
        assert decision["draft"] == pending["draft"]
        assert decision["revision"] > pending["revision"]
        assert demo(client, csrf)["reviews"][key] == decision

        current = at_revision(csrf, decision["revision"])
        assert client.post(f"{route}/draft", json=EDITED_DRAFT, headers=current).status_code == 409
        assert client.post(f"{route}/approve", headers=current).status_code == 409
        expect_error(client.post(f"{route}/export", headers=csrf), 409, "APPROVAL_REQUIRED")
        expect_error(
            client.post(f"{route}/restore", headers=at_revision(csrf, pending["revision"])),
            409,
            "REVIEW_SUPERSEDED",
        )
        assert client.get("/api/session").json()["state"]["reviews"][key] == decision

        restored = client.post(f"{route}/restore", headers=current)
        assert restored.status_code == 200, restored.text
        reopened = restored.json()["reviews"][key]
        assert reopened["status"] == "pending"
        assert reopened["draft"] == decision["draft"]
        assert reopened["revision"] > decision["revision"]
        expect_error(client.post(f"{route}/export", headers=csrf), 409, "APPROVAL_REQUIRED")

        legacy = client.post(f"{route}/dismiss", headers=csrf)
        assert legacy.status_code == 200, legacy.text
        assert legacy.json()["reviews"][key]["status"] == "rejected"


def test_decisions_reject_unauthorized_missing_invalid_stale_and_forward_revisions():
    app = create_app()
    with TestClient(app, base_url=LOOPBACK) as first, TestClient(app, base_url=LOOPBACK) as second:
        csrf = session(first)
        session(second)
        key, pending = demo_request(first, csrf)
        route = f"/api/findings/{key}"
        current = at_revision(csrf, pending["revision"])
        for action in ("approve", "reject"):
            target = f"{route}/{action}"
            expect_error(
                first.post(target, headers={REVIEW_REVISION: str(pending["revision"])}),
                403,
                "INVALID_SESSION",
            )
            expect_error(second.post(target, headers=current), 403, "INVALID_SESSION")
            expect_error(first.post(target, headers=csrf), 400, "REVIEW_REVISION_REQUIRED")
            for invalid in ("not-a-revision", "0", "-1"):
                expect_error(
                    first.post(target, headers=at_revision(csrf, invalid)),
                    400,
                    "INVALID_REVIEW_REVISION",
                )
            expect_error(
                first.post(
                    target, headers=[*current.items(), (REVIEW_REVISION, current[REVIEW_REVISION])]
                ),
                400,
                "INVALID_REVIEW_REVISION",
            )
            expect_error(
                first.post(target, headers=at_revision(csrf, pending["revision"] + 1)),
                409,
                "REVIEW_SUPERSEDED",
            )
        assert first.get("/api/session").json()["state"]["reviews"][key] == pending

        approval = first.post(f"{route}/approve", headers=current)
        assert approval.status_code == 200, approval.text
        approved = approval.json()["reviews"][key]
        expect_error(first.post(f"{route}/reject", headers=current), 409, "REVIEW_SUPERSEDED")
        expect_error(
            first.post(f"{route}/draft", headers=current, json=EDITED_DRAFT),
            409,
            "REVIEW_SUPERSEDED",
        )
        assert first.get("/api/session").json()["state"]["reviews"][key] == approved


@pytest.mark.parametrize("action,decided_status", [("approve", "approved"), ("reject", "rejected")])
def test_rescan_changed_evidence_reopens_review_and_drops_removed_findings(
    monkeypatch, action, decided_status
):
    def finding(identity, phrase, keywords):
        return {
            "id": identity,
            "kind": "request",
            "title": f"Recurring request · {', '.join(keywords)}",
            "chat_count": 3,
            "keywords": keywords,
            "examples": [{"chat": "Chat 01", "text": phrase, "date": "2026-11-26"}],
        }

    stable_id = "request-public-change-notes"
    removed_id = "request-review-glossary"
    first = {
        "chat_count": 6,
        "prompt_count": 6,
        "findings": [
            finding(stable_id, "Draft notes about export filters.", ["notes", "export", "filters"]),
            finding(removed_id, "Review glossary labels.", ["review", "glossary", "labels"]),
        ],
    }
    revised = deepcopy(first)
    revised["findings"] = revised["findings"][:1]
    revised["findings"][0]["examples"][0]["text"] = "Draft notes about revised export filters."
    reports = iter((first, revised))
    monkeypatch.setattr("skill_scout.app.scan_files", lambda _sources: deepcopy(next(reports)))

    with TestClient(create_app(), base_url=LOOPBACK) as client:
        csrf = session(client)
        imported = demo(client, csrf)
        assert set(imported["reviews"]) == {stable_id, removed_id}
        route = f"/api/findings/{stable_id}"
        saved = client.post(f"{route}/draft", json=EDITED_DRAFT, headers=csrf)
        assert saved.status_code == 200, saved.text
        pending = saved.json()["reviews"][stable_id]
        response = client.post(f"{route}/{action}", headers=at_revision(csrf, pending["revision"]))
        assert response.status_code == 200, response.text
        decision = response.json()["reviews"][stable_id]
        assert decision["status"] == decided_status

        rescanned = demo(client, csrf)
        assert set(rescanned["reviews"]) == {stable_id}
        found = rescanned["reviews"][stable_id]
        assert found["status"] == "pending"
        assert found["draft"] == EDITED_DRAFT
        assert found["revision"] > decision["revision"]
        expect_error(
            client.post(f"{route}/approve", headers=at_revision(csrf, decision["revision"])),
            409,
            "REVIEW_SUPERSEDED",
        )
        expect_error(client.post(f"{route}/export", headers=csrf), 409, "APPROVAL_REQUIRED")
        old_removed_revision = imported["reviews"][removed_id]["revision"]
        expect_error(
            client.post(
                f"/api/findings/{removed_id}/approve",
                headers=at_revision(csrf, old_removed_revision),
            ),
            409,
            "REVIEW_SUPERSEDED",
        )
        expect_error(
            client.post(f"/api/findings/{removed_id}/export", headers=csrf),
            404,
            "UNKNOWN_FINDING",
        )


def test_local_host_origin_csrf_and_cookie_isolation():
    app = create_app()
    with TestClient(app, base_url=LOOPBACK) as first, TestClient(app, base_url=LOOPBACK) as second:
        first_session = first.get("/api/session")
        cookie = first_session.headers["set-cookie"]
        assert "HttpOnly" in cookie and "SameSite=strict" in cookie
        assert first_session.headers["cache-control"] == "no-store"
        assert "frame-ancestors 'none'" in first_session.headers["content-security-policy"]
        assert second.get("/api/session").json()["state"] == EMPTY
        csrf = {CSRF_HEADER: first_session.json()["csrf_token"]}
        assert first.post("/api/demo").status_code == 403
        assert second.post("/api/demo", headers=csrf).status_code == 403
        assert (
            first.get("/api/session", headers={"Host": "rebound.example.test"}).status_code == 403
        )
        for origin in (
            "https://foreign.example.test",
            "null",
            "http://localhost:8765",
            "http://127.0.0.1:8766",
        ):
            result = first.post("/api/demo", headers={**csrf, "Origin": origin})
            assert result.status_code == 403
            assert result.json()["error"]["code"] == "INVALID_ORIGIN"
        result = first.post("/api/demo", headers={**csrf, "Sec-Fetch-Site": "same-site"})
        assert result.status_code == 403
        allowed = first.post(
            "/api/demo", headers={**csrf, "Origin": LOOPBACK, "Sec-Fetch-Site": "same-origin"}
        )
        assert allowed.status_code == 200
        assert second.get("/api/session").json()["state"] == EMPTY
        assert first.get("/api/session").json()["state"]["report"]["chat_count"] == 4


def transcript(prompt, assistant_text):
    return "\n".join(
        json.dumps(
            {
                "role": role,
                "message": {"content": [{"type": "text", "text": text}]},
            }
        )
        for role, text in [
            ("user", f"<user_query>{prompt}</user_query>"),
            ("assistant", assistant_text),
        ]
    ).encode()


def test_multipart_scan_accepts_paste_and_preserves_review_on_invalid_inputs():
    prompt = "Draft public changelog notes for the fictional orchard calendar release."
    private_marker = "assistant-only marker qz83z"
    content = transcript(prompt, private_marker)
    second = transcript(
        "Write public changelog notes for the fictional orchard calendar release.", ""
    )
    pasted = "Prepare public changelog notes for the fictional orchard calendar release."
    with TestClient(create_app(), base_url=LOOPBACK) as client:
        csrf = session(client)
        result = client.post(
            "/api/scan",
            headers=csrf,
            files=[
                ("files", ("person-name-first.jsonl", content)),
                ("files", ("person-name-second.jsonl", second)),
                ("pasted", (None, pasted)),
            ],
        )
        assert result.status_code == 200, result.text
        report = result.json()["report"]
        assert report["chat_count"] == 3
        assert any(
            cluster["kind"] == "request" and cluster["chat_count"] == 3
            for cluster in report["findings"]
        )
        assert private_marker not in result.text
        assert "person-name" not in result.text
        assert private_marker not in client.get("/api/session").text

        large = client.post(
            "/api/scan",
            headers=csrf,
            files=[("files", ("large.txt", b"x" * (MAX_FILE_BYTES + 1)))],
        )
        assert large.status_code == 413
        unsupported = client.post(
            "/api/scan", headers=csrf, files=[("files", ("unsupported.exe", b"hello"))]
        )
        assert unsupported.status_code == 422
        malformed = client.post(
            "/api/scan",
            headers={**csrf, "Content-Type": "multipart/form-data; boundary=invalid"},
            content=b"--invalid\r\nContent-Disposition: form-data; name=pasted\r\n\r\nunfinished",
        )
        assert malformed.status_code == 400
        assert client.get("/api/session").json()["state"] == result.json()


def test_inactive_session_and_capacity_are_bounded():
    clock = [10.0]
    sessions = Sessions(max_sessions=1, ttl_seconds=60, clock=lambda: clock[0])
    app = create_app(sessions)
    with TestClient(app, base_url=LOOPBACK) as first, TestClient(app, base_url=LOOPBACK) as second:
        csrf = session(first)
        demo(first, csrf)
        old_id = first.cookies[COOKIE_NAME]
        clock[0] += 60
        assert first.post("/api/demo", headers=csrf).status_code == 403
        assert first.get("/api/session").json()["state"] == EMPTY
        assert first.cookies[COOKIE_NAME] != old_id
        replacement = first.get("/api/session").json()["csrf_token"]
        session(second)
        assert first.post("/api/demo", headers={CSRF_HEADER: replacement}).status_code == 403
        assert len(sessions.entries) == 1


def test_clear_supersedes_in_flight_scan(monkeypatch):
    started = threading.Event()
    proceed = threading.Event()

    def slow_scan(_sources):
        started.set()
        assert proceed.wait(timeout=5)
        return {"chat_count": 0, "prompt_count": 0, "findings": []}

    monkeypatch.setattr("skill_scout.app.scan_files", slow_scan)
    with TestClient(create_app(), base_url=LOOPBACK) as client:
        csrf = session(client)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(client.post, "/api/demo", headers=csrf)
            try:
                assert started.wait(timeout=5)
                assert client.delete("/api/state", headers=csrf).json() == EMPTY
            finally:
                proceed.set()
            assert pending.result(timeout=5).status_code == 409
        assert client.get("/api/session").json()["state"] == EMPTY
