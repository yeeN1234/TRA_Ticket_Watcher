from __future__ import annotations

import asyncio
import logging
import os
import traceback

from tra_watcher.browser import TraBrowserClient, TraQueryError, WatchQuery
from tra_watcher.parser import parse_result_rows
from tra_watcher.state import diff_statuses

from . import repository

logger = logging.getLogger(__name__)


MAX_CONSECUTIVE_FAILURES = 5
FAILURE_BACKOFF_SECONDS = 600  # wait 10 minutes between retries while errors persist
# Set TRA_HEADLESS=1 to hide the Playwright browser window — required when
# running this as a background service. Manual captcha fallback is unavailable
# in headless mode, so leave it off for interactive development.
HEADLESS = os.environ.get("TRA_HEADLESS", "0").lower() in ("1", "true", "yes")


class WatchJobManager:
    def __init__(self) -> None:
        self._tasks: dict[int, asyncio.Task[None]] = {}
        self._clients: dict[int, TraBrowserClient] = {}
        self._failure_counts: dict[int, int] = {}

    def is_running(self, watch_id: int) -> bool:
        task = self._tasks.get(watch_id)
        return task is not None and not task.done()

    def start(self, watch_id: int) -> None:
        if self.is_running(watch_id):
            return
        repository.set_watch_status(watch_id, "running")
        self._tasks[watch_id] = asyncio.create_task(self._run_loop(watch_id))

    async def pause(self, watch_id: int) -> None:
        await self._stop(watch_id)
        repository.set_watch_status(watch_id, "paused")

    async def remove(self, watch_id: int) -> None:
        """Stop the running job (if any) and drop the watch from the DB."""
        await self._stop(watch_id)
        repository.delete_watch(watch_id)

    async def _stop(self, watch_id: int) -> None:
        task = self._tasks.pop(watch_id, None)
        if task is not None:
            task.cancel()
        client = self._clients.pop(watch_id, None)
        if client is not None:
            await client.close()
        self._failure_counts.pop(watch_id, None)

    async def _reset_client(self, watch_id: int) -> None:
        client = self._clients.pop(watch_id, None)
        if client is None:
            return
        try:
            await client.close()
        except Exception as exc:
            logger.warning("關 client 時又出錯：%s", exc)

    async def check_once(self, watch_id: int) -> None:
        watch = repository.get_watch(watch_id)
        if watch is None:
            return

        repository.set_watch_status(watch_id, "checking")
        previous_rows = repository.latest_snapshot_rows(watch_id)
        previous = parse_result_rows(previous_rows)

        client = self._clients.get(watch_id)
        if client is None:
            client = TraBrowserClient(headless=HEADLESS)
            self._clients[watch_id] = client
        query = WatchQuery(
            date=watch["date"],
            from_station=watch["from_station"],
            to_station=watch["to_station"],
            time_type=watch["time_type"],
            start_time=watch["start_time"],
            end_time=watch["end_time"],
        )

        try:
            results = await client.query(query)
        except TraQueryError as exc:
            logger.warning("watch %d 需要人工處理: %s", watch_id, exc)
            await self._record_failure(watch_id, "needs_action", str(exc))
            return
        except Exception as exc:
            tb = traceback.format_exc()
            logger.exception("watch %d 查詢時發生未預期錯誤", watch_id)
            message = str(exc) or f"{type(exc).__name__}\n{tb}"
            await self._record_failure(watch_id, "error", message)
            return

        # Success — clear failure counter and snapshot
        self._failure_counts[watch_id] = 0
        changes = diff_statuses(previous, results)
        repository.save_snapshot(watch_id, [item.to_dict() for item in results])
        if changes:
            repository.set_watch_status(watch_id, "changed")
        else:
            repository.set_watch_status(watch_id, "running" if self.is_running(watch_id) else "idle")

    async def _record_failure(self, watch_id: int, status: str, message: str) -> None:
        """Reset the browser, bump the failure counter, auto-pause if we
        have been failing for too long. Persistent failure usually means
        TRA has fingerprinted the session, so a fresh browser context is
        much more likely to succeed than reusing the poisoned one."""
        await self._reset_client(watch_id)
        count = self._failure_counts.get(watch_id, 0) + 1
        self._failure_counts[watch_id] = count
        if count >= MAX_CONSECUTIVE_FAILURES:
            logger.warning(
                "watch %d 連續失敗 %d 次,自動暫停。", watch_id, count
            )
            task = self._tasks.pop(watch_id, None)
            if task is not None:
                task.cancel()
            self._failure_counts.pop(watch_id, None)
            paused_msg = (
                f"{message}\n\n（連續失敗 {count} 次，已自動暫停。請手動處理後再啟動。）"
            )
            repository.set_watch_status(watch_id, "needs_action", paused_msg)
        else:
            repository.set_watch_status(watch_id, status, message)

    async def _run_loop(self, watch_id: int) -> None:
        try:
            while True:
                watch = repository.get_watch(watch_id)
                if watch is None:
                    return
                await self.check_once(watch_id)
                # _record_failure cancels the task when over the limit,
                # so the next sleep would be on a cancelled task — exit early.
                if watch_id not in self._tasks:
                    return
                interval = max(60, int(watch["interval_seconds"]))
                # Back off when we have been failing in a row — hammering at
                # the normal interval just digs the hole deeper.
                fails = self._failure_counts.get(watch_id, 0)
                if fails > 0:
                    interval = max(interval, FAILURE_BACKOFF_SECONDS)
                    logger.info(
                        "watch %d 連續失敗 %d 次,下一輪改成 %d 秒後再試。",
                        watch_id, fails, interval,
                    )
                await asyncio.sleep(interval)
        except asyncio.CancelledError:
            return

    async def close_all(self) -> None:
        for task in self._tasks.values():
            task.cancel()
        self._tasks.clear()
        clients = list(self._clients.values())
        self._clients.clear()
        for client in clients:
            await client.close()
