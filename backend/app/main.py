"""Malar Silks Internal Retail Management & Intelligence System — FastAPI entry point."""

from __future__ import annotations

import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from app.config import get_settings
from app.routers import (
    audit,
    auth,
    bills,
    comparisons,
    customers,
    dashboard,
    health,
    inventory,
    sales,
    settings as settings_router,
    users,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("malar_silks")

cfg = get_settings()

app = FastAPI(
    title="Malar Silks Internal Management API",
    version="1.0.0",
    docs_url="/api/docs" if cfg.environment == "development" else None,
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cfg.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "Authorization"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/auth") else response.headers.get("Cache-Control", "private, max-age=0")
    return response


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled backend error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "An internal server error occurred."})


@app.get("/", include_in_schema=False)
def root(request: Request):
    accept = request.headers.get("accept", "")
    if "application/json" in accept and "text/html" not in accept:
        return {
            "service": "Malar Silks Internal Management API",
            "version": "1.0.0",
            "status": "online",
            "health": "/api/health",
            "docs": "/api/docs" if cfg.environment == "development" else None,
            "web_app": "http://127.0.0.1:3000",
        }
    docs_link = (
        '<a class="btn secondary" href="/api/docs">API Docs</a>'
        if cfg.environment == "development"
        else ""
    )
    return HTMLResponse(
        f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Malar Silks API</title>
  <style>
    body {{
      margin: 0; min-height: 100vh; display: flex; align-items: center; justify-content: center;
      background: #FBF8F3; color: #241413; font-family: system-ui, -apple-system, sans-serif;
    }}
    .card {{
      background: #fff; border: 1px solid #E7DED2; border-top: 4px solid #7A1316;
      border-radius: 14px; padding: 36px 40px; max-width: 460px; width: 90%;
      box-shadow: 0 10px 30px rgba(77,9,11,0.08); text-align: center;
    }}
    .pill {{
      display: inline-block; background: #EAF5F0; color: #1F6B4E; border: 1px solid #C9E3D7;
      border-radius: 999px; padding: 4px 12px; font-size: 12px; font-weight: 600;
    }}
    h1 {{ margin: 16px 0 6px; font-size: 24px; color: #7A1316; }}
    p {{ margin: 0 0 24px; font-size: 13.5px; color: #6B5A57; line-height: 1.5; }}
    .actions {{ display: flex; gap: 10px; justify-content: center; flex-wrap: wrap; }}
    .btn {{
      text-decoration: none; padding: 9px 16px; border-radius: 8px; font-size: 13px; font-weight: 600;
    }}
    .primary {{ background: #7A1316; color: #fff; }}
    .secondary {{ background: #FDF3E6; color: #9E5B13; border: 1px solid #EDD2AE; }}
  </style>
</head>
<body>
  <div class="card">
    <span class="pill">● API Online &amp; Read-Only ERP Ready</span>
    <h1>Malar Silks Backend API</h1>
    <p>FastAPI server is running on port 8000.<br/>Open the web portal on port 3000 to sign in.</p>
    <div class="actions">
      <a class="btn primary" href="http://127.0.0.1:3000">Open Web App</a>
      <a class="btn secondary" href="/api/health">Health Status</a>
      {docs_link}
    </div>
  </div>
</body>
</html>"""
    )


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(sales.router)
app.include_router(inventory.router)
app.include_router(customers.router)
app.include_router(bills.router)
app.include_router(comparisons.router)
app.include_router(users.router)
app.include_router(audit.router)
app.include_router(settings_router.router)
