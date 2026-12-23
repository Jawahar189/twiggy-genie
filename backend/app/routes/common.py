from fastapi import APIRouter, Request

from ..database import user
from ..mcp.tools import TOOLS, run


def endpoints(*names):
    router = APIRouter()

    def register(name):
        tool = TOOLS[name]

        @router.post(
            "/" + name,
            name=name,
            response_model=tool.output,
            response_model_exclude_none=True,
            description=tool.description,
        )
        async def endpoint(request: Request, body: tool.inputs):
            with user(request.scope["uid"]) as u:
                return run(u, name, body.model_dump())

    for name in names:
        register(name)
    return router
