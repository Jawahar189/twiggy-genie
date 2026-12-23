from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.types import Tool
from starlette.concurrency import run_in_threadpool

from ..database import user
from .tools import TOOLS, run

server = Server("twiggy")


@server.list_tools()
async def list_tools():
    return [
        Tool(
            name=name,
            description=t.description,
            inputSchema=t.inputs.model_json_schema(),
            outputSchema=t.output.model_json_schema(),
        )
        for name, t in TOOLS.items()
    ]


@server.call_tool()
async def call_tool(name, arguments):
    uid = server.request_context.request.scope["uid"]
    return await run_in_threadpool(execute, uid, name, arguments)


def execute(uid, name, arguments):
    with user(uid) as state:
        return run(state, name, arguments)


class Endpoint:
    async def __call__(self, scope, receive, send):
        await scope["app"].state.manager.handle_request(scope, receive, send)


def manager():
    return StreamableHTTPSessionManager(server, stateless=True, json_response=True)
