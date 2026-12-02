# GPT 一鍵聊天室 / Gemini 原生網頁入口

[開啟 Colab](https://colab.research.google.com/github/hub-google/ChatBot/blob/chatgpt2api-windows/chatgpt2api-colab/ChatGPT2API_Colab.ipynb)

按唯一執行按鈕，在 Notebook 使用 GPT。Gemini 選項暫時只開啟官方 Gemini 網頁，使用自己的 Google 帳號正常登入，保留原生功能。**尚未完成 Colab 內嵌 Gemini 聊天**，不將此入口視為完成。已移除 Gemini Developer API 和金鑰需求。不匯出或傳送 Google 登入憑證。

研究比較與後續驗收要求見 [GEMINI_WEB_REVIEW.md](GEMINI_WEB_REVIEW.md)。

## 選用的持久化設定

在 Colab 左側秘密金鑰新增 CHATGPT2API_BACKUP_PASSWORD（至少 16 字元隨機長密碼），允許 Notebook 存取並保留備份勾選。首次掛載 Google Drive 可能需要授權；未設定密碼則以暫存模式啟動，不掛載 Drive。點保存設定或正常停止才會加密保存至 MyDrive/ChatGPT2API/private-state.enc。備份包含設定、管理金鑰、SQLite 一致性快照，使用 PBKDF2 與 Fernet 加密認證；不包含生成圖片檔、日誌或原始碼。重新啟動新 VM 自動還原已保存內容；若執行階段已有資料不會覆蓋。沒有保存就中斷執行階段，未保存的修改可能消失。請保管好備份密碼。

## 驗收與限制

固定上游 basketikun/chatgpt2api commit d26fcb98ea0f15b73ef19ac753bacf0344ce33b2；Windows 版及 main 分支不變。CI 實際執行 Linux 一鍵建置、啟動、API 鑑權、重複啟動、Web 首頁、加密備份及還原、停止。CI 不具備真實 ChatGPT 帳號，也不能代替 Colab 瀏覽器/Drive 操作驗收。

僅監聽 127.0.0.1:3000，透過 Colab 原生視窗操作。這不是公開 API 或長期部署。本工具為非官方介接，可能失效或涉及服務條款。僅供允許的個人互動測試，不提供公開隧道或常駐服務。