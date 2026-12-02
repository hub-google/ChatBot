# Gemini 網頁版介接研究（2026-12-02）

## 使用者需求

以自己既有的 Google 帳號登入 Gemini 消費者網頁版，不是以 Google AI Studio / Developer API 取代。希望在雲端 Colab 一鍵啟動後可以直接聊天，並保留網頁版產品功能。不能把開啟另一個網頁或模擬回覆當作完成。

## 現有開源方案

| 專案 | 原理 | 限制與採用判斷 |
|---|---|---|
| [HanaokaYuzu/Gemini-API](https://github.com/HanaokaYuzu/Gemini-API) | Python 非官方網頁協議包裝；截至查閱約 3.9k stars | 成熟參考，但需要瀏覽器工作階段憑證，近期 Google 登入變動尚需驗證；不直接搬運憑證至 Colab |
| [xwteam/gemini2api](https://github.com/xwteam/gemini2api) | 網頁工作階段代理 | 2026-11-24 changelog 1.6.55 記錄 11-20 登入變動，較舊方案可能失效；不使用其工作階段憑證轉送或帳號池 |
| [zexadev/gemini-web2api-go](https://github.com/zexadev/gemini-web2api-go/releases) | Go 網頁代理 | v4.31.1 記錄相同登入變更；不是官方穩定介接 |
| [czarflix/GeminiCustomAPI](https://github.com/czarflix/GeminiCustomAPI) | Playwright 操作真實網頁、使用者親自登入、獨立本機瀏覽器 profile | 較貼近需求；本機實驗，需可見瀏覽器，非完整產品能力 |
| [jeffrey-nz/browser-ai-bridge](https://github.com/jeffrey-nz/browser-ai-bridge) | 本機 Chrome/Playwright 瀏覽器橋接 | 可研究正常登入及會話隔離；不是已驗證的 Colab 雲端方案 |
| [google-gemini/gemini-cli](https://github.com/google-gemini/gemini-cli) | 官方 Google 帳號登入的 CLI | 不等於 Gemini 消費者網頁版；其授權不應挪用給第三方網頁代理 |

## 方向

優先研究保留使用者本機正常登入的瀏覽器橋接，而非將 Google 帳號工作階段憑證交給遠端 VM。Colab 雲端 VM 和使用者 Chrome 不共享登入狀態；若未來採用本機瀏覽器橋接，仍需實際驗證 Colab 與本機之間的安全連接、使用者授權、瀏覽器限制及 Google 條款。不得以規避驗證或限制的方式運作。Google 官方網頁仍是完整產品功能的基準。

## 驗收門檻

- 使用者在 Google 官方介面正常登入，不要求開發者 API Key，不將帳號密碼或登入憑證傳入 Notebook。
- 雲端 Colab 一鍵啟動，於 Notebook 送出真實問題，能顯示真實 Gemini 回覆，第二輪保留上下文。
- 登入過期、帳號限制或網路錯誤明確提示，不偽造成功，不換用付費 API。
- 逐項驗證檔案、圖片、研究等功能；未驗證不能宣稱支援完整網頁版。
- 目前僅移除不符合需求的 API 路線，原生網頁入口只是暫時可用的獨立功能。上述 Colab 內嵌驗收尚未完成。

參考：[Colab local runtimes](https://research.google.com/colaboratory/local-runtimes.html)、[Google Terms](https://policies.google.com/terms)、[Gemini Apps sign-in](https://support.google.com/gemini/answer/13278668)、[Gemini CLI terms](https://github.com/google-gemini/gemini-cli/blob/main/docs/resources/tos-privacy.md)。
