"""Probe the TRA search-results page after a query to find the captcha
input field, the submit button, and the refresh-captcha control. The
existing flow already gets us to the captcha screen, so we just need to
print every plausible selector for inspection."""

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

    safe_print("=== INPUTS ===")
    inputs = page.locator("input").evaluate_all(
        """nodes => nodes.map(el => ({
          id: el.id,
          name: el.getAttribute('name'),
          type: el.getAttribute('type'),
          placeholder: el.getAttribute('placeholder'),
          ariaLabel: el.getAttribute('aria-label'),
          maxlength: el.getAttribute('maxlength'),
          cls: el.className,
        }))"""
    )
    for entry in inputs:
        safe_print(entry)

    safe_print("=== BUTTONS / SUBMITS / ANCHORS ===")
    buttons = page.locator("button, input[type='submit'], input[type='button'], a").evaluate_all(
        """nodes => nodes.map(el => ({
          tag: el.tagName,
          id: el.id,
          name: el.getAttribute('name'),
          type: el.getAttribute('type'),
          text: (el.innerText || el.value || '').trim().slice(0, 40),
          onclick: el.getAttribute('onclick'),
          href: el.getAttribute('href'),
          cls: el.className,
        })).filter(e => /驗證|重新|送出|查詢|刷新|更換|換|verify|captcha|refresh|reload|submit/i.test(
          (e.text || '') + ' ' + (e.id || '') + ' ' + (e.onclick || '') + ' ' + (e.href || '') + ' ' + (e.cls || '')
        ))"""
    )
    for entry in buttons:
        safe_print(entry)

    safe_print("=== LABELS ===")
    labels = page.locator("label").evaluate_all(
        """nodes => nodes.map(el => ({
          for: el.getAttribute('for'),
          text: (el.innerText || '').trim().slice(0, 40),
        })).filter(e => /驗證|verify|captcha/i.test((e.text || '') + ' ' + (e.for || '')))"""
    )
    for entry in labels:
        safe_print(entry)

    safe_print("=== CAPTCHA AREA HTML ===")
    captcha_block = page.locator("img#codeimg").locator("xpath=ancestor::*[self::div or self::form][1]")
    if captcha_block.count():
        html = captcha_block.first.evaluate("el => el.outerHTML")
        safe_print(html[:4000])

    page.screenshot(path=str(OUT_DIR / "captcha_page_full.png"), full_page=True)
    safe_print(f"saved screenshot to {OUT_DIR / 'captcha_page_full.png'}")
    browser.close()
