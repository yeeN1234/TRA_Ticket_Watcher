# 台灣鐵路監票機器人規劃

## 目標

建立一個固定監控台鐵剩餘座位查詢頁面的工具，依照預先設定的路線、日期與時間範圍定期刷新查詢結果。當票數或票況狀態發生變化時，主動通知使用者。

監控頁面：

https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime

## 功能範圍

### 第一階段

- 固定查詢單一路線。
- 固定查詢乘車日期。
- 固定查詢時間範圍。
- 定時刷新查詢結果。
- 擷取查詢結果中的車次、車種、出發時間、抵達時間與票況。
- 與上一輪查詢結果比對。
- 只有票況變化時才通知。
- 遇到驗證碼或查詢失敗時發出錯誤通知。

### 第二階段

- 支援多組路線設定。
- 支援多個日期或連續日期監控。
- 支援 Web UI 修改監控條件。
- 儲存歷史票況。
- 支援手動暫停、恢復、立即查詢。


這個工具只做票況監控與通知，避免對台鐵網站造成過大負擔。

## 建議技術棧

- Python 3
- Playwright
- BeautifulSoup 或 Playwright locator
- JSON 或 SQLite 儲存狀態
- Telegram Bot、Discord Webhook 或 LINE Notify 替代方案
- Windows 工作排程器或背景常駐程式

若需要互動式畫面，建議加入：

- FastAPI
- SQLite
- Jinja2 或 React / Vue
- WebSocket 或 Server-Sent Events
- Tailwind CSS 或簡單 CSS component style

## 系統架構

```text
config.yml
   |
   v
TRA watcher
   |
   +-- Browser automation
   |      |
   |      +-- Open TRA query page
   |      +-- Fill route/date/time fields
   |      +-- Submit query
   |      +-- Parse result table
   |
   +-- State store
   |      |
   |      +-- Load previous result
   |      +-- Compare current result
   |      +-- Save latest result
   |
   +-- Notifier
          |
          +-- Send change notification
          +-- Send error notification
```

加入互動式畫面後，建議架構如下：

```text
Browser UI
   |
   v
FastAPI backend
   |
   +-- Watch job manager
   |      |
   |      +-- Start watcher
   |      +-- Stop watcher
   |      +-- Trigger manual check
   |
   +-- TRA watcher core
   |      |
   |      +-- Browser automation
   |      +-- Result parser
   |      +-- State diff
   |
   +-- SQLite
   |      |
   |      +-- Watch profiles
   |      +-- Latest status
   |      +-- Status history
   |      +-- Notification logs
   |
   +-- Notifier
          |
          +-- Telegram / Discord / LINE-compatible notification
```

## 設定檔設計

範例：

```yaml
route:
  date: "2026/06/20"
  from_station: "臺北"
  to_station: "花蓮"
  time_type: "departure"
  start_time: "08:00"
  end_time: "12:00"

watch:
  interval_seconds: 120
  only_notify_on_change: true
  headless: false

notify:
  type: "telegram"
  telegram_bot_token: ""
  telegram_chat_id: ""
```

### 設定說明

- `date`：乘車日期。
- `from_station`：出發站。
- `to_station`：抵達站。
- `time_type`：查詢方式，建議先支援 `departure`。
- `start_time`：查詢起始時間。
- `end_time`：查詢結束時間。
- `interval_seconds`：刷新間隔，建議 120 秒以上。
- `headless`：是否隱藏瀏覽器。初期建議設為 `false`，方便處理驗證碼。
- `only_notify_on_change`：是否只在狀態變化時通知。

有互動式畫面後，設定檔可以作為預設值，實際監控條件則存進 SQLite。這樣使用者可以在畫面上新增、修改、暫停監控任務，不需要每次手動改檔案。

## 互動式畫面規劃

### 目標

提供一個本機 Web UI，讓使用者可以用瀏覽器管理監票任務、查看即時票況、看到歷史變化，並在需要人工處理驗證碼時快速知道目前卡在哪裡。

初期建議先做本機使用，不做公開網路服務。

### 頁面規劃

#### Dashboard

顯示所有監控任務的總覽：

- 任務名稱。
- 路線。
- 乘車日期。
- 時間範圍。
- 目前狀態。
- 最近查詢時間。
- 最近一次票況變化。
- 是否正在執行。
- 是否需要人工處理。

可執行操作：

- 啟動任務。
- 暫停任務。
- 立即查詢。
- 編輯任務。
- 查看詳情。

#### Watch Detail

顯示單一任務的完整票況：

- 查詢條件。
- 目前查詢結果表格。
- 各車次票況。
- 與上一輪相比的變化標記。
- 最近錯誤訊息。
- 查詢歷史。
- 通知紀錄。

票況表格建議欄位：

