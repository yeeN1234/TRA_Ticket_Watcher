# 🚆 TRA Ticket Watcher

> 台灣鐵路剩餘座位監控工具 — 本機自動化查詢、票況差異比對、即時通知。

以 **FastAPI + SQLite + Playwright** 打造的個人化票況追蹤系統,提供本機 Web UI 管理多個監控任務,當目標班次出現可購票況時主動通知。

---

## ✨ 功能特色

| 功能 | 狀態 |
| --- | :---: |
| 本機 FastAPI Web UI | ✅ |
| 新增 / 編輯監控任務 | ✅ |
| Dashboard 任務總覽 | ✅ |
| 任務詳情頁 | ✅ |
| 啟動 / 暫停 / 立即查詢 | ✅ |
| SQLite 資料持久化 | ✅ |
| 票況差異比對模組 | ✅ |
| 台鐵查詢頁 Playwright selector | 🚧 |
| 真實票況解析 | 🚧 |
| Telegram / Discord 通知 | 🚧 |

---

## 📦 安裝

```bash
# 1. 建立虛擬環境
python -m venv .venv
.venv\Scripts\activate

# 2. 安裝套件
pip install -r requirements.txt

# 3. (選用) 安裝 Playwright 瀏覽器
playwright install chromium
```

---

## 🚀 啟動

```bash
python run.py
```

開啟瀏覽器:

```
http://127.0.0.1:8001
```

> 💡 `run.py` 已處理 Windows 上 Playwright 需要的 `ProactorEventLoop` 設定,直接執行即可。

---

## 🧭 使用方式

1. 進入 **Dashboard**
2. 點選 **「新增監控」**
3. 輸入任務名稱、日期、出發站、抵達站、時間範圍
4. 儲存後進入 **任務詳情**
5. 點選 **「立即查詢」** 觸發查詢流程

> ⚠️ 目前查詢流程會回報 `needs_action`,因為真實台鐵頁面自動化尚未完成。下一步需以 Playwright 錄製台鐵查詢頁欄位 selector,並補進 [`src/tra_watcher/browser.py`](src/tra_watcher/browser.py)。

---

## ⚙️ 設定

複製範例設定檔後填入你的通知 token:

```bash
copy config.example.yml config.yml
```

`config.yml` 已加入 `.gitignore`,不會被推上 git。

---

## 📂 專案結構

```
TRA_tracker/
├── run.py                          # 啟動腳本 (Windows Proactor loop 修正)
├── config.example.yml              # 設定檔範例
├── requirements.txt
├── src/
│   ├── tra_web/
│   │   ├── app.py                  # FastAPI routes
│   │   ├── repository.py           # SQLite 存取
│   │   ├── scheduler.py            # 任務啟動 / 暫停 / 查詢流程
│   │   └── options.py
│   └── tra_watcher/
│       ├── browser.py              # 台鐵查詢入口 (待接 Playwright)
│       ├── parser.py               # 票況解析
│       ├── state.py                # 差異比對
│       └── notifier.py             # 通知模組
├── scripts/                        # 背景執行 / OCR / 探勘小工具
├── data/                           # 執行期產生 (sqlite / captcha / logs)
└── docs/
    └── tra-ticket-watcher-plan.md  # 完整規劃文件
```

---

## 🛠️ 主要技術

- **Web**: FastAPI + Uvicorn
- **資料庫**: SQLite
- **瀏覽器自動化**: Playwright (Chromium)
- **驗證碼**: OCR (`scripts/ocr_captcha.py`)
- **通知**: Telegram Bot / Discord Webhook

---

## 📋 開發路線圖

- [ ] 完成台鐵查詢頁 Playwright selector
- [ ] 真實票況解析與正規化
- [ ] Telegram / Discord 通知串接
- [ ] 自動重試與失敗回報
- [ ] 多帳號 / 多任務並行

詳細規劃見 [`docs/tra-ticket-watcher-plan.md`](docs/tra-ticket-watcher-plan.md)。

---

## 📄 License

本專案採 [MIT License](LICENSE) 授權 — 自由使用、修改、散布,使用風險自負。

```
Copyright (c) 2026 yeeN1234
```

---

## ⚖️ 免責聲明

本工具僅供個人學習與研究使用。使用者應遵守台灣鐵路管理局網站之服務條款,並合理控制查詢頻率,避免對服務端造成負擔。作者不對任何使用本工具產生之後果負責。
