"""Bound request costs without relying on client-supplied proxy headers."""
from collections import deque
from math import ceil
from threading import Lock
from time import monotonic

from starlette.responses import JSONResponse

EXPENSIVE = {"/api/dashboard", "/api/bust-map", "/api/bust-map/bbox",
             "/api/history", "/api/predict", "/api/predict-batch",
             "/api/benchmarks", "/api/historical-stats", "/api/analytics", "/api/analytics/summary"}
PREFIXES = ("/api/forecast/", "/api/explain/")
WINDOW_SECONDS = 60


def reject(status, code, message, headers=None):
    return JSONResponse({"detail": {"code": code, "message": message}},
                        status_code=status, headers=headers)


class ForecastRequestLimits:
    def __init__(self, app, *, body_limit, rate_limit):
        if body_limit <= 0 or rate_limit <= 0:
            raise ValueError("Forecast request limits must be positive")
        self.app = app
        self.body_limit = body_limit
        self.rate_limit = rate_limit
        self.requests = deque()
        self.lock = Lock()

    def admit(self):
        # A process-wide budget applies equally behind Render and on localhost.
        # Forwarded headers and peer IPs do not determine eligibility.
        with self.lock:
            now = monotonic()
            while self.requests and now - self.requests[0] >= WINDOW_SECONDS:
                self.requests.popleft()
            if len(self.requests) >= self.rate_limit:
                return max(1, ceil(self.requests[0] + WINDOW_SECONDS - now))
            self.requests.append(now)
            return 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] == "OPTIONS":
            await self.app(scope, receive, send)
            return
        path = scope["path"].rstrip("/")
        if path not in EXPENSIVE and not path.startswith(PREFIXES):
            await self.app(scope, receive, send)
            return
        retry = self.admit()
        if retry:
            await reject(429, "rate_limit_exceeded", "Forecast request limit reached. Try again shortly.",
                         {"Retry-After": str(retry)})(scope, receive, send)
            return
        if scope["method"] == "POST":
            too_large = reject(413, "request_too_large", "The forecast request body exceeds the size limit.")
            for name, value in scope["headers"]:
                if name == b"content-length" and value.isdigit():
                    length = value.lstrip(b"0")
                    cap = str(self.body_limit).encode("ascii")
                    if len(length) > len(cap) or (len(length) == len(cap) and length > cap):
                        await too_large(scope, receive, send)
                        return
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > self.body_limit:
                    await too_large(scope, receive, send)
                    return
                body.extend(chunk)
                if not message.get("more_body"):
                    break
            original_receive = receive

            async def replay_body():
                nonlocal body
                if body is None:
                    return await original_receive()
                payload = bytes(body)
                body = None
                return {"type": "http.request", "body": payload, "more_body": False}

            receive = replay_body
        await self.app(scope, receive, send)
