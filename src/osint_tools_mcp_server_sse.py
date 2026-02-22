#!/usr/bin/env python3
"""
OSINT Tools MCP Server - SSE Transport with API Key Authentication

Runs the MCP server over HTTP with Server-Sent Events (SSE) transport,
secured with Bearer token (API key) authentication.

Set the API key via the MCP_API_KEY environment variable.
Clients must send: Authorization: Bearer <your-api-key>
"""

import os
import sys
import logging
from functools import wraps

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount
import uvicorn

from osint_tools_mcp_server import (
    handle_sherlock,
    handle_holehe,
    handle_spiderfoot,
    handle_ghunt,
    handle_maigret,
    handle_theharvester,
    handle_blackbird,
)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger("osint-mcp-sse")

# ---------------------------------------------------------------------------
# API Key from environment
# ---------------------------------------------------------------------------
API_KEY = os.environ.get("MCP_API_KEY", "")
if not API_KEY:
    logger.warning(
        "MCP_API_KEY is not set! The server will reject ALL requests. "
        "Set MCP_API_KEY environment variable to enable access."
    )

# ---------------------------------------------------------------------------
# Authentication middleware
# ---------------------------------------------------------------------------

# Paths that must be accessible without auth (health check, etc.)
PUBLIC_PATHS = {"/health"}


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """Validates Bearer token against the configured MCP_API_KEY."""

    async def dispatch(self, request: Request, call_next):
        if request.url.path in PUBLIC_PATHS:
            return await call_next(request)

        if not API_KEY:
            return JSONResponse(
                {"error": "Server API key not configured"}, status_code=503
            )

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                {"error": "Missing or malformed Authorization header. Use: Bearer <api-key>"},
                status_code=401,
            )

        token = auth_header[len("Bearer "):]
        if token != API_KEY:
            return JSONResponse({"error": "Invalid API key"}, status_code=403)

        return await call_next(request)


# ---------------------------------------------------------------------------
# MCP Server definition (using the official Python MCP SDK)
# ---------------------------------------------------------------------------
mcp = FastMCP(
    "osint-tools-mcp-server",
    host="0.0.0.0",
    port=int(os.environ.get("MCP_PORT", "8085")),
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "osint.uploda.xyz",
            "osint.uploda.xyz:*",
            "127.0.0.1:*",
            "localhost:*",
        ],
        allowed_origins=[
            "https://osint.uploda.xyz",
            "http://127.0.0.1:*",
            "http://localhost:*",
        ],
    ),
)


# --- Tool registrations ---------------------------------------------------

@mcp.tool()
async def sherlock_username_search(
    username: str,
    timeout: int = 10000,
    sites: list[str] | None = None,
    output_format: str = "csv",
) -> str:
    """Search for username across 399+ social media platforms and websites."""
    import json
    result = await handle_sherlock({
        "username": username,
        "timeout": timeout,
        "sites": sites or [],
        "output_format": output_format,
    })
    return json.dumps(result, indent=2)


@mcp.tool()
async def holehe_email_search(
    email: str,
    only_used: bool = True,
    timeout: int = 10000,
) -> str:
    """Check if email is registered on 120+ platforms."""
    import json
    result = await handle_holehe({
        "email": email,
        "only_used": only_used,
        "timeout": timeout,
    })
    return json.dumps(result, indent=2)


@mcp.tool()
async def spiderfoot_scan(target: str) -> str:
    """Comprehensive OSINT scan - auto-detects target type (IP, domain, email, phone, username, etc.)."""
    import json
    result = await handle_spiderfoot({"target": target})
    return json.dumps(result, indent=2)


@mcp.tool()
async def ghunt_google_search(
    identifier: str,
    timeout: int = 10000,
) -> str:
    """Search for Google account information using email address or Google ID."""
    import json
    result = await handle_ghunt({
        "identifier": identifier,
        "timeout": timeout,
    })
    return json.dumps(result, indent=2)


@mcp.tool()
async def maigret_username_search(
    username: str,
    timeout: int = 10000,
) -> str:
    """Search for username across 3000+ sites with detailed analysis and false positive detection."""
    import json
    result = await handle_maigret({
        "username": username,
        "timeout": timeout,
    })
    return json.dumps(result, indent=2)


@mcp.tool()
async def theharvester_domain_search(
    domain: str,
    sources: str = "all",
    limit: int = 500,
) -> str:
    """Gather emails, subdomains, hosts, employee names, open ports and banners from public sources."""
    import json
    result = await handle_theharvester({
        "domain": domain,
        "sources": sources,
        "limit": limit,
    })
    return json.dumps(result, indent=2)


@mcp.tool()
async def blackbird_username_search(
    username: str,
    timeout: int = 10000,
) -> str:
    """Fast OSINT tool to search for accounts by username across 581 sites."""
    import json
    result = await handle_blackbird({
        "username": username,
        "timeout": timeout,
    })
    return json.dumps(result, indent=2)


# ---------------------------------------------------------------------------
# Build the ASGI app: combine auth middleware + MCP SSE app
# ---------------------------------------------------------------------------

def create_app() -> Starlette:
    """Create the Starlette ASGI application with auth middleware and MCP SSE routes."""
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route

    # Get the SSE app from the MCP server
    sse_app = mcp.sse_app()

    async def health(request: Request):
        return PlainTextResponse("ok")

    app = Starlette(
        routes=[
            Route("/health", health),
            Mount("/", app=sse_app),
        ],
        middleware=[Middleware(APIKeyAuthMiddleware)],
    )
    return app


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    host = os.environ.get("MCP_HOST", "0.0.0.0")
    port = int(os.environ.get("MCP_PORT", "8080"))

    logger.info(f"Starting OSINT MCP SSE server on {host}:{port}")
    if API_KEY:
        logger.info("API key authentication is ENABLED")
    else:
        logger.warning("API key authentication is NOT configured — all requests will be rejected")

    app = create_app()
    uvicorn.run(app, host=host, port=port, log_level="info")
