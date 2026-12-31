from collections import OrderedDict, deque
from math import ceil
from threading import Lock
from time import monotonic

from starlette.responses import JSONResponse


MAX_REQUEST_BODY_SIZE = 1_048_576  # 1 MB

RATE_LIMIT_REQUESTS = 120
RATE_LIMIT_WINDOW_SECONDS = 60
MAX_TRACKED_CLIENTS = 10_000


class RequestSizeLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        content_length = next(
            (
                value.decode("latin-1")
                for name, value in scope["headers"]
                if name.lower() == b"content-length"
            ),
            None
        )

        if content_length is not None:
            try:
                if int(content_length) < 0:
                    raise ValueError

                if int(content_length) > MAX_REQUEST_BODY_SIZE:
                    response = JSONResponse(
                        status_code=413,
                        content={"detail": "Request body exceeds the 1 MB limit"}
                    )
                    await response(scope, receive, send)
                    return
            except ValueError:
                response = JSONResponse(
                    status_code=400,
                    content={"detail": "Invalid Content-Length header"}
                )
                await response(scope, receive, send)
                return

        body = bytearray()

        while True:
            message = await receive()

            if message["type"] == "http.disconnect":
                return

            if message["type"] != "http.request":
                continue

            body.extend(message.get("body", b""))

            if len(body) > MAX_REQUEST_BODY_SIZE:
                response = JSONResponse(
                    status_code=413,
                    content={"detail": "Request body exceeds the 1 MB limit"}
                )
                await response(scope, receive, send)
                return

            if not message.get("more_body", False):
                break

        body_bytes = bytes(body)
        body_sent = False

        async def replay_receive():
            nonlocal body_sent

            if not body_sent:
                body_sent = True
                return {
                    "type": "http.request",
                    "body": body_bytes,
                    "more_body": False
                }

            return await receive()

        await self.app(scope, replay_receive, send)


class RateLimitMiddleware:
    def __init__(self, app):
        self.app = app
        self.clients = OrderedDict()
        self.lock = Lock()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") == "/health":
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        client_ip = client[0] if client else "unknown"
        now = monotonic()

        retry_after = None

        with self.lock:
            requests = self.clients.get(client_ip)

            if requests is None:
                if len(self.clients) >= MAX_TRACKED_CLIENTS:
                    self.clients.popitem(last=False)

                requests = deque()
                self.clients[client_ip] = requests
            else:
                self.clients.move_to_end(client_ip)

            while (
                requests
                and now - requests[0] >= RATE_LIMIT_WINDOW_SECONDS
            ):
                requests.popleft()

            if len(requests) >= RATE_LIMIT_REQUESTS:
                retry_after = max(
                    1,
                    ceil(
                        RATE_LIMIT_WINDOW_SECONDS
                        - (now - requests[0])
                    )
                )
            else:
                requests.append(now)

        if retry_after is not None:
            response = JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Try again later."},
                headers={"Retry-After": str(retry_after)}
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
