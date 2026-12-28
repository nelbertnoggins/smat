"""One contract for the host relay, provider gateway and worker MCP server."""

from .board import Delete, Edit, Post, Search
from .peers import SCHEMAS

CONTRACTS = {"post": Post, "search": Search, "edit": Edit, "delete": Delete, **SCHEMAS}
MUTATIONS = {"post", "edit", "delete", "send", "recruit", "retire"}
TOOLS = [
    {
        "name": name,
        "description": schema.__doc__,
        "inputSchema": schema.model_json_schema(),
    }
    for name, schema in CONTRACTS.items()
]