- 車次。
- 車種。
- 出發時間。
- 抵達時間。
- 行車時間。
- 票況。
- 上次狀態。
- 最近變更時間。

#### Create / Edit Watch

建立或修改監控任務：

- 任務名稱。
- 乘車日期。
- 出發站。
- 抵達站。
- 查詢方式：依出發時間或抵達時間。
- 起始時間。
- 結束時間。
- 刷新間隔。
- 是否啟用通知。
- 通知條件。

通知條件可以先支援：

- 任何票況變化都通知。
- 只有從無座變有座才通知。
- 只監控指定車次。

#### Browser / Verification Status

如果查詢頁需要人工處理，畫面需要顯示：

- 目前是否遇到驗證碼。
- 最近一次失敗原因。
- 處理建議。
- 開啟可見瀏覽器的狀態。

初版可以不把瀏覽器嵌進 Web UI，只顯示狀態，讓 Playwright 開一個可見瀏覽器視窗讓使用者手動處理。

#### Settings

系統設定：

- 預設刷新間隔。
- Playwright 是否使用 headless。
- 通知服務設定。
- Telegram bot token。
- Telegram chat id。
- Discord webhook URL。
- 錯誤重試次數。
- log 保留天數。

敏感資料不應直接顯示完整內容，只顯示是否已設定。

### UI 狀態設計

任務狀態建議定義：

```text
idle          尚未啟動
running       監控中
paused        已暫停
checking      查詢中
changed       最近有票況變化
error         查詢錯誤
needs_action  需要人工處理
```

票況變化狀態：

```text
unchanged     無變化
new           新出現車次
removed       車次消失
improved      票況變好，例如無座變有座
worsened      票況變差，例如有座變無座
changed       其他文字變化
```

### 前端互動方式

初版可以採用伺服器渲染：

- FastAPI
- Jinja2 templates
- 少量 JavaScript
- HTMX 或原生 fetch

優點：

- 開發速度快。
- 部署簡單。
- 適合本機工具。

如果後續需要更完整的操作體驗，再改成：

- React 或 Vue 前端。
- FastAPI REST API。
- WebSocket 即時更新。

### 即時更新

有兩種做法：

#### 簡單版

前端每 10 到 30 秒呼叫 API：

```text
GET /api/watches
GET /api/watches/{watch_id}
```

#### 進階版

使用 WebSocket 或 Server-Sent Events：

```text
GET /events
```

當任務狀態或票況改變時，後端主動推送事件給前端。

初版建議先用簡單輪詢，降低複雜度。

### API 草案

```text
GET    /                          Dashboard
GET    /watches/new               新增任務頁
POST   /watches                   建立任務
GET    /watches/{watch_id}        任務詳情
GET    /watches/{watch_id}/edit   編輯任務頁
POST   /watches/{watch_id}        更新任務
POST   /watches/{watch_id}/start  啟動任務
POST   /watches/{watch_id}/pause  暫停任務
POST   /watches/{watch_id}/check  立即查詢
GET    /settings                  系統設定頁
POST   /settings                  更新系統設定
```

JSON API：

```text
GET /api/watches
GET /api/watches/{watch_id}
GET /api/watches/{watch_id}/history
GET /api/watches/{watch_id}/logs
```

### 資料表規劃

#### watches

```text
id
name
date
from_station
to_station
time_type
start_time
end_time
interval_seconds
notify_enabled
notify_policy
status
last_checked_at
last_changed_at
created_at
updated_at
```

#### train_status_snapshots

```text
id
watch_id
checked_at
raw_result_json
created_at
```

#### train_status_items

```text
id
snapshot_id
train_no
train_type
departure_time
arrival_time
duration
status_text
change_type
created_at
```

#### notification_logs

```text
id
watch_id
event_type
message
sent_at
success
error_message
```

#### app_settings

```text
key
value
updated_at
```

## 互動式版本專案目錄建議

```text
TRA_tracker/
  docs/
    tra-ticket-watcher-plan.md
  src/
    tra_watcher/
      __init__.py
      config.py
      browser.py
      parser.py
      state.py
      notifier.py
      scheduler.py
      main.py
    tra_web/
      __init__.py
      app.py
      routes.py
      models.py
      repository.py
      templates/
        base.html
        dashboard.html
        watch_detail.html
        watch_form.html
        settings.html
      static/
        app.css
        app.js
  tests/
    test_state_diff.py
    test_parser.py
    test_repository.py
  config.example.yml
  requirements.txt
  README.md
```

## 互動式版本實作里程碑

### Milestone UI-1：本機 Web UI 骨架

- 建立 FastAPI app。
- 建立 Dashboard 空畫面。
- 建立 SQLite 連線。
- 可以新增、編輯、刪除監控任務。

### Milestone UI-2：任務控制

- Dashboard 顯示任務列表。
- 支援啟動、暫停、立即查詢。
- 顯示最近查詢時間與任務狀態。

