# ChatGPT2API Colab 一鍵操作版

[直接開啟 Google Colab](https://colab.research.google.com/github/hub-google/ChatBot/blob/chatgpt2api-windows/chatgpt2api-colab/ChatGPT2API_Colab.ipynb)

## 使用方法

只有一個 Colab 程式碼區塊。連線 CPU 執行階段，按該區塊左側的 ▶，自動完成 Linux 建置、選用的加密備份還原、啟動及 API 鑑權。完成後顯示管理後台連結及「開啟管理後台」「顯示登入金鑰」「保存設定」「停止服務」「重新啟動」按鈕。第一次仍需在管理介面自行授權有權使用的帳號。

## 選用的持久化設定

在 Colab 左側秘密金鑰新增 CHATGPT2API_BACKUP_PASSWORD（至少 16 字元隨機長密碼），允許 Notebook 存取並保留備份勾選。首次掛載 Google Drive 可能需要授權；未設定密碼則以暫存模式啟動，不掛載 Drive。點保存設定或正常停止才會加密保存至 MyDrive/ChatGPT2API/private-state.enc。備份包含設定、管理金鑰、SQLite 一致性快照，使用 PBKDF2 與 Fernet 加密認證；不包含生成圖片檔、日誌或原始碼。重新啟動新 VM 自動還原已保存內容；若執行階段已有資料不會覆蓋。沒有保存就中斷執行階段，未保存的修改可能消失。請保管好備份密碼。

## 驗收與限制

固定上游 basketikun/chatgpt2api commit d26fcb98ea0f15b73ef19ac753bacf0344ce33b2；Windows 版及 main 分支不變。CI 實際執行 Linux 一鍵建置、啟動、API 鑑權、重複啟動、Web 首頁、加密備份及還原、停止。CI 不具備真實 ChatGPT 帳號，也不能代替 Colab 瀏覽器/Drive 操作驗收。

僅監聽 127.0.0.1:3000，透過 Colab 原生視窗操作。這不是公開 API 或長期部署。本工具為非官方介接，可能失效或涉及服務條款。僅供允許的個人互動測試，不提供公開隧道或常駐服務。