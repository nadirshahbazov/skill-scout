"""Bounded, in-memory browser sessions and review transitions."""

import hmac
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from .drafts import SkillDraft, draft_for_finding


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Review:
    status: Literal["pending", "approved", "rejected"]
    draft: SkillDraft
    revision: int

    def public(self) -> dict:
        return {
            "status": self.status,
            "draft": self.draft.model_dump(),
            "revision": self.revision,
        }


def _superseded() -> ApiError:
    return ApiError(409, "REVIEW_SUPERSEDED", "The review changed. Refresh it and try again.")


@dataclass
class Session:
    id: str
    csrf_token: str
    touched: float
    report: dict | None = None
    reviews: dict[str, Review] = field(default_factory=dict)
    revision: int = 0

    def public(self) -> dict:
        return {
            "report": self.report,
            "reviews": {key: review.public() for key, review in self.reviews.items()},
        }


class Sessions:
    def __init__(
        self,
        *,
        max_sessions: int = 128,
        ttl_seconds: int = 3_600,
        clock: Callable[[], float] = time.monotonic,
    ):
        if min(max_sessions, ttl_seconds) <= 0:
            raise ValueError("Session capacity and inactivity limit must be positive.")
        self.max_sessions = max_sessions
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self.lock = threading.Lock()
        self.entries: dict[str, Session] = {}

    def _expire(self, now: float) -> None:
        for session_id in list(self.entries):
            if now - self.entries[session_id].touched >= self.ttl_seconds:
                del self.entries[session_id]

    def expire(self) -> None:
        with self.lock:
            self._expire(self.clock())

    def open(self, session_id: str | None) -> tuple[str, dict]:
        with self.lock:
            now = self.clock()
            self._expire(now)
            session = self.entries.get(session_id or "")
            if session is None:
                if len(self.entries) >= self.max_sessions:
                    oldest = min(self.entries.values(), key=lambda row: row.touched)
                    del self.entries[oldest.id]
                session = Session(secrets.token_urlsafe(32), secrets.token_urlsafe(32), now)
                self.entries[session.id] = session
            session.touched = now
            return (
                session.id,
                {"csrf_token": session.csrf_token, "state": session.public()},
            )

    def _authorize(self, session_id: str, token: str) -> Session:
        now = self.clock()
        self._expire(now)
        session = self.entries.get(session_id)
        if not session or not hmac.compare_digest(session.csrf_token.encode(), token.encode()):
            raise ApiError(
                403, "INVALID_SESSION", "Open a fresh local session, then try this action again."
            )
        session.touched = now
        return session

    def authorize(self, session_id: str, token: str) -> int:
        with self.lock:
            return self._authorize(session_id, token).revision

    def start_scan(self, session_id: str, token: str) -> int:
        with self.lock:
            session = self._authorize(session_id, token)
            session.revision += 1
            return session.revision

    def finish_scan(self, session_id: str, token: str, revision: int, report: dict) -> dict:
        with self.lock:
            session = self._authorize(session_id, token)
            if session.revision != revision:
                raise ApiError(
                    409, "SCAN_SUPERSEDED", "A newer session action superseded this scan."
                )
            previous_findings = {
                finding["id"]: finding for finding in (session.report or {}).get("findings", [])
            }
            next_revision = session.revision + 1
            updated = {}
            for finding in report["findings"]:
                identity = finding["id"]
                previous = session.reviews.get(identity)
                if previous and previous_findings.get(identity) == finding:
                    updated[identity] = previous
                else:
                    draft = previous.draft if previous else draft_for_finding(finding)
                    updated[identity] = Review("pending", draft, next_revision)
            session.report = report
            session.reviews = updated
            session.revision = next_revision
            return session.public()

    def clear(self, session_id: str, token: str) -> dict:
        with self.lock:
            session = self._authorize(session_id, token)
            session.report = None
            session.reviews.clear()
            session.revision += 1
            return session.public()

    def _current_review(self, session: Session, identity: str, revision: int | None) -> Review:
        review = session.reviews.get(identity)
        if revision is not None and (review is None or review.revision != revision):
            raise _superseded()
        if review is None:
            raise ApiError(
                404, "UNKNOWN_FINDING", "This finding is no longer in the current report."
            )
        return review

    def review(
        self,
        session_id: str,
        token: str,
        identity: str,
        action: Literal["draft", "approve", "reject", "restore"],
        draft: SkillDraft | None = None,
        *,
        revision: int | None = None,
        session_revision: int | None = None,
    ) -> dict:
        with self.lock:
            session = self._authorize(session_id, token)
            if session_revision is not None and session.revision != session_revision:
                raise _superseded()
            previous = self._current_review(session, identity, revision)
            if previous.status == "rejected" and action in {"draft", "approve"}:
                raise ApiError(
                    409,
                    "FINDING_REJECTED",
                    "Restore this suggestion before editing or approving it.",
                )
            status = previous.status
            saved = previous.draft
            if action == "draft" and draft is not None and draft != saved:
                status, saved = "pending", draft
            elif action == "approve":
                status = "approved"
            elif action == "reject":
                status = "rejected"
            elif action == "restore" and status == "rejected":
                status = "pending"
            if status != previous.status or saved != previous.draft:
                session.revision += 1
                session.reviews[identity] = Review(status, saved, session.revision)
            return session.public()

    def draft(
        self,
        session_id: str,
        token: str,
        identity: str,
        *,
        revision: int | None = None,
    ) -> SkillDraft:
        with self.lock:
            session = self._authorize(session_id, token)
            review = self._current_review(session, identity, revision)
            if review.status != "approved":
                raise ApiError(
                    409, "APPROVAL_REQUIRED", "Approve this suggestion before downloading it."
                )
            return review.draft
