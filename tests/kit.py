"""The app production serves, with a stand-in for Paperless."""

import json
from pathlib import Path

import httpx
import httpx2
from sesamcp import testing
from sesamcp.app import build_service_app
from sesamcp.config import Config, load_service_config
from sesamcp.login import build_hooks

from tests.discovery import Discovering

CONFIG = Path(__file__).parent.parent / "config"
SPEC = json.loads((CONFIG / "paperless-api.openapi.json").read_text())


def service():
    return load_service_config(CONFIG / "sesamcp.yaml", {"PAPERLESS_URL": "http://paperless:8000"})


def spec_web(status=200):
    def answer(request):
        assert request.url == "http://paperless:8000/api/schema/?format=json"
        return httpx2.Response(status, json=SPEC)
    return httpx2.MockTransport(answer)


def app(tmp_path, paperless=lambda r: httpx2.Response(200, json={}), toolsets="", spec=None):
    config = Config(service=service(), base_url="https://mcp.example", oauth_secret="s")
    return build_service_app(config, tmp_path / "oauth", env={"MCP_TOOLSETS": toolsets},
                             api_transport=httpx2.MockTransport(paperless), spec_transport=spec or spec_web())


def client(app):
    return Discovering(testing.client(app, "Bearer tok"))


async def tools(app):
    """Every operation by name, listed or found with search_tools."""
    async with client(app) as c:
        return await c.all_tools()


async def tool_names(app):
    """Every operation, listed or found with search_tools."""
    async with client(app) as c:
        return await c.all_tool_names()


def hooks(handler):
    return build_hooks(service(), httpx.AsyncClient(transport=httpx.MockTransport(handler)))
