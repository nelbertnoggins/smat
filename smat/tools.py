"""One contract for the host relay, provider gateway and worker MCP server."""

from .board import Post, Search
from .peers import SCHEMAS

CONTRACTS = {"post": Post, "search": Search, **SCHEMAS}
MUTATIONS = {"post", "send", "recruit"}
TOOLS = [
    {
        "name": name,
        "description": schema.__doc__,
        "inputSchema": schema.model_json_schema(),
    }
    for name, schema in CONTRACTS.items()
]
