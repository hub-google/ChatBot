# ChatGPT2API Colab 互動測試版（非官方）

[在 Google Colab 開啟 Notebook](https://colab.research.google.com/github/hub-google/ChatBot/blob/chatgpt2api-windows/chatgpt2api-colab/ChatGPT2API_Colab.ipynb)

**用途**：在 Colab 互動式執行階段暫時建置 Linux 版 ChatGPT2API，透過 Colab 內建 Port Proxy 操作上游 Web 管理介面，並在 Notebook 內實際測試 API。**不是對外部署或永久主機**。

## 操作

1. 點上面連結並連線 **CPU** 執行階段，依順序執行「建置」及「啟動」。
2. 啟動後會產生 Colab 原生管理視窗連結；點開該連結，不要在自己的電腦上輸入 127.0.0.1。
3. 執行「取得登入金鑰」，複製私密金鑰到管理畫面，依上游服務方式加入自己有權使用的有效帳號。
4. 分別執行 API 權限驗證、真實文字及真實圖片測試；測試會顯示回應或明確錯誤，不會將沒有登入的情況當作成功。
5. 結束時執行「停止服務」；有敏感資料時，請中斷連線並刪除 Colab 執行階段。

## 功能與驗收

- 固定上游 basketikun/chatgpt2api commit d26fcb98ea0f15b73ef19ac753bacf0344ce33b2，與 Windows 封裝相同。
- build()：使用 Go 1.26 編譯 x86_64 Linux 執行檔；同工作階段第二次不需重編。
- start()：隨機產生管理金鑰、綁定 127.0.0.1:3000，透過 google.colab.output.serve_kernel_port_as_window() 開啟後台。
- auth_test()：正確金鑰呼叫 /v1/models，錯誤金鑰確認收到 401/403。
- text_test()、image_test()：需有有效帳號與相關權限，成功才會顯示生成內容。
- stop()：關閉工作階段的主程式。
- 不使用 Docker、第三方 Tunnel、Cloudflare Workers 或長期背景服務，也不會將金鑰上傳 GitHub。
- 帳號資料、金鑰及資料庫保存在 Colab VM 的暫存目錄，執行階段結束可能消失，勿分享含憑證的輸出。
- API Base URL http://127.0.0.1:3000/v1 僅對這台 Colab VM 有效，不是對外永久網址。

## 自動驗收

.github/workflows/chatgpt2api-colab.yml 使用 Ubuntu runner 驗證 Notebook 格式及程式語法、Linux 編譯、啟動 Web 面板、API 鑑權與停止程序。CI 不具備使用者 ChatGPT 帳號，不會宣稱真實文字或圖片已生成。

## 風險與限制

本專案是第三方 ChatGPT 網頁逆向介接，並非 OpenAI 官方 API。可能因上游服務改版而失效，也有服務條款與帳號限制風險。Google Colab [FAQ](https://research.google.com/colaboratory/intl/zh-TW/faq.html) 限制 Web 服務託管及非互動式用途；此 Notebook 只供使用者手動短時間操作測試，不適合作為公開或 24 小時 API 主機。
