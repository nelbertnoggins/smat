"""One contract for the host relay, provider gateway and worker MCP server."""

from .board import Delete, Edit, Post, Search
from .evaluation.workspace import CODING
from .peers import SCHEMAS
from .tasks import CONTRACTS as WORKSPACE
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
MUTATIONS = {
    "amend",
    "save",
    "execute",
    "acquire",
    "install",
    "job",
    "report",
    "push",
    "publish",
    "base_on",
    "commit",
    "integrate",
    "post",
    "edit",
    "delete",
    "send",
    "recruit",
    "retire",
    "wait",
    "wake",
}


def schemas(contracts):
    return [
        {
            "name": name,
            "description": schema.__doc__,
            "inputSchema": schema.model_json_schema(),
        }
        for name, schema in contracts.items()
    ]


TOOLS = schemas(CONTRACTS)
EVAL_TOOLS = schemas(CONTRACTS | CODING)

PROCESS_TOOLS = schemas(CONTRACTS | WORKSPACE)
