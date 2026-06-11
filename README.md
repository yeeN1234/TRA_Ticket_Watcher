# TRA Ticket Watcher

台灣鐵路剩餘座位監控工具。第一版先提供本機 Web UI、監控任務管理、SQLite 儲存，以及後續接 Playwright 查詢的核心架構。

## 目前狀態

已完成：

- 本機 FastAPI Web UI。
- 新增、編輯監控任務。
- Dashboard 任務總覽。
- 任務詳情頁。
- 啟動、暫停、立即查詢流程。
- SQLite 資料庫初始化。
- 票況差異比對模組。

尚未完成：

- 實際台鐵查詢頁 Playwright selector。
- 真實票況解析。
- Telegram / Discord 通知串接。

## 安裝

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

若要接 Playwright 實際瀏覽器查詢，還需要：

```bash
playwright install chromium
```

## 啟動

```bash
uvicorn tra_web.app:app --reload --app-dir src --port 8765
```

開啟：

```text
http://127.0.0.1:8765
```

## 第一版使用方式

1. 進入 Dashboard。
2. 點選「新增監控」。
3. 輸入任務名稱、日期、出發站、抵達站、時間範圍。
4. 儲存後可進入任務詳情。
5. 點選「立即查詢」會走到查詢流程。

目前查詢流程會回報 `needs_action`，因為真實台鐵頁面自動化尚未接上。下一步需要用 Playwright 錄製台鐵查詢頁欄位 selector，並補進 `src/tra_watcher/browser.py`。

## 主要檔案

- `src/tra_web/app.py`：FastAPI routes。
- `src/tra_web/repository.py`：SQLite 存取。
- `src/tra_web/scheduler.py`：任務啟動、暫停、查詢流程。
- `src/tra_watcher/browser.py`：台鐵查詢入口，下一步要接 Playwright。
- `src/tra_watcher/state.py`：票況差異比對。
- `docs/tra-ticket-watcher-plan.md`：完整規劃文件。
