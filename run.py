"""Launcher that forces Windows ProactorEventLoop.

uvicorn defaults to WindowsSelectorEventLoopPolicy on Windows, which
breaks Playwright because asyncio subprocess support is missing from the
selector loop. We set the proactor policy first, then neutralise
uvicorn's setup hook so it does not switch it back.

Run with:

    python run.py
"""
from __future__ import annotations

import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    import uvicorn.loops.asyncio as _uvicorn_asyncio_loop

    _uvicorn_asyncio_loop.asyncio_setup = lambda *args, **kwargs: None

import uvicorn  # noqa: E402  (must come after the policy patch)


if __name__ == "__main__":
    # reload is disabled: uvicorn's reload spawns worker subprocesses that
    # ignore our policy patch, so the proactor loop would not propagate.
    # Restart this script manually after code changes.
    uvicorn.run(
        "tra_web.app:app",
        host="127.0.0.1",
        port=8001,
        app_dir="src",
        loop="asyncio",
    )
