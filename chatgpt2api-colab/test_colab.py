"""CI: one-click notebook, native Linux lifecycle and encrypted backup round-trip."""
import json
import sqlite3
from pathlib import Path
import tempfile
import sys
import urllib.request

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import colab_runner as app


def verify_notebook():
    nb = json.loads((here / "ChatGPT2API_Colab.ipynb").read_text())
    assert nb["nbformat"] == 4
    assert nb["metadata"]["colab"]["private_outputs"]
    cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(cells) == 1, "Exactly one runnable Colab cell is required."
    cell = cells[0]
    source = "".join(cell["source"])
    compile(source, "notebook:one-click", "exec")
    assert cell["metadata"]["cellView"] == "form"
    assert "chat_ui.show_chat(app, backup" in source
    assert "app.stop()" not in source
    assert cell["execution_count"] is None and not cell["outputs"]
    print("PASS: one executable form cell, private outputs, no manual build/start/stop sequence.")


def verify_backup():
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        file = folder / "private-state.enc"
        password = "test-only-not-a-real-secret-123456"
        app.backup_state(file, password)
        assert app._key().encode() not in file.read_bytes()
        restored = folder / "restored"
        assert app.restore_state(file, password, root=restored)
        assert (restored / ".local/admin-key.txt").read_text() == app._key()
        with sqlite3.connect(restored / "data/chatgpt2api.db") as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not app.restore_state(file, password, root=restored)
        bad = folder / "bad"
        try:
            app.restore_state(file, "wrong-test-password-1234567", root=bad)
        except RuntimeError:
            assert not (bad / "config.yaml").exists()
        else:
            raise AssertionError("Wrong backup password accepted.")
        print("PASS: encrypted SQLite backup, restore, wrong-password rejection, no overwrite.")


def verify_native_service():
    assert app.UPSTREAM_REF == "d26fcb98ea0f15b73ef19ac753bacf0344ce33b2"
    try:
        models = app.launch()
        assert isinstance(models, list)
        pid, key = app._pid(), app._key()
        assert app._alive(pid)
        assert isinstance(app.launch(), list)
        assert app._pid() == pid and app._key() == key
        with urllib.request.urlopen(app.BASE + "/", timeout=10) as response:
            assert response.status == 200 and b"html" in response.read(2000).lower()
        print("PASS: one-click build/start/auth, repeated start reuses PID and key, management UI responds.")
        verify_backup()
    finally:
        app.stop()
    assert not app._alive(app._pid())
    print("PASS: native service shut down.")


def verify_chat():
    import io
    from unittest.mock import patch
    import chat_ui
    session = chat_ui.ChatSession()
    calls = []
    def reply(model, messages):
        calls.append((model, list(messages)))
        return "answer"
    session.send("GPT", "auto", "first", reply)
    session.send("GPT", "auto", "second", reply)
    assert [m["role"] for m in calls[-1][1]] == ["user", "assistant", "user"]
    session.send("Gemini", chat_ui.GEMINI_MODELS[0], "different", reply)
    assert len(calls[-1][1]) == 1
    def fail(*args):
        raise RuntimeError("test")
    try:
        session.send("GPT", "auto", "retry", fail)
    except RuntimeError:
        pass
    assert len(session.histories["GPT"]) == 4
    session.clear("GPT")
    assert not session.histories["GPT"] and len(session.histories["Gemini"]) == 2
    response = {"candidates": [{"content": {"parts": [{"text": "hidden", "thought": True}, {"text": "Gemini answer"}]}}]}
    def fake_open(req, timeout):
        assert req.get_header("X-goog-api-key") == "test-secret"
        assert "test-secret" not in req.full_url
        assert req.full_url.endswith(":generateContent")
        body = json.loads(req.data)
        assert [m["role"] for m in body["contents"]] == ["user", "model", "user"]
        return io.BytesIO(json.dumps(response).encode())
    with patch("chat_ui.urllib.request.urlopen", fake_open):
        assert chat_ui.gemini_reply("test-secret", chat_ui.GEMINI_MODELS[0], [
            {"role":"user","content":"first"},{"role":"assistant","content":"answer"},
            {"role":"user","content":"second"}]) == "Gemini answer"
    class FakeApp:
        def _key(self): return "local-key"
        def _api(self, path, **kw):
            assert path == "/v1/chat/completions" and kw["key"] == "local-key"
            assert kw["payload"]["messages"][0]["content"] == "test"
            return {"choices":[{"message":{"content":"GPT answer"}}]}
    assert chat_ui.gpt_reply(FakeApp(), "auto", [{"role":"user","content":"test"}]) == "GPT answer"
    print("PASS: separate GPT/Gemini histories, failure rollback, reset, real request schema via mock, key stays out of URL.")


def verify_widget_actions():
    from unittest.mock import patch
    import ipywidgets as widgets
    import chat_ui

    class FakeApp:
        running = False
        launches = 0
        def _pid(self): return 1
        def _alive(self, pid): return self.running
        def launch(self, backup):
            self.launches += 1
            self.running = True
            return ["auto", "gpt-test", "gpt-image-test"]
        def _key(self): return "test-admin-key"
        def stop(self): self.running = False
        def panel(self): pass
    app = FakeApp()
    captured = []
    def gpt_reply(app, model, messages):
        return "GPT: " + messages[-1]["content"]
    def gemini_reply(key, model, messages):
        assert key == "fake-key"
        if messages[-1]["content"] == "fail":
            raise RuntimeError("test failure")
        return "Gemini: " + messages[-1]["content"]
    with patch("IPython.display.display", lambda *args: captured.extend(args)), \
         patch("chat_ui.gpt_reply", gpt_reply), \
         patch("chat_ui.gemini_key", return_value="fake-key"), \
         patch("chat_ui.gemini_reply", gemini_reply):
        session = chat_ui.show_chat(app, initial="Gemini")
        assert app.launches == 0, "Gemini must not require GPT compilation."
        root = next(x for x in captured if isinstance(x, widgets.VBox))
        provider, model, state = root.children[1:4]
        transcript, prompt = root.children[4:6]
        send, fresh, refresh = root.children[6].children
        settings, reveal, save, stop = root.children[8].children
        assert provider.value == "Gemini" and not send.disabled
        assert model.value == chat_ui.GEMINI_MODELS[0]
        prompt.value = "<script>literal</script>"
        send.click()
        assert prompt.value == "" and len(session.histories["Gemini"]) == 2
        assert "&lt;script&gt;" in transcript.value and "<script>" not in transcript.value
        prompt.value = "fail"
        send.click()
        assert prompt.value == "fail" and len(session.histories["Gemini"]) == 2
        assert "test failure" in state.value
        provider.value = "GPT"
        assert app.launches == 1 and not send.disabled
        assert "gpt-image-test" not in model.options
        prompt.value = "hello"
        send.click()
        assert session.histories["GPT"][-1]["content"] == "GPT: hello"
        fresh.click()
        assert not session.histories["GPT"] and len(session.histories["Gemini"]) == 2
        stop.click()
        assert not app.running and send.disabled
        provider.value = "Gemini"
        assert not send.disabled
        assert "literal" in transcript.value
        fresh.click()
        assert not session.histories["Gemini"]
    print("PASS: actual widget callbacks, Gemini-only startup, provider switching, send, retry, escaping, reset and stop.")


if __name__ == "__main__":
    verify_notebook()
    verify_chat()
    verify_widget_actions()
    verify_native_service()
