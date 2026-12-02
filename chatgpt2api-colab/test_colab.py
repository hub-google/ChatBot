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
    import chat_ui
    session = chat_ui.ChatSession()
    calls = []
    def reply(model, messages):
        calls.append((model, list(messages)))
        return "answer"
    session.send("GPT", "auto", "first", reply)
    session.send("GPT", "auto", "second", reply)
    assert [m["role"] for m in calls[-1][1]] == ["user", "assistant", "user"]
    def fail(*args):
        raise RuntimeError("test")
    try:
        session.send("GPT", "auto", "retry", fail)
    except RuntimeError:
        pass
    assert len(session.histories["GPT"]) == 4
    session.clear("GPT")
    assert not session.histories["GPT"]
    class FakeApp:
        def _key(self): return "local-key"
        def _api(self, path, **kw):
            assert path == "/v1/chat/completions" and kw["key"] == "local-key"
            assert kw["payload"]["messages"][0]["content"] == "test"
            return {"choices":[{"message":{"content":"GPT answer"}}]}
    assert chat_ui.gpt_reply(FakeApp(), "auto", [{"role":"user","content":"test"}]) == "GPT answer"
    print("PASS: GPT history, failure rollback, reset and request schema.")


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
        if messages[-1]["content"] == "fail":
            raise RuntimeError("test failure")
        return "GPT: " + messages[-1]["content"]
    with patch("IPython.display.display", lambda *args: captured.extend(args)), \
         patch("chat_ui.gpt_reply", gpt_reply):
        session = chat_ui.show_chat(app, initial="Gemini")
        assert app.launches == 0
        root = next(x for x in captured if isinstance(x, widgets.VBox))
        provider, model, state = root.children[1:4]
        transcript, prompt = root.children[4:6]
        send, fresh, refresh = root.children[6].children
        settings, reveal, save, stop = root.children[8].children
        assert provider.value == "Gemini" and send.disabled
        assert chat_ui.GEMINI_WEB_URL in root.children[7].value
        assert "尚未完成" in state.value
        provider.value = "GPT"
        assert app.launches == 1 and not send.disabled
        assert "gpt-image-test" not in model.options
        prompt.value = "<script>literal</script>"
        send.click()
        assert prompt.value == "" and len(session.histories["GPT"]) == 2
        assert "&lt;script&gt;" in transcript.value and "<script>" not in transcript.value
        prompt.value = "fail"
        send.click()
        assert prompt.value == "fail" and len(session.histories["GPT"]) == 2
        assert "test failure" in state.value
        provider.value = "Gemini"
        assert send.disabled
        provider.value = "GPT"
        assert "literal" in transcript.value
        fresh.click()
        assert not session.histories["GPT"]
        stop.click()
        assert not app.running and send.disabled
    for name in ("chat_ui.py", "ChatGPT2API_Colab.ipynb", "README.md"):
        source = (here / name).read_text()
        assert "GEMINI_API_KEY" not in source
        assert "generativelanguage.googleapis.com" not in source
    print("PASS: GPT widget callbacks, Gemini native link clearly marked incomplete, no Gemini developer API.")



if __name__ == "__main__":
    verify_notebook()
    verify_chat()
    verify_widget_actions()
    verify_native_service()
