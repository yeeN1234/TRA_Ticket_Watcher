from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import logging
import re

from playwright.async_api import Browser, Page, Playwright
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright

from .parser import TrainStatus


TRA_QUERY_URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime"
CAPTCHA_DIR = Path("data/captcha")
FAILURE_DIR = Path("data/failures")
CAPTCHA_MAX_ATTEMPTS = 5

logger = logging.getLogger(__name__)

# Process-wide ddddocr instances. We run two models on each captcha:
# the default and the beta. When they agree we trust them; when they
# disagree we try default first and fall back to beta on the same image.
_OCR_DEFAULT = None
_OCR_BETA = None


def preload_ocr() -> None:
    """Build the shared ddddocr instances now so the first captcha hit
    does not pay the cold-start cost. Safe to call multiple times."""
    global _OCR_DEFAULT, _OCR_BETA
    if _OCR_DEFAULT is not None and _OCR_BETA is not None:
        return
    try:
        import ddddocr
    except ImportError:
        logger.warning("ddddocr 未安裝，預載跳過。")
        return
    if _OCR_DEFAULT is None:
        logger.info("預載 ddddocr default 模型...")
        _OCR_DEFAULT = ddddocr.DdddOcr(show_ad=False)
    if _OCR_BETA is None:
        logger.info("預載 ddddocr beta 模型...")
        _OCR_BETA = ddddocr.DdddOcr(show_ad=False, beta=True)
    logger.info("ddddocr 兩個模型就緒。")


def _shared_ocrs():
    if _OCR_DEFAULT is None or _OCR_BETA is None:
        preload_ocr()
    return _OCR_DEFAULT, _OCR_BETA


def _clean_ocr(raw: str | None) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", raw or "").upper()


CAPTCHA_LENGTH = 6


def pick_ocr_result(default_code: str, beta_code: str) -> tuple[str, str] | None:
    """Pick which OCR guess to actually submit.

    TRA captcha is fixed-length 6. Length 6 is a strong signal so it
    outranks model preference; below that we still prefer agreement, then
    default, then beta.
    """
    d_is_six = len(default_code) == CAPTCHA_LENGTH
    b_is_six = len(beta_code) == CAPTCHA_LENGTH

    if d_is_six and b_is_six:
        if default_code == beta_code:
            return default_code, "agree-6"
        return default_code, "default-6"

    if d_is_six:
        return default_code, "default-6-only"
    if b_is_six:
        return beta_code, "beta-6-only"

    if default_code == beta_code and len(default_code) >= 4:
        return default_code, "agree-short"
    if len(default_code) >= 4:
        return default_code, "default-short"
    if len(beta_code) >= 4:
        return beta_code, "beta-short"
    return None


@dataclass(frozen=True)
class WatchQuery:
    date: str
    from_station: str
    to_station: str
    time_type: str
    start_time: str
    end_time: str


class TraQueryError(RuntimeError):
    pass


