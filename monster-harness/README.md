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


## 研究中心（v0.2）
在本機首頁開啟「多代理研究中心」，或瀏覽 http://127.0.0.1:8765/research 。支援 2–20 分支、每分支 1–500 輪、1–720 小時總預算、獨立方向、GPT/Gemini 交叉審查、分支成果共享、失敗退回、持久化、暫停、重啟恢復、JSON 匯出。配置 researchConcurrency（預設 4，上限 20）。只有獨立驗證器成功及全部固定條件通過，才能完成；時間或輪次耗盡不是完成。模擬永遠標示 DEMO。

研究 runner 是純研究、無外部副作用的本機授權執行器；既有 providers 設定沿用，輸入額外包含 laneId、goal、candidate，sessionId 依分支與角色隔離。explore 回傳 {"summary":"推導及下一步","candidate":null}（完整候選解才填字串）；review 回傳 {"pass":false,"checks":{"C1":false},"findings":"漏洞"}。researchVerify 須由使用者在本機配置可信的獨立命令，收到候選解、固定目標及條件，回傳 {"passed":true,"evidence":"真實驗證紀錄"}。不得以 AI 自評替代。缺少驗證器時不能手動填通過。數學研究建議以固定、經數學家確認的 Lean 定理聲明、固定工具鏈、禁止未證公理/ sorry、隔離執行的驗證程序作為 researchVerify；目前沒有內建 Lean 執行環境或完成此驗證器。未知 runner 錯誤阻塞分支，不重送可能已提交的外部請求。

測試：node research-test.cjs。仍待實測：真實兩家網頁授權 runner、Lean 沙箱驗證、UI 瀏覽器端、跨機器協調、實際 XTANK 驗收。未接入付費 API，未自動擷取消費者網頁輸出。


## Lean 4 獨立驗證器（v0.3）
使用 `lean-runner.cjs`，不信任 AI 的自評。先在自己控制的 Docker 映像預裝 Lean 4 / Mathlib，確認 `lean`、`/bin/sh` 可供非 root 使用者在唯讀、離線容器中執行。映像需固定 digest 或本機 image ID，不自動拉取。複製 `lean-verify.example.json` 為本機 `lean-verify.local.json`，填入經獨立確認的目標文字、固定定理聲明與條件（必須與控制台完全一致），以及映像 ID。於 HARNESS_CONFIG 的本機 JSON 設定 `"leanVerify":["node","/absolute/path/lean-runner.cjs","/absolute/path/lean-verify.local.json"]`，重啟後選擇 Lean 模式。候選解僅允許 proof term，不是完整 Lean 檔案；檢查退出碼及 `#print axioms` 白名單（propext、Classical.choice、Quot.sound）。禁止任意新增公理、sorry 及 native_decide；Docker 離線、唯讀、非 root、有限記憶體。這是防禦性驗證原型，字元檢查不是完整 Lean parser，不能視為可安全執行敵意程式的保證；仍須可信映像、人工確認題目形式化、依賴及安全審查。實際 Lean Docker 尚未在本次環境跑過。
測試命令：`node lean-test.cjs`（協定檢查），`node integration-test.cjs`（HTTP、重啟、拒絕偽造驗證、匯出）。
