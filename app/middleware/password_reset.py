"""Gate business routes while a local password reset is required."""

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse


_ALLOWED_PATHS = {
    "/health",
    "/favicon.ico",
    "/login",
    "/login/azure",
    "/api/auth/local-login",
    "/api/auth/change-password",
    "/logout",
}
_ALLOWED_PREFIXES = ("/static/",)


def _is_allowed_reset_path(path: str) -> bool:
    return path in _ALLOWED_PATHS or any(path.startswith(prefix) for prefix in _ALLOWED_PREFIXES)


class PasswordResetRequiredMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        session = request.scope.get("session") or {}
        if not session.get("password_reset_required") or _is_allowed_reset_path(request.url.path):
            return await call_next(request)

        if request.url.path.startswith("/api/") or request.method not in {"GET", "HEAD"}:
            return JSONResponse(
                status_code=403,
                content={
                    "detail": "Password change required before continuing.",
                    "code": "PASSWORD_RESET_REQUIRED",
                },
            )

        return RedirectResponse("/login?password_reset=required", status_code=303)
