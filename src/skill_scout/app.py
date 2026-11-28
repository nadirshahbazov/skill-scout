"""Local FastAPI application for scanning and reviewing Skill Scout findings."""

import asyncio
import json
from contextlib import asynccontextmanager, suppress
from importlib.metadata import version
from pathlib import Path
from threading import BoundedSemaphore
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.requests import ClientDisconnect

from .demo import demo_files
from .drafts import SkillDraft, render_skill
from .multipart import MAX_BODY_BYTES, read_uploads
from .review import ApiError, Sessions
from .scanner import InputError, scan_files

COOKIE_NAME = "skill_scout_session"
CSRF_HEADER = "X-CSRF-Token"
REVIEW_REVISION_HEADER = "X-Review-Revision"
STATIC = Path(__file__).resolve().parent / "static"
MAX_DRAFT_BODY = 160_000
LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}
HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
        "form-action 'self'"
    ),
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


def _error(error: ApiError) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": error.code, "message": error.message}}, status_code=error.status
    )


def _address(value: str, default_port: int) -> tuple[str, int] | None:
    if not value or any(char.isspace() or char in "@%\\/?#" for char in value):
        return None
    try:
        address = urlsplit(f"//{value}")
        port = default_port if address.port is None else address.port
        if address.hostname in LOCAL_HOSTS and 1 <= port <= 65_535:
            return address.hostname, port
    except ValueError:
        pass
    return None


def _check_browser(scope: dict, headers: Headers) -> None:
    scheme = scope["scheme"]
    default_port = 443 if scheme == "https" else 80
    hosts = headers.getlist("host")
    address = _address(hosts[0], default_port) if len(hosts) == 1 else None
    if address is None:
        raise ApiError(403, "INVALID_HOST", "Open Skill Scout using its local loopback address.")

    origins = headers.getlist("origin")
    if origins:
        try:
            parsed = urlsplit(origins[0])
            origin = _address(parsed.netloc, default_port)
        except ValueError:
            parsed, origin = None, None
        if (
            len(origins) != 1
            or parsed is None
            or parsed.scheme != scheme
            or parsed.path
            or parsed.query
            or parsed.fragment
            or origin != address
        ):
            raise ApiError(403, "INVALID_ORIGIN", "Use the Skill Scout page on this same address.")
    fetch_site = headers.get("sec-fetch-site")
    if scope["path"].startswith("/api/") and fetch_site not in {None, "same-origin"}:
        if fetch_site != "none" or scope["method"] not in {"GET", "HEAD"}:
            raise ApiError(403, "INVALID_ORIGIN", "Use the Skill Scout page on this same address.")

    content_length = headers.getlist("content-length")
    if content_length:
        if len(content_length) != 1 or not (
            content_length[0].isascii() and content_length[0].isdigit()
        ):
            raise ApiError(400, "INVALID_BODY", "The request body length is invalid.")
        if len(content_length[0]) > 12 or int(content_length[0]) > MAX_BODY_BYTES:
            raise ApiError(413, "INPUT_TOO_LARGE", "The request exceeds the upload size limit.")


