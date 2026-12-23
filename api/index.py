"""Vercel serverless FastAPI entrypoint with rewrite-path restoration."""

from urllib.parse import parse_qsl, urlencode

from backend.app.main import app as fastapi_app


class _VercelRewritePathMiddleware:
    """Restore original request path when routed via vercel.json ?__vpath= rewrite."""

    def __init__(self, asgi_app) -> None:
        self._app = asgi_app

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") == "http":
            raw_qs = scope.get("query_string", b"").decode("latin-1")
            if "__vpath=" in raw_qs:
                pairs = parse_qsl(raw_qs, keep_blank_values=True)
                restored_path = None
                remaining = []
                for k, v in pairs:
                    if k == "__vpath" and restored_path is None:
                        restored_path = v
                    else:
                        remaining.append((k, v))
                if restored_path:
                    if not restored_path.startswith("/"):
                        restored_path = "/" + restored_path
                    scope = dict(scope)
                    scope["path"] = restored_path
                    scope["raw_path"] = restored_path.encode("latin-1")
                    scope["query_string"] = urlencode(remaining, doseq=True).encode(
                        "latin-1"
                    )
        await self._app(scope, receive, send)


app = _VercelRewritePathMiddleware(fastapi_app)
