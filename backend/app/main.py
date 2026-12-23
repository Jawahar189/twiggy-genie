import os
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.routing import Route

from .database import ROOT, identify, seed
from .mcp.server import Endpoint, manager
from .routes import auth, cart, chat, eval, orders, restaurants
from .services.commerce import load


@asynccontextmanager
async def lifespan(app):
    seed()
    load()
    app.state.manager = manager()
    async with app.state.manager.run():
        yield


class Authentication:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = Headers(scope=scope)
            path = scope["path"]
            if "origin" in headers and urlparse(
                headers["origin"]
            ).netloc != headers.get("host"):
                return await JSONResponse({"error": "Invalid origin"}, 403)(
                    scope, receive, send
                )
            if (path.startswith(("/api/", "/mcp"))) and path not in (
                "/api/login",
                "/api/signup",
                "/api/eval/token",
            ):
                uid = await run_in_threadpool(
                    identify, headers.get("authorization", "")
                )
                if not uid:
                    return await JSONResponse(
                        {"error": "Sign in required"},
                        401,
                        headers={"WWW-Authenticate": "Bearer"},
                    )(scope, receive, send)
                scope["uid"] = uid
        await self.app(scope, receive, send)


app = FastAPI(title="Twiggy", lifespan=lifespan)
app.add_middleware(Authentication)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"error": "Check your profile or input fields"}, 422)


@app.exception_handler(ValueError)
async def error(request, exc):
    return JSONResponse({"error": str(exc)}, 400)


@app.exception_handler(HTTPException)
async def failure(request, exc):
    return JSONResponse({"error": exc.detail}, exc.status_code)


for module in (auth, cart, orders, restaurants, eval, chat):
    app.include_router(module.router, prefix="/api")
app.router.routes.append(Route("/mcp", Endpoint()))
app.mount("/", StaticFiles(directory=ROOT / "frontend" / "src", html=True))

if __name__ == "__main__":
    import uvicorn

    if os.getenv("OPEN_BROWSER") == "1":
        import threading
        import webbrowser

        threading.Timer(
            1.5, webbrowser.open, args=(os.getenv("BASE", "http://127.0.0.1:3000"),)
        ).start()
    uvicorn.run(
        app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "3000"))
    )
