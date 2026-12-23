"""Run cross-language checks on an isolated loopback server."""

import os
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager

import uvicorn


@contextmanager
def serve():
    os.environ["DB_PATH"] = ":memory:"
    from backend.app.main import app

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(
            uvicorn.Config(app, log_level="error", access_log=False)
        )
        worker = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        worker.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                if not worker.is_alive():
                    raise RuntimeError("Startup failed")
                time.sleep(0.05)
            else:
                raise TimeoutError("Server did not start")
            yield "http://127.0.0.1:" + str(sock.getsockname()[1])
        finally:
            server.should_exit = True
            worker.join(5)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "test":
        subprocess.run(
            [sys.executable, "-m", "unittest", "tests.test_services"], check=True
        )
    with serve() as base:
        cmd = (
            ["node", "--test", "tests/test.mjs"]
            if mode == "test"
            else ["node", "tests/browser.mjs"]
        )
        sys.exit(subprocess.call(cmd, env=dict(os.environ, TEST_BASE=base)))
