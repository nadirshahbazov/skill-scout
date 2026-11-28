"""Stream bounded multipart transcript uploads entirely through memory."""

from dataclasses import dataclass, field

from fastapi import Request
from python_multipart import MultipartParser
from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import parse_options_header
from starlette.requests import ClientDisconnect

from .inputs import MAX_FILE_BYTES, MAX_FILES, MAX_TOTAL_BYTES
from .review import ApiError

MAX_BODY_BYTES = MAX_TOTAL_BYTES + 512 * 1_024
MAX_HEADER_BYTES = 4_096


def _too_large() -> ApiError:
    return ApiError(
        413,
        "INPUT_TOO_LARGE",
        "Supply up to 32 transcripts, up to 1 MiB each and 8 MiB total.",
    )


def _invalid() -> ApiError:
    return ApiError(400, "INVALID_UPLOAD", "Upload transcripts through the local scan form.")


@dataclass
class Uploads:
    files: list[tuple[str, bytes]] = field(default_factory=list)
    data: bytearray = field(default_factory=bytearray)
    header_key: bytearray = field(default_factory=bytearray)
    header_value: bytearray = field(default_factory=bytearray)
    headers: dict[bytes, bytes] = field(default_factory=dict)
    filename: str = ""
    part: bytes = b""
    seen_paste: bool = False
    number_of_files: int = 0
    payload_bytes: int = 0
    header_bytes: int = 0
    complete: bool = False

    def begin_part(self) -> None:
        self.headers.clear()
        self.data.clear()
        self.header_key.clear()
        self.header_value.clear()
        self.header_bytes = 0
        self.part = b""

    def _add_header(self, target: bytearray, data: bytes, start: int, stop: int) -> None:
        self.header_bytes += stop - start
        if self.header_bytes > MAX_HEADER_BYTES:
            raise _invalid()
        target.extend(data[start:stop])

    def read_header_key(self, data: bytes, start: int, stop: int) -> None:
        self._add_header(self.header_key, data, start, stop)

    def read_header_value(self, data: bytes, start: int, stop: int) -> None:
        self._add_header(self.header_value, data, start, stop)

    def add_header(self) -> None:
        key = bytes(self.header_key).lower()
        if not key or key in self.headers:
            raise _invalid()
        self.headers[key] = bytes(self.header_value)
        self.header_key.clear()
        self.header_value.clear()

    def finish_headers(self) -> None:
        disposition, options = parse_options_header(self.headers.get(b"content-disposition"))
        if disposition != b"form-data":
            raise _invalid()
        self.part = options.get(b"name", b"")
        filename = options.get(b"filename")
        if self.part == b"files" and filename:
            self.number_of_files += 1
            if self.number_of_files > MAX_FILES:
                raise _too_large()
            try:
                self.filename = filename.decode("utf-8")
            except UnicodeDecodeError:
                raise _invalid() from None
        elif self.part == b"pasted" and filename is None and not self.seen_paste:
            self.seen_paste = True
            self.filename = "pasted.txt"
        else:
            raise _invalid()

    def add_data(self, data: bytes, start: int, stop: int) -> None:
        size = stop - start
        self.payload_bytes += size
        if len(self.data) + size > MAX_FILE_BYTES or self.payload_bytes > MAX_TOTAL_BYTES:
            raise _too_large()
        self.data.extend(data[start:stop])

    def finish_part(self) -> None:
        if self.part == b"files" or self.data.strip():
            self.files.append((self.filename, bytes(self.data)))
            if len(self.files) > MAX_FILES:
                raise _too_large()
        self.data.clear()

    def end(self) -> None:
        self.complete = True


async def read_uploads(request: Request) -> list[tuple[str, bytes]]:
    content_type, parameters = parse_options_header(request.headers.get("content-type"))
    boundary = parameters.get(b"boundary")
    if content_type != b"multipart/form-data" or not boundary or len(boundary) > 70:
        raise ApiError(415, "INVALID_CONTENT_TYPE", "Use multipart form data to submit a scan.")
    uploads = Uploads()
    parser = MultipartParser(
        boundary,
        {
            "on_part_begin": uploads.begin_part,
            "on_header_field": uploads.read_header_key,
            "on_header_value": uploads.read_header_value,
            "on_header_end": uploads.add_header,
            "on_headers_finished": uploads.finish_headers,
            "on_part_data": uploads.add_data,
            "on_part_end": uploads.finish_part,
            "on_end": uploads.end,
        },
    )
    received = 0
    try:
        async for chunk in request.stream():
            received += len(chunk)
            if received > MAX_BODY_BYTES:
                raise _too_large()
            parser.write(chunk)
        parser.finalize()
    except (ClientDisconnect, MultipartParseError):
        raise _invalid() from None
    if not uploads.complete:
        raise _invalid()
    if not uploads.files:
        raise ApiError(400, "EMPTY_UPLOAD", "Choose transcript files or paste text to scan.")
    return uploads.files
