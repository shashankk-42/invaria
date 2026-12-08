"""Enforce actual streamed bytes before Starlette spools multipart uploads."""

import asyncio
import time

from starlette.formparsers import MultiPartException
from starlette.responses import JSONResponse

from .config import settings


def is_multipart(content_type):
    return content_type.split(";", 1)[0].strip().lower() == "multipart/form-data"


class RequestLimits:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = scope.get("headers", [])
        content_type = next((value for name, value in headers if name == b"content-type"), b"")
        multipart = scope["method"] == "POST" and scope["path"].rstrip("/") in {"/api/scans", "/api/network-scans"}
        limit = settings.max_request_bytes
        if not (multipart and is_multipart(content_type.decode("latin-1"))):
            limit = min(limit, settings.max_json_bytes)
        lengths = [value for name, value in headers if name == b"content-length"]
        if lengths and (len(lengths) != 1 or not lengths[0].isdigit() or len(lengths[0]) > 20):
            return await JSONResponse({"detail": "Invalid content length."}, status_code=400)(scope, receive, send)
        if lengths and int(lengths[0]) > limit:
            return await JSONResponse({"detail": "Request body exceeds its size limit."}, status_code=413)(scope, receive, send)
        size = 0
        deadline = time.monotonic() + settings.request_body_timeout
        failure = None

        async def bounded_receive():
            nonlocal size, failure
            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                message = await asyncio.wait_for(receive(), timeout=remaining)
            except TimeoutError:
                failure = (408, "Request body timed out.")
                raise MultiPartException(failure[1]) from None
            if message["type"] == "http.request":
                size += len(message.get("body", b""))
                if size > limit:
                    failure = (413, "Request body exceeds its size limit.")
                    raise MultiPartException(failure[1])
            return message

        async def guarded_send(message):
            if failure is None:
                await send(message)

        try:
            await self.app(scope, bounded_receive, guarded_send)
        except MultiPartException:
            if failure is None:
                raise
        if failure:
            await JSONResponse({"detail": failure[1]}, status_code=failure[0])(scope, receive, send)
