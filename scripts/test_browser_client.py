from __future__ import annotations

import asyncio

from tra_watcher.browser import TraBrowserClient, WatchQuery


async def main() -> None:
    rows = await TraBrowserClient(headless=False).query(
        WatchQuery(
            date="2026/06/20",
            from_station="臺北",
            to_station="花蓮",
            time_type="departure",
            start_time="08:00",
            end_time="12:00",
        )
    )
    print(len(rows))
    if rows:
        print(rows[0])


asyncio.run(main())
