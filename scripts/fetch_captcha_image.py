from __future__ import annotations

from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright


URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime"
OUT = Path("data/captcha_debug/codeimg-download.png")


def safe_print(value: object) -> None:
    text = str(value)
    print(text.encode("cp950", errors="replace").decode("cp950"))


OUT.parent.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=60_000)
    page.wait_for_timeout(1500)

    page.fill("#calendar1", "2026/06/20")
    page.fill("#startStation", "臺北")
    page.fill("#endStation", "花蓮")
    page.check("#startOrEndTime1")
    page.select_option("#startTime1", "08:00")
    page.select_option("#endTime1", "12:00")
    page.locator("#queryForm").evaluate("form => form.submit()")
    page.wait_for_load_state("domcontentloaded", timeout=30_000)
    page.wait_for_timeout(3000)

    src = page.locator("#codeimg").get_attribute("src")
    if not src:
        raise SystemExit("captcha image not found")

    image_url = urljoin(page.url, src.replace(" ", ""))
    response = page.request.get(image_url)
    if not response.ok:
        raise SystemExit(f"download failed: {response.status}")
    OUT.write_bytes(response.body())
    safe_print(f"saved {OUT}")
    safe_print(f"url {image_url}")
    browser.close()
