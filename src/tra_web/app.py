from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from tra_watcher.browser import preload_ocr

from . import repository
from .options import STATION_GROUPS, time_options
from .scheduler import WatchJobManager


BASE_DIR = Path(__file__).resolve().parent
TAIPEI_TZ = ZoneInfo("Asia/Taipei")


def _to_local(value, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """Render a UTC ISO timestamp string in Asia/Taipei wall-clock time."""
    if not value:
        return "-"
    try:
        dt = datetime.fromisoformat(str(value))
    except ValueError:
        return str(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TAIPEI_TZ).strftime(fmt)


_RUNNING_DB_STATUSES = {"running", "checking", "idle"}


def display_status(watch, mgr) -> dict[str, str]:
    """Decide what to show in the UI for a watch.

    Truth source is `manager.is_running()` (in-memory task state), not
    the persisted DB status — they drift apart after restarts or crashes.
    """
    if not mgr.is_running(watch["id"]):
        return {"label": "沒在跑", "css": "stopped"}
    raw = watch["status"]
    if raw in _RUNNING_DB_STATUSES:
        return {"label": "running", "css": "running"}
    return {"label": raw, "css": raw}


app = FastAPI(title="TRA Ticket Watcher")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.filters["from_json"] = lambda value: json.loads(value) if value else []
templates.env.filters["to_local"] = _to_local
templates.env.globals["display_status"] = display_status
manager = WatchJobManager()

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.on_event("startup")
async def startup() -> None:
    repository.init_db()
    # Warm up ddddocr in a thread so the ONNX load (~1-3s) does not
    # delay the first request or block the event loop.
    asyncio.create_task(asyncio.to_thread(preload_ocr))


@app.on_event("shutdown")
async def shutdown() -> None:
    await manager.close_all()


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    watches = repository.list_watches()
    statuses = [watch["status"] for watch in watches]
    stats = {
        "total": len(watches),
        "running": sum(1 for w in watches if manager.is_running(w["id"])),
        "needs_attention": statuses.count("needs_action") + statuses.count("error"),
        "changed": statuses.count("changed"),
    }
    summaries = {w["id"]: repository.latest_snapshot_summary(w["id"]) for w in watches}
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {"watches": watches, "manager": manager, "stats": stats, "summaries": summaries},
    )


@app.get("/watches/new", response_class=HTMLResponse)
async def new_watch(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "watch_form.html",
        {
            "watch": None,
            "action": "/watches",
            "station_groups": STATION_GROUPS,
            "time_options": time_options(),
        },
    )


@app.post("/watches")
async def create_watch(
    name: str = Form(...),
    date: str = Form(...),
    from_station: str = Form(...),
    to_station: str = Form(...),
    time_type: str = Form("departure"),
    start_time: str = Form(...),
    end_time: str = Form(...),
    interval_seconds: int = Form(120),
    notify_enabled: str | None = Form(None),
    notify_policy: str = Form("any_change"),
) -> RedirectResponse:
    watch_id = repository.create_watch(locals())
    return RedirectResponse(f"/watches/{watch_id}", status_code=303)


@app.get("/watches/{watch_id}", response_class=HTMLResponse)
async def watch_detail(request: Request, watch_id: int) -> HTMLResponse:
    watch = repository.get_watch(watch_id)
    if watch is None:
        return RedirectResponse("/", status_code=303)
    snapshots = repository.list_snapshots(watch_id)
    latest_rows = repository.latest_snapshot_rows(watch_id)
    return templates.TemplateResponse(
        request,
        "watch_detail.html",
        {
            "watch": watch,
            "snapshots": snapshots,
            "latest_rows": latest_rows,
            "manager": manager,
        },
    )


@app.get("/watches/{watch_id}/edit", response_class=HTMLResponse)
async def edit_watch(request: Request, watch_id: int) -> HTMLResponse:
    watch = repository.get_watch(watch_id)
    if watch is None:
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(
        request,
        "watch_form.html",
        {
            "watch": watch,
            "action": f"/watches/{watch_id}",
            "station_groups": STATION_GROUPS,
            "time_options": time_options(),
        },
    )


@app.post("/watches/{watch_id}")
async def update_watch(
    watch_id: int,
    name: str = Form(...),
    date: str = Form(...),
    from_station: str = Form(...),
    to_station: str = Form(...),
    time_type: str = Form("departure"),
    start_time: str = Form(...),
    end_time: str = Form(...),
    interval_seconds: int = Form(120),
    notify_enabled: str | None = Form(None),
    notify_policy: str = Form("any_change"),
) -> RedirectResponse:
    repository.update_watch(watch_id, locals())
    return RedirectResponse(f"/watches/{watch_id}", status_code=303)


@app.post("/watches/{watch_id}/start")
async def start_watch(watch_id: int) -> RedirectResponse:
    manager.start(watch_id)
    return RedirectResponse("/", status_code=303)


@app.post("/watches/{watch_id}/pause")
async def pause_watch(watch_id: int) -> RedirectResponse:
    await manager.pause(watch_id)
    return RedirectResponse("/", status_code=303)


@app.post("/watches/{watch_id}/check")
async def check_watch(watch_id: int) -> RedirectResponse:
    await manager.check_once(watch_id)
    return RedirectResponse(f"/watches/{watch_id}", status_code=303)


@app.post("/watches/{watch_id}/delete")
async def delete_watch(watch_id: int) -> RedirectResponse:
    await manager.remove(watch_id)
    return RedirectResponse("/", status_code=303)


@app.get("/api/watches")
async def api_watches() -> dict:
    """Compact JSON view used by the dashboard for live polling."""
    watches = repository.list_watches()
    statuses = [w["status"] for w in watches]
    summaries = {w["id"]: repository.latest_snapshot_summary(w["id"]) for w in watches}
    payload_watches = []
    for w in watches:
        summary = summaries.get(w["id"])
        payload_watches.append({
            "id": w["id"],
            "status": display_status(w, manager),
            "last_checked_at_local": _to_local(w["last_checked_at"]),
            "summary": None if summary is None else {
                "row_count": summary["row_count"],
                "checked_at_local": _to_local(summary["checked_at"], "%m-%d %H:%M"),
            },
        })
    return {
        "stats": {
            "total": len(watches),
            "running": sum(1 for w in watches if manager.is_running(w["id"])),
            "needs_attention": statuses.count("needs_action") + statuses.count("error"),
            "changed": statuses.count("changed"),
        },
        "watches": payload_watches,
    }
