"""Interactive, private Colab chat. Separate provider histories, no paid fallback."""
import html
import json
import re
import urllib.request
import urllib.error

GEMINI_MODELS = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")


def gemini_key():
    from google.colab import userdata
    try:
        key = userdata.get("GEMINI_API_KEY")
    except Exception:
        raise RuntimeError("請在 Colab 左側「秘密金鑰」新增 GEMINI_API_KEY，並授權 Notebook 存取。") from None
    if not isinstance(key, str) or not key.strip():
        raise RuntimeError("GEMINI_API_KEY 尚未設定。")
    return key.strip()


def gemini_reply(key, model, messages):
    if model not in GEMINI_MODELS:
        raise ValueError("請選擇目前支援免費方案的 Gemini 模型。")
    contents = [{"role": "model" if m["role"] == "assistant" else "user",
                 "parts": [{"text": m["content"]}]} for m in messages]
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/" + model + ":generateContent",
        data=json.dumps({"contents": contents,
                         "generationConfig": {"maxOutputTokens": 4096}}, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
    with urllib.request.urlopen(request, timeout=180) as response:
        data = json.load(response)
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini 沒有回覆；可能遭內容限制或模型暫不可用。")
    parts = candidates[0].get("content", {}).get("parts", [])
    answer = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    if not answer.strip():
        raise RuntimeError("Gemini 沒有回傳可顯示的文字。")
    return answer


def gpt_reply(app, model, messages):
    result = app._api("/v1/chat/completions", key=app._key(), method="POST", timeout=180,
                      payload={"model": model, "messages": messages, "stream": False})
    answer = result.get("choices", [{}])[0].get("message", {}).get("content")
    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("GPT 沒有回傳有效文字。")
    return answer


class ChatSession:
    def __init__(self):
        self.histories = {"GPT": [], "Gemini": []}

    def send(self, provider, model, prompt, reply):
        prompt = prompt.strip()
        if not prompt:
            raise ValueError("請先輸入訊息。")
        history = self.histories[provider]
        pending = [*history, {"role": "user", "content": prompt}]
        answer = reply(model, pending)
        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("未取得有效回覆。")
        history.extend([pending[-1], {"role": "assistant", "content": answer}])
        return answer

    def clear(self, provider):
        self.histories[provider].clear()


def error_text(error):
    if isinstance(error, urllib.error.HTTPError):
        code = error.code
        if code in (401, 403):
            return "授權失敗（HTTP %s）。請確認帳號或 API 金鑰有效。" % code
        if code == 429:
            return "已達使用額度或速率限制（429）。請稍後再試，不會切換付費服務。"
        return "服務請求失敗（HTTP %s）。請檢查模型及帳號狀態。" % code
    if isinstance(error, (TimeoutError, urllib.error.URLError)):
        return "連線失敗或逾時，請確認服務狀態後重試。"
    return str(error) if isinstance(error, (RuntimeError, ValueError)) else "操作失敗，請重新檢查設定。"


def show_chat(app, backup=None, initial="GPT"):
    import ipywidgets as w
    from IPython.display import display, clear_output

    session = ChatSession()
    backend = {"GPT": [], "Gemini": False}
    busy = False
    provider = w.ToggleButtons(options=["GPT", "Gemini"], value=initial, description="服務")
    model = w.Dropdown(description="模型", options=["auto"], layout=w.Layout(width="95%"))
    state = w.HTML()
    transcript = w.HTML(layout=w.Layout(width="100%"))
    prompt = w.Textarea(placeholder="輸入訊息，按「送出」", layout=w.Layout(width="100%", height="100px"))
    send = w.Button(description="送出", button_style="primary", icon="paper-plane")
    fresh = w.Button(description="新對話", icon="plus")
    refresh = w.Button(description="連線／更新模型", icon="refresh")
    settings = w.Button(description="GPT 帳號設定", icon="cog")
    reveal = w.Button(description="顯示管理金鑰", icon="key")
    key_box = w.Text(description="管理金鑰", layout=w.Layout(width="100%", display="none"))
    save = w.Button(description="保存設定", icon="save")
    stop = w.Button(description="停止 GPT", button_style="danger", icon="stop")
    details = w.Output()
    help_box = w.HTML()
    widgets = [provider, model, send, fresh, refresh, settings, reveal, save, stop, prompt]

    def status(message, bad=False):
        color = "#a12626" if bad else "#16703b"
        state.value = '<div style="padding:9px 0;color:'+color+'">'+html.escape(message)+'</div>'

    def render(pending=None):
        messages = session.histories[provider.value]
        if pending:
            messages = [*messages, {"role":"user","content":pending}]
        blocks = []
        for m in messages:
            who = "你" if m["role"] == "user" else provider.value
            bg = "#eef3fb" if m["role"] == "user" else "#f4f5f6"
            blocks.append('<div style="padding:10px 14px;margin:8px 0;border-radius:10px;background:'+bg+';color:#17212e">'
                          +'<b>'+who+'</b><div style="white-space:pre-wrap;overflow-wrap:anywhere">'
                          +html.escape(m["content"])+'</div></div>')
        transcript.value = '<div style="max-height:480px;overflow:auto;padding:8px 0">'+(
            "".join(blocks) if blocks else '<p>開始新的對話。請輸入你的問題。</p>')+'</div>'

    def set_busy(value):
        nonlocal busy
        busy = value
        for item in widgets:
            item.disabled = value
        if not value:
            sync()

    def sync():
        is_gpt = provider.value == "GPT"
        running = app._alive(app._pid())
        for item in (settings, reveal, save, stop):
            item.layout.display = "flex" if is_gpt else "none"
        settings.disabled = not running
        reveal.disabled = not running
        save.disabled = not running or backup is None
        stop.disabled = not running
        send.disabled = not (bool(backend["GPT"]) and running if is_gpt else backend["Gemini"])
        if not is_gpt:
            key_box.value = ""
            key_box.layout.display = "none"
            reveal.description = "顯示管理金鑰"
        help_box.value = (
            '<small>GPT 首次使用須完成帳號授權；設定後按「連線／更新模型」。</small>' if is_gpt else
            '<small>Gemini 使用 Google 官方 API 免費方案支援的模型；請使用未啟用付費帳單的專案。'
            ' 首次到 <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">Google AI Studio 建立金鑰</a>，'
            ' 存入 Colab 秘密金鑰 GEMINI_API_KEY，再按連線。不會自動切換付費模型。</small>')

    def connect(_=None):
        if busy:
            return
        set_busy(True)
        current = provider.value
        status("正在連線…")
        try:
            if current == "GPT":
                with details:
                    clear_output(wait=True)
                    backend["GPT"] = app.launch(backup)
                names = [name for name in backend["GPT"]
                         if isinstance(name, str) and not re.search(r"image|audio|tts|transcrib|embedding|research", name, re.I)]
                backend["GPT"] = names
                model.options = names or ["auto"]
                model.value = "auto" if "auto" in names else model.options[0]
                status("GPT 已就緒，可以輸入訊息。" if names else "服務已啟動，尚無可用模型。請先完成 GPT 帳號設定。", not bool(names))
            else:
                gemini_key()
                backend["Gemini"] = True
                model.options = GEMINI_MODELS
                model.value = GEMINI_MODELS[0]
                status("Gemini 金鑰已載入。送出訊息時驗證實際額度及模型權限。")
        except Exception as error:
            backend[current] = [] if current == "GPT" else False
            status(error_text(error), True)
        finally:
            set_busy(False)

    def on_provider(change):
        if busy:
            return
        render()
        connect()

    def submit(_):
        if busy or not prompt.value.strip():
            return
        current, chosen, question = provider.value, model.value, prompt.value.strip()
        set_busy(True)
        render(question)
        status(current+" 回覆中…")
        try:
            if current == "GPT":
                if not app._alive(app._pid()) or not backend["GPT"]:
                    raise RuntimeError("GPT 尚未就緒，請先連線及完成帳號設定。")
                fn = lambda selected, messages: gpt_reply(app, selected, messages)
            else:
                key = gemini_key()
                fn = lambda selected, messages: gemini_reply(key, selected, messages)
            session.send(current, chosen, question, fn)
            prompt.value = ""
            status(current+" 已回覆。")
        except Exception as error:
            status(error_text(error), True)
        finally:
            render()
            set_busy(False)

    def account(_):
        with details:
            clear_output(wait=True)
            app.panel()

    def show_key(_):
        if key_box.layout.display == "none":
            key_box.value = app._key()
            key_box.layout.display = "flex"
            reveal.description = "隱藏管理金鑰"
        else:
            key_box.value = ""
            key_box.layout.display = "none"
            reveal.description = "顯示管理金鑰"

    def save_state(_):
        set_busy(True)
        try:
            app.backup_state(*backup)
            status("加密設定已保存。")
        except Exception as error:
            status(error_text(error), True)
        finally:
            set_busy(False)

    def stop_service(_):
        set_busy(True)
        try:
            app.stop()
            backend["GPT"] = []
            if backup:
                app.backup_state(*backup)
            status("GPT 已停止。可切換 Gemini 或重新連線。")
        except Exception as error:
            status(error_text(error), True)
        finally:
            key_box.value = ""
            key_box.layout.display = "none"
            set_busy(False)

    def reset(_):
        session.clear(provider.value)
        prompt.value = ""
        render()

    provider.observe(on_provider, names="value")
    send.on_click(submit)
    fresh.on_click(reset)
    refresh.on_click(connect)
    settings.on_click(account)
    reveal.on_click(show_key)
    save.on_click(save_state)
    stop.on_click(stop_service)
    display(w.VBox([w.HTML("<h2 style='margin:0'>GPT / Gemini 聊天室</h2>"), provider, model, state,
                    transcript, prompt, w.HBox([send, fresh, refresh], layout=w.Layout(flex_flow="row wrap")),
                    help_box, w.HBox([settings, reveal, save, stop], layout=w.Layout(flex_flow="row wrap")),
                    key_box, details], layout=w.Layout(width="100%")))
    render()
    connect()
    return session
