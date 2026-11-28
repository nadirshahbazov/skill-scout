"""Bounded, in-memory browser sessions and review transitions."""

import hmac
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from .drafts import SkillDraft, draft_for_finding


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Review:
    status: str
    draft: SkillDraft | None = None

    def public(self) -> dict:
        return {
            "status": self.status,
            "draft": self.draft.model_dump() if self.draft else None,
        }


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
            session.report = report
            finding_ids = {finding["id"] for finding in report["findings"]}
            session.reviews = {
                identity: review
                for identity, review in session.reviews.items()
                if identity in finding_ids
            }
            return session.public()

    def clear(self, session_id: str, token: str) -> dict:
        with self.lock:
            session = self._authorize(session_id, token)
            session.report = None
            session.reviews.clear()
            session.revision += 1
            return session.public()

    def _finding(self, session: Session, identity: str) -> dict:
        findings = session.report["findings"] if session.report else []
        for finding in findings:
            if finding["id"] == identity:
                return finding
        raise ApiError(404, "UNKNOWN_FINDING", "This finding is no longer in the current report.")

    def review(
        self,
        session_id: str,
        token: str,
        identity: str,
        action: str,
        draft: SkillDraft | None = None,
        *,
        revision: int | None = None,
    ) -> dict:
        with self.lock:
            session = self._authorize(session_id, token)
            if revision is not None and session.revision != revision:
                raise ApiError(
                    409, "REVIEW_SUPERSEDED", "The current report changed. Open its draft again."
                )
            finding = self._finding(session, identity)
            previous = session.reviews.get(identity)
            if action == "dismiss":
                session.reviews[identity] = Review(
                    "dismissed", previous.draft if previous else None
                )
            elif action == "restore":
                if previous and previous.draft:
                    session.reviews[identity] = Review("draft", previous.draft)
                else:
                    session.reviews.pop(identity, None)
            elif action == "draft":
                if previous and previous.status == "dismissed":
                    raise ApiError(
                        409, "FINDING_DISMISSED", "Restore this finding before editing a draft."
                    )
                saved = (
                    draft or (previous.draft if previous else None) or draft_for_finding(finding)
                )
                session.reviews[identity] = Review("draft", saved)
            else:
                raise ValueError("Unknown review action.")
            session.revision += 1
            return session.public()

    def draft(self, session_id: str, token: str, identity: str) -> SkillDraft:
        with self.lock:
            session = self._authorize(session_id, token)
            self._finding(session, identity)
            review = session.reviews.get(identity)
            if not review or review.status != "draft" or review.draft is None:
                raise ApiError(
                    409, "DRAFT_REQUIRED", "Save a draft for this finding before downloading it."
                )
            return review.draft
