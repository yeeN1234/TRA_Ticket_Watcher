from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright


URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime"
OUT_DIR = Path("data/captcha_debug")


def safe_print(value: object) -> None:
    text = str(value)
    print(text.encode("cp950", errors="replace").decode("cp950"))


OUT_DIR.mkdir(parents=True, exist_ok=True)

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

    safe_print(f"URL: {page.url}")
    safe_print("IMAGES")
    images = page.locator("img").evaluate_all(
        """nodes => nodes.map((el, i) => ({
          i,
          id: el.id,
          alt: el.getAttribute('alt'),
          title: el.getAttribute('title'),
          src: el.getAttribute('src'),
          cls: el.className,
          width: el.naturalWidth,
          height: el.naturalHeight,
          visibleTextParent: el.parentElement ? el.parentElement.textContent.trim().slice(0, 200) : ''
        }))"""
    )
    for image in images:
        safe_print(image)

    safe_print("CAPTCHA-LIKE ELEMENTS")
    for selector in [
        "img[src*='captcha']",
        "img[src*='verify']",
        "img[alt*='驗證']",
        "#verifyCode",
        "[id*='verify']",
        "[class*='verify']",
        "[id*='captcha']",
        "[class*='captcha']",
    ]:
        count = page.locator(selector).count()
        safe_print(f"{selector}: {count}")
        if count:
            element = page.locator(selector).first
            try:
                element.screenshot(path=str(OUT_DIR / f"{selector.replace('*', 'x').replace('[', '').replace(']', '').replace('#', 'id-').replace(':', '')}.png"))
            except Exception as exc:
                safe_print(f"screenshot failed: {exc}")

    page.screenshot(path=str(OUT_DIR / "page.png"), full_page=True)
    safe_print(f"saved debug images to {OUT_DIR}")
    browser.close()
