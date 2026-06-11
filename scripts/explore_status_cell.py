"""Probe the structure of the 餘票狀態 cell — uses the project's
async TraBrowserClient so OCR handles any captcha automatically."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from tra_watcher.browser import TraBrowserClient, WatchQuery


def safe_print(value: object) -> None:
    text = str(value)
    print(text.encode("cp950", errors="replace").decode("cp950"))


async def main() -> None:
    client = TraBrowserClient(headless=False)
    try:
        await client.query(
            WatchQuery(
                date="2026/06/20",
                from_station="臺北",
                to_station="花蓮",
                time_type="departure",
                start_time="18:00",
                end_time="22:00",
            )
        )
        page = client._page
        assert page is not None

        safe_print("=== TABLE HEADERS ===")
        headers = await page.locator("table.itinerary-controls thead th").all_inner_texts()
        for i, h in enumerate(headers):
            safe_print(f"[{i}] {h!r}")

        safe_print("=== FIRST 5 ROWS - per-cell ===")
        rows = await page.locator("table.itinerary-controls tbody tr").evaluate_all(
            """nodes => nodes.slice(0, 5).map(tr => Array.from(tr.children).map(td => ({
              text: td.textContent.replace(/\\s+/g, ' ').trim(),
              html: td.outerHTML.slice(0, 500),
            })))"""
        )
        for ri, row in enumerate(rows):
            safe_print(f"--- row {ri} ---")
            for ci, cell in enumerate(row):
                safe_print(f"  [{ci}] text={cell['text']!r}")
                safe_print(f"      html={cell['html']!r}")
    finally:
        await client.close()


asyncio.run(main())
