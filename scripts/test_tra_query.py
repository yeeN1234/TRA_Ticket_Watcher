from __future__ import annotations

from playwright.sync_api import sync_playwright


URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime"


def safe_print(value: object) -> None:
    text = str(value)
    print(text.encode("cp950", errors="replace").decode("cp950"))


with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=60_000)
    page.wait_for_timeout(2500)

    page.fill("#calendar1", "2026/06/20")
    page.fill("#startStation", "臺北")
    page.fill("#endStation", "花蓮")
    page.check("#startOrEndTime1")
    page.select_option("#startTime1", "08:00")
    page.select_option("#endTime1", "12:00")

    safe_print("SUBMIT CANDIDATES")
    for item in page.locator("button, input[type=submit], input[type=button], a").evaluate_all(
        """nodes => nodes.map((el, i) => ({
          i,
          tag: el.tagName,
          type: el.getAttribute('type'),
          text: el.textContent.trim(),
          value: el.getAttribute('value'),
          id: el.id,
          cls: el.className
        })).filter(x => `${x.text} ${x.value} ${x.id} ${x.cls}`.includes('查詢') || `${x.text} ${x.value} ${x.id} ${x.cls}`.includes('送出'))"""
    ):
        safe_print(item)

    submitted = False
    for selector in [
        "input[type=submit]",
        "button[type=submit]",
        "text=查詢",
        "text=開始查詢",
        "text=送出",
    ]:
        locator = page.locator(selector).first
        try:
            if locator.count() and locator.is_visible(timeout=1000):
                with page.expect_navigation(wait_until="domcontentloaded", timeout=30_000):
                    locator.click()
                submitted = True
                break
        except Exception as exc:
            safe_print(f"submit failed for {selector}: {exc}")

    if not submitted:
        safe_print("fallback submit form")
        page.locator("#queryForm").evaluate("form => form.submit()")
        page.wait_for_load_state("domcontentloaded", timeout=30_000)

    page.wait_for_timeout(5000)
    safe_print(f"RESULT URL: {page.url}")
    safe_print(f"TITLE: {page.title()}")
    safe_print("BODY SAMPLE:")
    safe_print(page.locator("body").inner_text(timeout=10_000)[:5000])

    safe_print("TABLES:")
    for item in page.locator("table").evaluate_all(
        """nodes => nodes.map((el, i) => ({
          i,
          id: el.id,
          cls: el.className,
          headers: Array.from(el.querySelectorAll('th')).map(th => th.textContent.trim()),
          rows: Array.from(el.querySelectorAll('tr')).slice(0, 5).map(tr => Array.from(tr.children).map(td => td.textContent.trim()))
        }))"""
    ):
        safe_print(item)

    browser.close()
