# -*- coding: utf-8 -*-
import os
import sys
import httpx
import anyio
from mcp.server.fastmcp import FastMCP, Image, Context
import base64
from typing import Optional, Dict, Any, Union, Literal
from tools.response_contract import normalize_response

# Create a generic MCP server for interacting with Revit
# Use stateless_http=True and json_response=True for better compatibility
mcp = FastMCP(
    "Revit MCP Server",
    host="127.0.0.1",
    port=8000,
    stateless_http=True,
    json_response=True
)

# Configuration
REVIT_HOST = os.environ.get("REVIT_HOST", "localhost")
REVIT_PORT = 48884  # Default pyRevit Routes port
BASE_URL = f"http://{REVIT_HOST}:{REVIT_PORT}/revit_mcp"

# Shared HTTP client with keep-alive connection pooling. Reusing a single
# AsyncClient across all tool calls avoids the per-request TCP/handshake cost
# of creating a new client each time — meaningful when a session fires dozens
# of calls at the local Routes server.
_http_client: Optional[httpx.AsyncClient] = None


def _get_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            base_url=BASE_URL,
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
        )
    return _http_client


async def close_http_client() -> None:
    """Close the shared Revit HTTP client if it was opened."""
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
    _http_client = None


async def revit_get(endpoint: str, ctx: Context = None, **kwargs) -> Union[Dict, str]:
    """Simple GET request to Revit API"""
    return await _revit_call("GET", endpoint, ctx=ctx, **kwargs)


async def revit_post(endpoint: str, data: Dict[str, Any], ctx: Context = None, **kwargs) -> Union[Dict, str]:
    """Simple POST request to Revit API"""
    return await _revit_call("POST", endpoint, data=data, ctx=ctx, **kwargs)


async def revit_image(endpoint: str, ctx: Context = None) -> Union[Image, str]:
    """GET request that returns an Image object"""
    try:
        client = _get_client()
        response = await client.get(endpoint, timeout=60.0)

        if response.status_code == 200:
            data = response.json()
            image_bytes = base64.b64decode(data["image_data"])
            return Image(data=image_bytes, format="png")
        else:
            return f"Error: {response.status_code} - {response.text}"
    except Exception as e:
        return f"Error: {e}"


async def _revit_call(method: str, endpoint: str, data: Dict = None, ctx: Context = None,
                     timeout: float = 30.0, params: Dict = None) -> Union[Dict, str]:
    """Internal function handling all HTTP calls"""
    try:
        client = _get_client()

        if method == "GET":
            response = await client.get(endpoint, params=params, timeout=timeout)
        else:  # POST
            response = await client.post(
                endpoint,
                json=data,
                headers={"Content-Type": "application/json"},
                timeout=timeout,
            )

        if response.headers.get("content-type", "").startswith("application/json"):
            try:
                payload = response.json()
            except Exception:
                payload = f"Error: {response.status_code} - {response.text}"
        elif response.status_code == 200:
            payload = response.text
        else:
            payload = f"Error: {response.status_code} - {response.text}"
        return normalize_response(payload, endpoint=endpoint, http_status=response.status_code)
    except Exception as e:
        return normalize_response(f"Error: {e}", endpoint=endpoint)


ToolProfile = Literal["full", "gpt-safe", "read_only"]


def parse_profile(argv: list[str]) -> ToolProfile:
    if "--profile" not in argv:
        return "full"
    index = argv.index("--profile")
    try:
        profile = argv[index + 1]
    except IndexError:
        raise ValueError("--profile requires one of: read_only, gpt-safe, full")
    if profile not in ("read_only", "gpt-safe", "full"):
        raise ValueError("Unknown tool profile: {}".format(profile))
    return profile


# Register all tools BEFORE the main block
from tools import register_tools
ACTIVE_PROFILE = parse_profile(sys.argv[1:])
register_tools(mcp, revit_get, revit_post, revit_image, profile=ACTIVE_PROFILE)


async def run_combined_async():
    """Run server with both SSE and streamable-http endpoints.

    This allows clients to connect via either:
    - SSE: GET /sse, POST /messages/
    - Streamable-HTTP: POST/GET /mcp
    """
    import uvicorn

    # Get the streamable-http app first - it has the proper lifespan
    # that initializes the session manager's task group
    http_app = mcp.streamable_http_app()

    # Get SSE routes (SSE doesn't need special lifespan - it creates
    # task groups per-request in connect_sse())
    sse_app = mcp.sse_app()

    # Add SSE routes to the http app (preserving its lifespan)
    for route in sse_app.routes:
        http_app.routes.append(route)

    config = uvicorn.Config(
        http_app,
        host=mcp.settings.host,
        port=mcp.settings.port,
        log_level=mcp.settings.log_level.lower(),
    )
    server = uvicorn.Server(config)
    await server.serve()


Transport = Literal["stdio", "sse", "streamable-http", "combined"]


def parse_transport(argv: list[str]) -> Transport:
    if "--sse" in argv:
        return "sse"
    if "--http" in argv or "--streamable-http" in argv:
        return "streamable-http"
    if "--combined" in argv:
        return "combined"
    return "stdio"


async def run_transport_async(transport: Transport) -> None:
    try:
        if transport == "stdio":
            await mcp.run_stdio_async()
        elif transport == "sse":
            await mcp.run_sse_async()
        elif transport == "streamable-http":
            await mcp.run_streamable_http_async()
        elif transport == "combined":
            await run_combined_async()
        else:
            raise ValueError(f"Unknown transport: {transport}")
    finally:
        await close_http_client()


def _maybe_print_stdio_hint(transport: Transport) -> None:
    if transport == "stdio" and sys.stdin.isatty():
        print(
            "Starting stdio MCP server; waiting for an MCP client. "
            "Use --streamable-http for HTTP clients.",
            file=sys.stderr,
        )


def main(argv: Optional[list[str]] = None) -> int:
    transport = parse_transport(sys.argv[1:] if argv is None else argv)

    try:
        _maybe_print_stdio_hint(transport)
        if transport == "combined":
            print(
                "Starting combined server with SSE (/sse, /messages/) and "
                "streamable-http (/mcp) endpoints...",
                file=sys.stderr,
            )
        anyio.run(run_transport_async, transport)
        return 0
    except KeyboardInterrupt:
        print("Shutdown requested; exiting.", file=sys.stderr)
        return 0


if __name__ == "__main__":
    sys.exit(main())
