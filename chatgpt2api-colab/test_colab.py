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
    assert "app.launch(backup)" in source
    assert "app.interactive_controls(models, backup)" in source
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


if __name__ == "__main__":
    verify_notebook()
    verify_native_service()