### Milestone UI-3：票況詳情

- 顯示最新查詢結果。
- 顯示票況變化標記。
- 顯示查詢歷史。

### Milestone UI-4：通知與設定

- 在 UI 設定通知方式。
- 提供測試通知按鈕。
- 顯示通知紀錄。

### Milestone UI-5：驗證碼與錯誤處理

- 偵測需要人工處理的狀態。
- Dashboard 顯示 `needs_action`。
- 任務詳情顯示錯誤原因與處理建議。

## 查詢流程

1. 啟動 Playwright。
2. 開啟台鐵剩餘座位查詢頁。
3. 載入設定檔。
4. 填入日期、出發站、抵達站與時間範圍。
5. 送出查詢。
6. 等待結果表格出現。
7. 解析查詢結果。
8. 與上一輪狀態比對。
9. 若有變化，送出通知。
10. 儲存本輪狀態。
11. 等待下一輪查詢。

## 狀態資料格式

範例：

```json
{
  "query": {
    "date": "2026/06/20",
    "from_station": "臺北",
    "to_station": "花蓮",
    "start_time": "08:00",
    "end_time": "12:00"
  },
  "checked_at": "2026-06-09T12:00:00+08:00",
  "trains": [
    {
      "train_no": "408",
      "train_type": "普悠瑪",
      "departure_time": "08:15",
      "arrival_time": "10:30",
      "status": "有座"
    }
  ]
}
```

## 比對規則

以 `train_no`、`departure_time`、`arrival_time` 作為主要識別鍵。

需要通知的情境：

- 新增車次。
- 車次消失。
- 票況文字改變。
- 原本無座變成有座。
- 原本有座變成無座。
- 查詢結果從失敗恢復正常。

不需要通知的情境：

- 查詢成功但票況完全相同。
- 頁面載入較慢但重試後成功。

## 通知格式

範例：

```text
台鐵票況變更

臺北 -> 花蓮
日期：2026/06/20
時段：08:00-12:00

408 普悠瑪
08:15 -> 10:30
狀態：無座 -> 有座
```

錯誤通知範例：

```text
台鐵監票查詢失敗

原因：頁面要求驗證碼
處理方式：請開啟監控瀏覽器並手動完成驗證
```

## 驗證碼與限制處理

台鐵頁面可能因為驗證機制要求人工驗證。工具不應嘗試破解驗證碼。

建議策略：

- 查詢間隔設為 2 到 5 分鐘。
- 初期使用可見瀏覽器模式。
- 保留 browser context 與 cookie。
- 偵測到驗證碼時暫停查詢。
- 發送通知請使用者手動處理。
- 驗證完成後自動恢復查詢。

## 專案目錄建議

```text
TRA_tracker/
  docs/
    tra-ticket-watcher-plan.md
  src/
    tra_watcher/
      __init__.py
      config.py
      browser.py
      parser.py
      state.py
      notifier.py
      main.py
  tests/
    test_state_diff.py
    test_parser.py
  config.example.yml
  requirements.txt
  README.md
```

## 實作里程碑

### Milestone 1：手動查詢自動化

- 安裝 Playwright。
- 開啟查詢頁。
- 自動填入固定條件。
- 送出查詢。
- 確認結果頁能成功載入。

### Milestone 2：結果解析

- 找出結果表格 selector。
- 將表格內容轉成結構化 JSON。
- 補上空結果與錯誤頁面處理。

### Milestone 3：狀態比對

- 建立 `last_state.json`。
- 實作票況差異比對。
- 只在變化時產生事件。

### Milestone 4：通知

- 先接 Telegram 或 Discord Webhook。
- 發送票況變更通知。
- 發送錯誤通知。

### Milestone 5：常駐執行

- 加入輪詢排程。
- 加入 log。
- 加入重試。
- 支援 Windows 工作排程器啟動。

## 初版 CLI 設計

```bash
python -m tra_watcher --config config.yml
```

可選參數：

```bash
python -m tra_watcher --config config.yml --once
python -m tra_watcher --config config.yml --headless
python -m tra_watcher --config config.yml --notify-test
```

## 風險與注意事項

- 台鐵頁面 selector 可能改版，需要維護。
- 網站可能因查詢頻率太高觸發驗證。
- 如果頁面結果是動態渲染，需要使用 Playwright 等瀏覽器自動化工具。
- 通知服務 token 需放在 `.env` 或本機設定，不應提交到 Git。
- 若長期部署在雲端，IP 可能更容易被要求驗證。

## 建議下一步

1. 建立 Python 專案骨架。
2. 安裝 Playwright。
3. 用可見瀏覽器完成第一版查詢流程。
4. 確認台鐵頁面的實際欄位 selector。
5. 再開始寫 parser 與通知。
