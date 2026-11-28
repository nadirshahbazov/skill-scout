"""Exercise local session safety, no-retention behavior and review transitions."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from skill_scout.app import COOKIE_NAME, CSRF_HEADER, create_app
from skill_scout.inputs import MAX_FILE_BYTES
from skill_scout.review import Sessions

LOOPBACK = "http://127.0.0.1:8765"
EMPTY = {"report": None, "reviews": {}}


def session(client):
    result = client.get("/api/session")
    assert result.status_code == 200
    return {CSRF_HEADER: result.json()["csrf_token"]}


def demo(client, csrf):
    result = client.post("/api/demo", headers=csrf)
    assert result.status_code == 200, result.text
    return result.json()


def finding(client, csrf):
    state = demo(client, csrf)
    cluster = next(item for item in state["report"]["findings"] if item["kind"] == "request")
    return f"/api/findings/{cluster['id']}"


def test_saved_draft_export_requires_session_and_review():
    with TestClient(create_app(), base_url=LOOPBACK) as client:
        csrf = session(client)
        route = finding(client, csrf)

        assert client.post(f"{route}/export", headers=csrf).status_code == 409
        proposed = client.post(f"{route}/draft", json={}, headers=csrf)
        assert proposed.status_code == 200
        key = route.rsplit("/", 1)[1]
        generated = proposed.json()["reviews"][key]["draft"]
        assert generated["name"]
        assert "Procedure" in generated["instructions"]

        edited = {
            "name": "public-change-notes",
            "description": 'Draft notes for "Clock & Leaf": a public release',
            "instructions": "# Draft notes\n\nUse the supplied changes and intended audience.",
        }
        invalid = client.post(f"{route}/draft", json={**edited, "name": "../escape"}, headers=csrf)
        assert invalid.status_code == 422
        assert invalid.json()["error"]["code"] == "INVALID_DRAFT"
        draft = client.post(f"{route}/draft", json=edited, headers=csrf)
        assert draft.json()["reviews"][key] == {"status": "draft", "draft": edited}

        exported = client.post(f"{route}/export", headers=csrf)
        assert exported.status_code == 200
        assert exported.headers["content-disposition"] == 'attachment; filename="SKILL.md"'
        assert exported.headers["content-type"] == "text/markdown; charset=utf-8"
        assert exported.text.startswith('---\nname: "public-change-notes"\ndescription: "')
        header, body = exported.text.removeprefix("---\n").split("\n---\n\n", 1)
        assert json.loads(header.split("description: ", 1)[1]) == edited["description"]
        assert body == edited["instructions"] + "\n"

        dismissed = client.post(f"{route}/dismiss", headers=csrf)
        assert dismissed.json()["reviews"][key] == {"status": "dismissed", "draft": edited}
        assert client.post(f"{route}/export", headers=csrf).status_code == 409
        assert demo(client, csrf)["reviews"][key] == {"status": "dismissed", "draft": edited}
        assert client.post(f"{route}/draft", json={}, headers=csrf).status_code == 409
        restored = client.post(f"{route}/restore", headers=csrf)
        assert restored.json()["reviews"][key] == {"status": "draft", "draft": edited}
        assert client.post(f"{route}/export", headers=csrf).text == exported.text

        cleared = client.delete("/api/state", headers=csrf)
        assert cleared.json() == EMPTY
        assert client.get("/api/session").json()["state"] == EMPTY
        assert client.post(f"{route}/export", headers=csrf).status_code == 404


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
