# Monster Harness — v0.1
獨立於 ChatGPT2API 的本機任務調度器。無付費 AI API 金鑰、無自動擷取消費者網站、無登入憑證匯出。原有 LINE / Windows / Colab 功能不改動。

## 啟動
Node.js 20+，無 npm 依賴。於此資料夾執行 `node server.cjs`，開啟 http://127.0.0.1:8765 。Windows 可執行 start.cmd。
測試：`node test.cjs`。按「執行模擬示範」可檢查第一輪失敗、退回、第二輪通過。模擬結果明確標示，不代表真實專案。
建立真實任務、填入 PRD 驗收項目、指定 GPT/Gemini 執行與監督角色。相同模型使用獨立角色 ID；人工網頁交接時自行開啟不同對話。

## 自動執行
本機工作機每秒尋找待執行任務；執行者 → 獨立驗證 → 監督者 → 不通過則自動退回。只有全部條件及驗證通過才能完成。重複三次相同缺失、輪次上限、執行錯誤時阻塞而非假裝完成。任務狀態保存在 .state/jobs.json；重啟時未確定外部副作用的執行標示阻塞。僅允許 localhost。
預設真實任務為人工網頁交接。經服務授權的外部執行器可以透過本機設定檔接入（不限定 API；本系統沒有內建付費 API 或非官方消費者網頁自動擷取）。設定環境變數 HARNESS_CONFIG 指向本機 JSON：
```json
{"providers":{"GPT":["/path/to/authorized-gpt-runner"],"Gemini":["/path/to/authorized-gemini-runner"]},"verify":["/path/to/project-verifier"],"cwd":"/path/to/workspace","timeoutMs":600000}
```
此為介面範例，非已存在的 runner。以 stdin 傳入一行 JSON（jobId,role,provider,sessionId,round,prompt,criteria,verification），stdout 回傳 JSON：work 為字串；verify 為 {"passed":true,"evidence":"真實測試日誌與 commit"}；review 為 {"pass":true,"checks":{"C1":true},"findings":""}。runner 路徑僅由本機使用者設定，不由模型生成；verify 應獨立執行測試並保存證據。手動驗證需使用者明確確認，並標示人工。
消費者網頁自動擷取受服務條款限制；未獲授權的自動網頁接入不提供。不規避限流、驗證或登入限制。不得把網頁捷徑或模擬當成真實無人監督驗收。

## 驗收狀態
核心狀態機：測試 worker 自稱完成、測試失敗、缺少驗收項目、全部通過、輪次上限、階段不符、缺少條件。
尚未完成：實際兩家網頁版全自動授權接入、真實 XTANK 端到端、瀏覽器 UI 實測、跨機器分散式執行、工作區隔離及證據簽章、Colab 一鍵常駐部署。使用者明確要求網頁版，不能以 CLI 或付費 API 假裝完成。