class LocalBrowser:
    """Restrict browser requests to the same loopback address and add security headers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secured(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for key, value in HEADERS.items():
                    headers[key] = value
            await send(message)

        try:
            _check_browser(scope, Headers(scope=scope))
        except ApiError as error:
            await _error(error)(scope, receive, secured)
            return
        await self.app(scope, receive, secured)


def _credentials(request: Request) -> tuple[str, str]:
    return request.cookies.get(COOKIE_NAME, ""), request.headers.get(CSRF_HEADER, "")


def _review_revision(request: Request, *, required: bool = False) -> int | None:
    values = request.headers.getlist(REVIEW_REVISION_HEADER)
    if not values:
        if required:
            raise ApiError(400, "REVIEW_REVISION_REQUIRED", "Provide the current review revision.")
        return None
    value = values[0]
    if (
        len(values) != 1
        or len(value) > 19
        or not value.isascii()
        or not value.isdigit()
        or int(value) == 0
    ):
        raise ApiError(400, "INVALID_REVIEW_REVISION", "Provide one positive review revision.")
    return int(value)


async def _draft_body(request: Request) -> SkillDraft | None:
    payload = bytearray()
    try:
        async for chunk in request.stream():
            if len(payload) + len(chunk) > MAX_DRAFT_BODY:
                raise ApiError(413, "INPUT_TOO_LARGE", "The draft exceeds the text size limit.")
            payload.extend(chunk)
    except ClientDisconnect:
        raise ApiError(400, "INVALID_BODY", "Send the draft as a JSON object.") from None
    if not payload:
        return None
    if (
        request.headers.get("content-type", "").partition(";")[0].strip().lower()
        != "application/json"
    ):
        raise ApiError(415, "INVALID_CONTENT_TYPE", "Send the draft as application/json.")
    try:
        data = json.loads(payload)
    except (ValueError, RecursionError):
        raise ApiError(400, "INVALID_BODY", "Send the draft as a JSON object.") from None
    if data == {}:
        return None
    try:
        return SkillDraft.model_validate(data)
    except ValidationError:
        raise ApiError(
            422,
            "INVALID_DRAFT",
            "Use a lowercase hyphenated name, a one-line description and bounded Markdown instructions.",
        ) from None


def create_app(sessions: Sessions | None = None) -> FastAPI:
    """Build an isolated app instance without loading files from a home directory."""
    sessions = sessions or Sessions()
    scan_slots = BoundedSemaphore(4)

    async def reap_sessions():
        while True:
            await asyncio.sleep(60)
            sessions.expire()

    @asynccontextmanager
    async def lifespan(_app):
        task = asyncio.create_task(reap_sessions())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    application = FastAPI(
        title="Skill Scout",
        version=version("skill-scout"),
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    application.add_middleware(LocalBrowser)
    application.mount("/static", StaticFiles(directory=STATIC, check_dir=False), name="static")

    @application.exception_handler(ApiError)
    async def report_error(_request, error):
        return _error(error)

    @application.exception_handler(HTTPException)
    async def http_error(_request, error):
        return _error(ApiError(error.status_code, "HTTP_ERROR", "This local route is unavailable."))

    @application.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html", media_type="text/html")

    @application.get("/healthz")
    def health():
        return {"status": "ok"}

    @application.get("/api/session")
    def session(request: Request):
        identity, state = sessions.open(request.cookies.get(COOKIE_NAME))
        response = JSONResponse(state)
        response.set_cookie(
            COOKIE_NAME,
            identity,
            httponly=True,
            secure=request.url.scheme == "https",
            samesite="strict",
            path="/",
        )
        return response

    async def scan(request: Request, *, built_in: bool):
        identity, token = _credentials(request)
        sessions.authorize(identity, token)
        if not scan_slots.acquire(blocking=False):
            raise ApiError(429, "SCAN_BUSY", "Local scans are busy. Try again shortly.")
        try:
            revision = sessions.start_scan(identity, token)
            if built_in:
                sources = demo_files()
            else:
                try:
                    async with asyncio.timeout(30):
                        sources = await read_uploads(request)
                except TimeoutError:
                    raise ApiError(
                        408, "UPLOAD_TIMEOUT", "The upload took too long. Try again."
                    ) from None
            try:
                report = await run_in_threadpool(scan_files, sources)
            except InputError as error:
                raise ApiError(422, "INVALID_TRANSCRIPT", str(error)) from None
            finally:
                sources.clear()
            return sessions.finish_scan(identity, token, revision, report)
        finally:
            scan_slots.release()

    @application.post("/api/demo")
    async def demo(request: Request):
        return await scan(request, built_in=True)

    @application.post("/api/scan")
    async def analyze(request: Request):
        return await scan(request, built_in=False)

    @application.post("/api/findings/{identity}/approve")
    def approve(identity: str, request: Request):
        revision = _review_revision(request, required=True)
        return sessions.review(*_credentials(request), identity, "approve", revision=revision)

    @application.post("/api/findings/{identity}/reject")
    def reject(identity: str, request: Request):
        revision = _review_revision(request, required=True)
        return sessions.review(*_credentials(request), identity, "reject", revision=revision)

    @application.post("/api/findings/{identity}/dismiss")
    def dismiss(identity: str, request: Request):
        return sessions.review(
            *_credentials(request), identity, "reject", revision=_review_revision(request)
        )

    @application.post("/api/findings/{identity}/restore")
    def restore(identity: str, request: Request):
        return sessions.review(
            *_credentials(request), identity, "restore", revision=_review_revision(request)
        )

    @application.post("/api/findings/{identity}/draft")
    async def draft(identity: str, request: Request):
        credentials = _credentials(request)
        session_revision = sessions.authorize(*credentials)
        revision = _review_revision(request)
        draft = await _draft_body(request)
        return sessions.review(
            *credentials,
            identity,
            "draft",
            draft,
            revision=revision,
            session_revision=session_revision,
        )

    @application.post("/api/findings/{identity}/export")
    def export(identity: str, request: Request):
        saved = sessions.draft(*_credentials(request), identity, revision=_review_revision(request))
        return Response(
            render_skill(saved),
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="SKILL.md"'},
        )

    @application.delete("/api/state")
    def clear(request: Request):
        return sessions.clear(*_credentials(request))

    return application


app = create_app()
