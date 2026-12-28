"""One contract for the host relay, provider gateway and worker MCP server."""

from .board import Delete, Edit, Post, Search
from .peers import SCHEMAS
from .waits import Wait, Wake

CONTRACTS = {
    "post": Post,
    "search": Search,
    "edit": Edit,
    "delete": Delete,
    "wait": Wait,
    "wake": Wake,
    **SCHEMAS,
}
MUTATIONS = {"post", "edit", "delete", "send", "recruit", "retire", "wait", "wake"}
TOOLS = [
    {
        "name": name,
        "description": schema.__doc__,
        "inputSchema": schema.model_json_schema(),
    }
    for name, schema in CONTRACTS.items()
]
