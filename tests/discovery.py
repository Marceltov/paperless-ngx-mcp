"""A client that calls tools the way a model does with discovery on.

The server lists `search_tools`, the call tools and the `direct` operations
(ADR 0008). A test still names the operation it means: a listed one is called
by its name, any other through `search_tools` and the call tool it names, as a
model would. `all_tool_names` is every operation, listed or not.
"""

import json
from types import SimpleNamespace

from fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations

DISCOVERY = {"search_tools", "call_read", "call_write", "call_destructive"}


def _payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


class Discovering:
    def __init__(self, client):
        self._opener = client  # a Client, or a context manager that yields one
        self._client = client
        self._listed = None

    async def __aenter__(self):
        self._client = await self._opener.__aenter__()
        return self

    async def __aexit__(self, *exc):
        return await self._opener.__aexit__(*exc)

    def __getattr__(self, name):
        return getattr(self._client, name)

    async def _listed_names(self):
        if self._listed is None:
            self._listed = {t.name for t in await self._client.list_tools()}
        return self._listed

    async def call_tool(self, name, arguments=None, **options):
        arguments = arguments or {}
        if name in await self._listed_names():
            return await self._client.call_tool(name, arguments, **options)
        found = _payload(await self._client.call_tool("search_tools", {"query": name, "limit": 50}))
        call = next((t["call"] for t in found["tools"] if t["name"] == name), None)
        if call is None:
            raise ToolError(f"Unknown tool: {name!r}")
        return await self._client.call_tool(call, {"name": name, "arguments": arguments}, **options)

    async def all_tool_names(self):
        listed = await self._listed_names()
        toolsets = _payload(await self._client.call_tool("search_tools", {}))
        names = {n for toolset in toolsets["toolsets"] for n in toolset["tools"]}
        return (listed - DISCOVERY - {"create_upload"}) | names | ({"create_upload"} & listed)

    async def all_tools(self):
        """Every operation as a tool: the listed ones as listed, the rest as search_tools defines them."""
        listed = {t.name: t for t in await self._client.list_tools() if t.name not in DISCOVERY}
        toolsets = _payload(await self._client.call_tool("search_tools", {}))["toolsets"]
        found = {}
        for toolset in toolsets:
            answer = _payload(await self._client.call_tool("search_tools", {"toolset": toolset["name"], "limit": 50}))
            found.update({t["name"]: t for t in answer["tools"]})
            for name in set(toolset["tools"]) - set(found):
                answer = _payload(await self._client.call_tool("search_tools", {"query": name, "limit": 50}))
                found.update({t["name"]: t for t in answer["tools"] if t["name"] == name})
        tools = {name: SimpleNamespace(name=name, description=t["description"], input_schema=t["inputSchema"],
                                       annotations=ToolAnnotations.model_validate(t["annotations"]))
                 for name, t in found.items()}
        return tools | listed
