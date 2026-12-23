import asyncio
import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from ..agent.graph import chat
from ..database import user
from ..mcp.tools import run
from ..schemas import Message

router = APIRouter()


@router.post("/chat")
async def respond(request: Request, body: Message):
    events = []
    try:
        with user(request.scope["uid"]) as u:
            reply = chat(u, body.message, events)
    except ValueError as exc:
        reply = str(exc)

    async def stream():
        for event in events:
            yield json.dumps(event) + "\n"
        for word in reply.split():
            yield json.dumps({"delta": word + " "}) + "\n"
            await asyncio.sleep(0.02)

    return StreamingResponse(stream(), media_type="application/x-ndjson")


@router.get("/events")
async def events(request: Request):
    async def stream():
        previous = None
        while True:
            with user(request.scope["uid"]) as u:
                state = json.dumps(
                    {
                        "cart": u["cart"],
                        "order": run(u, "track_order") if u["orders"] else None,
                    }
                )
            if state != previous:
                yield "data: " + state + "\n\n"
                previous = state
            await asyncio.sleep(3)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )
