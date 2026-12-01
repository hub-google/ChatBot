"""CI acceptance: notebook structure + native Linux build/start/auth/stop.

No ChatGPT credentials are supplied; real text and image generation are explicitly
unverified until the user authorizes a test account in their private session.
"""
import json
import os
from pathlib import Path
import sys
import urllib.request

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import colab_runner as app


def verify_notebook():
    nb = json.loads((here / "ChatGPT2API_Colab.ipynb").read_text())
    assert nb["nbformat"] == 4
    tags = []
    for cell in nb["cells"]:
        if cell["cell_type"] != "code":
            continue
        source = "".join(cell["source"])
        compile(source, f"notebook:{cell['id']}", "exec")
        tags.extend(cell.get("metadata", {}).get("tags", []))
    required = {"ci-setup", "ci-start", "private-key", "panel", "ci-auth",
                "real-text", "real-image", "ci-stop"}
    assert required.issubset(tags), required - set(tags)
    print("PASS: notebook JSON, Python syntax and interactive cells.")


def verify_native_service():
    assert app.UPSTREAM_REF == "d26fcb98ea0f15b73ef19ac753bacf0344ce33b2"
    app.build()
    try:
        app.start(open_panel=False)
        assert app._alive(app._pid())
        models = app.auth_test()
        assert isinstance(models, list)
        req = urllib.request.Request(app.BASE + "/", method="GET")
        with urllib.request.urlopen(req, timeout=10) as response:
            html = response.read(2000)
            assert response.status == 200
            assert html and (b"html" in html.lower() or b"HTML" in html)
        print("PASS: upstream management UI responds to localhost.")
    finally:
        app.stop()
    assert not app._alive(app._pid())
    print("PASS: native service shut down.")


if __name__ == "__main__":
    verify_notebook()
    verify_native_service()
