from __future__ import annotations

from playwright.sync_api import sync_playwright


URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime"


def text(value: str | None) -> str:
    return " ".join((value or "").split())


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=60_000)
    page.wait_for_timeout(3000)
    print("TITLE:", page.title())
    print("URL:", page.url)

    print("\nINPUTS")
    for item in page.locator("input").evaluate_all(
        """nodes => nodes.map((el, i) => ({
          i,
          type: el.getAttribute('type'),
          id: el.id,
          name: el.getAttribute('name'),
          value: el.value,
          placeholder: el.getAttribute('placeholder'),
          aria: el.getAttribute('aria-label'),
          cls: el.className
        }))"""
    ):
        print(item)

    print("\nSELECTS")
    for item in page.locator("select").evaluate_all(
        """nodes => nodes.map((el, i) => ({
          i,
          id: el.id,
          name: el.getAttribute('name'),
          value: el.value,
          cls: el.className,
          options: Array.from(el.options).slice(0, 10).map(o => ({ value: o.value, text: o.textContent.trim() }))
        }))"""
    ):
        print(item)

    print("\nFORMS")
    for item in page.locator("form").evaluate_all(
        """nodes => nodes.map((el, i) => ({
          i,
          id: el.id,
          name: el.getAttribute('name'),
          action: el.getAttribute('action'),
          method: el.getAttribute('method'),
          cls: el.className
        }))"""
    ):
        print(item)

    print("\nBUTTONS")
    for item in page.locator("button, input[type=button], input[type=submit], a").evaluate_all(
        """nodes => nodes.map((el, i) => ({
          i,
          tag: el.tagName,
          type: el.getAttribute('type'),
          id: el.id,
          name: el.getAttribute('name'),
          text: el.textContent.trim(),
          value: el.getAttribute('value'),
          href: el.getAttribute('href'),
          cls: el.className
        }))"""
    ):
        print(item)

    print("\nTABLES")
    for item in page.locator("table").evaluate_all(
        """nodes => nodes.map((el, i) => ({
          i,
          id: el.id,
          cls: el.className,
          text: el.textContent.trim().slice(0, 500)
        }))"""
    ):
        print(item)

    print("\nVISIBLE TEXT SAMPLE")
    sample = text(page.locator("body").inner_text(timeout=10_000))[:4000]
    print(sample.encode("cp950", errors="replace").decode("cp950"))
    browser.close()