class TraBrowserClient:
    """Query TRA remaining seat status with Playwright."""

    def __init__(self, headless: bool = False) -> None:
        self.headless = headless
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._page: Page | None = None

    async def query(self, query: WatchQuery) -> list[TrainStatus]:
        page = await self._ensure_page()
        try:
            await page.goto(TRA_QUERY_URL, wait_until="domcontentloaded", timeout=60_000)
            await page.wait_for_timeout(1500)
            await self._fill_form(page, query)
            await self._submit_form(page)
            results = await self._parse_results(page)
            if not results and await self._has_captcha_prompt(page):
                if await self._solve_captcha_with_ocr(page):
                    results = await self._parse_results(page)
            if not results and await self._has_captcha_prompt(page) and not self.headless:
                await self._capture_captcha(page)
                await self._wait_for_manual_verification(page)
                results = await self._parse_results(page)
            if not results:
                if await self._has_captcha_prompt(page):
                    path = await self._capture_captcha(page)
                    if path is not None:
                        raise TraQueryError(f"台鐵頁面要求驗證碼。已擷取圖片：{path}")
                    raise TraQueryError("台鐵頁面要求驗證碼，且本次沒有解析到票況結果。")
                raise TraQueryError("本次查詢沒有解析到票況結果，可能是查無資料或頁面格式已變更。")
            return results
        except PlaywrightTimeoutError as exc:
            await self._dump_failure(page, "timeout")
            raise TraQueryError(f"台鐵頁面載入或查詢逾時：{exc}") from exc
        except TraQueryError:
            await self._dump_failure(page, "query_error")
            raise

    async def _dump_failure(self, page, tag: str) -> None:
        """Snapshot the page state when a query goes wrong so we can see
        what TRA actually showed us (rate-limit page, error banner, etc).
        Writes data/failures/<tag>-<timestamp>.{png,html} plus logs URL.
        """
        try:
            FAILURE_DIR.mkdir(parents=True, exist_ok=True)
            ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
            png = FAILURE_DIR / f"{tag}-{ts}.png"
            html = FAILURE_DIR / f"{tag}-{ts}.html"
            await page.screenshot(path=str(png), full_page=True, timeout=10_000)
            html.write_text(await page.content(), encoding="utf-8")
            logger.warning("查詢失敗截圖：%s ；URL=%s", png, page.url)
        except Exception as dump_exc:
            logger.warning("dump_failure 自己也失敗了：%s", dump_exc)

    async def close(self) -> None:
        if self._browser is not None:
            await self._browser.close()
        if self._playwright is not None:
            await self._playwright.stop()
        self._playwright = None
        self._browser = None
        self._page = None

    async def _ensure_page(self) -> Page:
        if self._page is not None and not self._page.is_closed():
            return self._page

        if self._playwright is None:
            self._playwright = await async_playwright().start()
        if self._browser is None or not self._browser.is_connected():
            self._browser = await self._playwright.chromium.launch(headless=self.headless)

        context = await self._browser.new_context()
        self._page = await context.new_page()
        return self._page

    async def _fill_form(self, page, query: WatchQuery) -> None:
        await page.fill("#calendar1", _normalize_date(query.date))
        await page.fill("#startStation", query.from_station)
        await page.fill("#endStation", query.to_station)

        if query.time_type == "arrival":
            await page.check("#startOrEndTime2")
        else:
            await page.check("#startOrEndTime1")

        await page.select_option("#startTime1", query.start_time)
        await page.select_option("#endTime1", query.end_time)

    async def _submit_form(self, page) -> None:
        try:
            await page.locator("#searchButton").click(timeout=5_000)
            await page.wait_for_url("**/tip119/search", wait_until="domcontentloaded", timeout=12_000)
        except PlaywrightTimeoutError:
            await page.locator("#queryForm").evaluate("form => form.submit()")
            await page.wait_for_url("**/tip119/search", wait_until="domcontentloaded", timeout=30_000)
        await page.wait_for_timeout(3000)

    async def _parse_results(self, page) -> list[TrainStatus]:
        table = page.locator("table.itinerary-controls").first
        if not await table.count():
            return []

        # Extract per-row cells AND the status cell's icon class so we can
        # decode 餘票狀態 even when the sr-only text is unreliable.
        rows = await table.locator("tr").evaluate_all(
            """
            nodes => nodes.slice(1).map(tr => {
              const cells = Array.from(tr.children).map(td => td.textContent.replace(/\\s+/g, ' ').trim());
              const statusCell = tr.children[6];
              let statusClass = '';
              if (statusCell) {
                const icon = statusCell.querySelector('div.icon-fa, [class*="circle"], [class*="triangle"]');
                statusClass = icon ? icon.className : statusCell.className;
              }
              return { cells, statusClass };
            })
            """
        )

        statuses: list[TrainStatus] = []
        for row in rows:
            cells = row.get("cells") or []
            if len(cells) < 7:
                continue
            train_type, train_no = _split_train_label(cells[3])
            status_text = _normalize_status(cells[6], row.get("statusClass", ""))
            statuses.append(
                TrainStatus(
                    train_no=train_no,
                    train_type=train_type,
                    departure_time=cells[0],
                    arrival_time=cells[1],
                    duration=cells[2],
                    status_text=status_text,
                )
            )
        return statuses

    async def _has_captcha_prompt(self, page) -> bool:
        body_text = await page.locator("body").inner_text(timeout=10_000)
        return "驗證碼" in body_text or "v3 驗證未通過" in body_text

    async def _solve_captcha_with_ocr(self, page) -> bool:
        """OCR the captcha with both models, vote, submit, retry.

        Important quirk: TRA stores the captcha answer in the HTTP
        session and only rotates it on form POST. Clicking the
        regenerate button just changes the cache-busting query string
        in the <img> src — every GET returns the SAME image until we
        submit. So skipping a submission to "wait for agreement" would
        actually leave us stuck on the same captcha forever.

        We therefore always submit on every iteration. The dual-model
        agreement signal is logged for visibility but does not gate the
        submission. The pick policy still prefers agreement → default-6
        → 6-char-only-from-one-model → shorter, see pick_ocr_result.
        """
        try:
            default_ocr, beta_ocr = self._get_ocrs()
        except ImportError:
            logger.warning("ddddocr 未安裝，跳過自動驗證碼辨識。")
            return False

        for attempt in range(1, CAPTCHA_MAX_ATTEMPTS + 1):
            try:
                await page.fill("#verifyCode", "", timeout=2_000)
            except PlaywrightTimeoutError:
                pass

            prev_src = await self._captcha_src(page)
            await self._wait_for_captcha_loaded(page)

            path = await self._capture_captcha(page)
            if path is None:
                return False
            image_bytes = path.read_bytes()
            default_code = _clean_ocr(default_ocr.classification(image_bytes))
            beta_code = _clean_ocr(beta_ocr.classification(image_bytes))
            pick = pick_ocr_result(default_code, beta_code)

            if pick is None:
                logger.info(
                    "驗證碼 OCR 第 %d 次：default=%r beta=%r 都太短，submit 一個假值換圖。",
                    attempt, default_code, beta_code,
                )
                # Submit a dummy so the server rotates its session captcha.
                code, source = "XXXXXX", "dummy"
            else:
                code, source = pick

            logger.info(
                "驗證碼 OCR 第 %d 次：default=%r beta=%r → 送出 %r (%s)",
                attempt, default_code, beta_code, code, source,
            )

            await page.fill("#verifyCode", code)
            await page.locator("#searchButton").click(timeout=10_000)

            try:
                await page.wait_for_function(
                    """(prev) => {
                        const table = document.querySelector('table.itinerary-controls');
                        if (table && table.querySelectorAll('tr').length > 1) return true;
                        const img = document.querySelector('img#codeimg');
                        if (!img) return false;
                        if (!img.complete || img.naturalWidth === 0) return false;
                        return img.getAttribute('src') !== prev;
                    }""",
                    arg=prev_src,
                    timeout=20_000,
                )
            except PlaywrightTimeoutError:
                logger.warning("送出驗證碼後沒有偵測到頁面變化。")

            if await self._parse_results(page):
                logger.info(
                    "驗證碼第 %d 次辨識成功 (model=%s code=%r)。",
                    attempt, source, code,
                )
                return True

            if not await self._has_captcha_prompt(page):
                return False
            # Page reload after failed submit already shows a fresh image.

        logger.warning("驗證碼連續 %d 次辨識失敗。", CAPTCHA_MAX_ATTEMPTS)
        return False

    async def _captcha_src(self, page) -> str | None:
        locator = page.locator("#codeimg")
        if not await locator.count():
            return None
        return await locator.get_attribute("src")

    async def _wait_for_captcha_loaded(self, page) -> None:
        try:
            await page.wait_for_function(
                """
                () => {
                  const img = document.querySelector('img#codeimg, img[alt*="驗證"]');
                  return img && img.complete && img.naturalWidth > 0 && img.naturalHeight > 0;
                }
                """,
                timeout=10_000,
            )
        except PlaywrightTimeoutError:
            return

    def _get_ocrs(self):
        default_ocr, beta_ocr = _shared_ocrs()
        if default_ocr is None or beta_ocr is None:
            raise ImportError("ddddocr not available")
        return default_ocr, beta_ocr

    async def _wait_for_manual_verification(self, page) -> None:
        try:
            await page.wait_for_function(
                """
                () => {
                  const table = document.querySelector('table.itinerary-controls');
                  return table && table.querySelectorAll('tr').length > 1;
                }
                """,
                timeout=180_000,
            )
        except PlaywrightTimeoutError as exc:
            raise TraQueryError(
                "台鐵頁面要求驗證碼。已開啟瀏覽器等待人工處理，但 180 秒內沒有取得票況結果。"
            ) from exc

    async def _capture_captcha(self, page) -> Path | None:
        """Snapshot the captcha image at its full natural resolution.

        We avoid two traps:
        - Re-GETting the captcha URL rotates the server-side session
          value, desynchronising what is shown from what we OCR.
        - `element.screenshot()` captures the CSS-rendered box, which
          on TRA's page is scaled down and crops the image.

        Instead we draw the already-loaded img into a canvas at
        naturalWidth/naturalHeight and pull the bitmap out as base64.
        The browser uses its cached copy of the image, so the server
        is not contacted and the session captcha stays in sync.
        """
        captcha = page.locator("img#codeimg, img[alt*='驗證']").first
        if not await captcha.count():
            return None

        CAPTCHA_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        path = CAPTCHA_DIR / f"captcha-{timestamp}.png"
        latest_path = CAPTCHA_DIR / "latest.png"
        await page.wait_for_function(
            """
            () => {
              const img = document.querySelector('img#codeimg, img[alt*="驗證"]');
              return img && img.complete && img.naturalWidth > 0 && img.naturalHeight > 0;
            }
            """,
            timeout=10_000,
        )

        data_url = await page.evaluate(
            """
            () => {
              const img = document.querySelector('img#codeimg, img[alt*="驗證"]');
              if (!img) return null;
              const canvas = document.createElement('canvas');
              canvas.width = img.naturalWidth;
              canvas.height = img.naturalHeight;
              const ctx = canvas.getContext('2d');
              ctx.drawImage(img, 0, 0);
              try {
                return canvas.toDataURL('image/png');
              } catch (e) {
                return null;
              }
            }
            """
        )

        if data_url and data_url.startswith("data:image/"):
            _, _, payload = data_url.partition(",")
            image_bytes = base64.b64decode(payload)
            path.write_bytes(image_bytes)
            latest_path.write_bytes(image_bytes)
            return latest_path

        # Fallback: element screenshot (lower quality, may be cropped, but
        # better than nothing if canvas extraction failed e.g. CORS taint).
        logger.warning("canvas 取圖失敗，回退使用 element screenshot。")
        await captcha.screenshot(path=str(path))
        await captcha.screenshot(path=str(latest_path))
        return latest_path


def _normalize_status(text: str, status_class: str) -> str:
    """Map a 餘票狀態 cell to one of: '>30位' / '30~1位' / '0位'.

    The sr-only text is usually correct, but we cross-check against the
    icon's CSS class so a markup tweak on either side does not silently
    flip a sold-out train into 'available'.
    """
    cls = (status_class or "").lower()
    class_state: str | None = None
    if "times" in cls or "red" in cls or "danger" in cls:
        class_state = "0位"
    elif "exclamation" in cls or "triangle" in cls or "warn" in cls or "yellow" in cls or "orange" in cls:
        class_state = "30~1位"
    elif "check" in cls or "green" in cls:
        class_state = ">30位"

    raw = (text or "").strip()
    if class_state is not None:
        return class_state
    return raw


def _normalize_date(value: str) -> str:
    return value.replace("-", "/")


def _split_train_label(value: str) -> tuple[str, str]:
    normalized = " ".join(value.split())
    match = re.match(r"^(.*?)(\d+)$", normalized)
    if not match:
        return normalized, ""
    return match.group(1).strip(), match.group(2)
