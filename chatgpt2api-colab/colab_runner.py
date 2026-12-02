"""Temporary interactive ChatGPT2API runner for Google Colab.

No Docker, public tunnel, unattended serving, or credential uploads.
"""
from __future__ import annotations

import base64
import json
import io
import sqlite3
import tempfile
import zipfile
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request

UPSTREAM = "https://github.com/basketikun/chatgpt2api.git"
UPSTREAM_REF = "d26fcb98ea0f15b73ef19ac753bacf0344ce33b2"
GO_VERSION = "1.26.0"
HOME = Path(os.environ.get("CHATGPT2API_COLAB_HOME", "/content/chatgpt2api-colab")).resolve()
SRC = HOME / "upstream"
EXE = HOME / "chatgpt2api"
PORT = 3000
BASE = f"http://127.0.0.1:{PORT}"
KEY_FILE = HOME / ".local" / "admin-key.txt"
PID_FILE = HOME / ".local" / "server.pid"
LOG_FILE = HOME / ".local" / "server.log"
TEST_IMAGE = HOME / "test-generated-image.png"


def _run(args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def _go_binary():
    go = shutil.which("go")
    if go:
        result = subprocess.run([go, "version"], capture_output=True, text=True, check=True)
        match = re.search(r"\bgo(\d+)\.(\d+)(?:\.(\d+))?", result.stdout)
        if match and tuple(map(int, match.groups(default="0"))) >= (1, 21, 0):
            return go  # Go >=1.21 supports automatic toolchain upgrades.
    if sys.platform != "linux" or os.uname().machine not in ("x86_64", "amd64"):
        raise RuntimeError("This notebook requires an x86_64 Linux Colab runtime.")
    path = HOME / "toolchain"
    binary = path / "go" / "bin" / "go"
    if not binary.is_file():
        archive = HOME / f"go{GO_VERSION}.linux-amd64.tar.gz"
        url = f"https://go.dev/dl/go{GO_VERSION}.linux-amd64.tar.gz"
        print(f"Installing Go {GO_VERSION} from official source...")
        urllib.request.urlretrieve(url, archive)
        path.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive, "r:gz") as tf:
            tf.extractall(path, filter="data")
        archive.unlink(missing_ok=True)
    return str(binary)


def build():
    """Fetch the pinned upstream source and build a native Linux executable."""
    HOME.mkdir(parents=True, exist_ok=True)
    if not SRC.exists():
        print("Cloning pinned ChatGPT2API core...")
        _run(["git", "clone", "--quiet", UPSTREAM, str(SRC)])
    if not (SRC / ".git").is_dir():
        raise RuntimeError("Invalid upstream source directory; do not overwrite it.")
    current = subprocess.check_output(["git", "-C", str(SRC), "rev-parse", "HEAD"], text=True).strip()
    if current != UPSTREAM_REF:
        _run(["git", "-C", str(SRC), "checkout", "--quiet", UPSTREAM_REF])
    marker = HOME / ".build-commit"
    if not EXE.is_file() or not marker.is_file() or marker.read_text().strip() != UPSTREAM_REF:
        go = _go_binary()
        env = os.environ.copy()
        env.update({"CGO_ENABLED": "0", "GOOS": "linux", "GOARCH": "amd64", "GOTOOLCHAIN": "auto"})
        env["PATH"] = str(Path(go).parent) + os.pathsep + env.get("PATH", "")
        print("Compiling native Linux binary (first build may download dependencies)...")
        _run([go, "build", "-trimpath", "-ldflags=-s -w", "-o", str(EXE), "."], cwd=SRC, env=env)
        marker.write_text(UPSTREAM_REF)
    for file_name in ("config.example.yaml", "VERSION"):
        shutil.copy2(SRC / file_name, HOME / file_name)
    web = HOME / "web"
    if not web.exists():
        web.symlink_to(SRC / "web", target_is_directory=True)
    (HOME / "data").mkdir(exist_ok=True)
    print("PASS: Linux binary and management web assets ready.")
    return EXE


def _api(path, *, key=None, method="GET", payload=None, timeout=30):
    headers = {}
    if key is not None:
        headers["Authorization"] = f"Bearer {key}"
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, method=method, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
        return json.loads(body) if body else {}


def _alive(pid):
    if not isinstance(pid, int) or pid < 1:
        return False
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\x00", b" ").decode(errors="replace")
        return str(EXE) in cmdline
    except OSError:
        return False


def _pid():
    try:
        return int(PID_FILE.read_text().strip())
    except (FileNotFoundError, ValueError):
        return None


def _key():
    if not KEY_FILE.is_file():
        raise RuntimeError("Start the service first to create its private API key.")
    key = KEY_FILE.read_text().strip()
    if not re.fullmatch(r"[0-9a-f]{64}", key):
        raise RuntimeError("Invalid API key file.")
    return key


def start(open_panel=True):
    """Start a loopback-only service, with API credentials generated locally."""
    if not EXE.is_file():
        raise RuntimeError("Run build() before start().")
    if _alive(_pid()):
        print(f"服務已啟動（PID {_pid()}）。")
        models = auth_test()
        if open_panel:
            panel()
        return models
    try:
        _api("/version", timeout=2)
    except Exception:
        pass
    else:
        raise RuntimeError(f"Port {PORT} is already in use by an untracked service.")
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(KEY_FILE.parent, 0o700)
    if not KEY_FILE.exists():
        KEY_FILE.write_text(secrets.token_hex(32))
    os.chmod(KEY_FILE, 0o600)
    key = _key()
    config = HOME / "config.yaml"
    if not config.exists():
        source = (HOME / "config.example.yaml").read_text()
        config.write_text(re.sub(r"(?m)^api-key:.*$", f"api-key: {key}", source, count=1))
        os.chmod(config, 0o600)
    env = os.environ.copy()
    env.update({"CHATGPT2API_AUTH_KEY": key, "BIND_ADDR": "127.0.0.1", "PORT": str(PORT)})
    with LOG_FILE.open("a") as logfile:
        proc = subprocess.Popen([str(EXE)], cwd=HOME, env=env, stdout=logfile,
                                stderr=subprocess.STDOUT, start_new_session=True)
    PID_FILE.write_text(str(proc.pid))
    for _ in range(90):
        if proc.poll() is not None:
            break
        try:
            ready = bool(_api("/version", timeout=2))
        except Exception:
            ready = False
        if ready:
            try:
                models = auth_test()
            except Exception:
                stop()
                raise
            print(f"PASS: running on 127.0.0.1:{PORT} (PID {proc.pid})")
            if open_panel:
                panel()
            return models
        time.sleep(0.5)
    stop()
    raise RuntimeError("服務未能正常啟動。可查看私人執行環境中的 .local/server.log；請勿公開含憑證的日誌。")


def panel():
    """Open management panel through Colab's own authenticated port proxy."""
    try:
        from google.colab import output
    except ImportError:
        print(f"Local Jupyter environment: {BASE}/")
        return
    print("點擊下方 Colab 專用連結開啟管理後台。")
    output.serve_kernel_port_as_window(PORT)


def show_key():
    """Reveal the local management key only when explicitly requested."""
    print("PRIVATE management/API key. Do not paste it in public notebook shares or GitHub.")
    print(_key())


def auth_test():
    """Verify valid key, reject invalid key, and list reported model names."""
    response = _api("/v1/models", key=_key())
    if not isinstance(response.get("data"), list):
        raise RuntimeError("Unexpected response from /v1/models.")
    try:
        _api("/v1/models", key="intentionally-invalid-test-key")
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403):
            raise RuntimeError(f"Unexpected authorization status: {e.code}") from e
    else:
        raise RuntimeError("Security check failed: invalid key was accepted.")
    names = [x.get("id", "?") for x in response["data"] if isinstance(x, dict)]
    print("PASS: API authentication and invalid-key rejection.")
    print("Models advertised by server:", names)
    if not names:
        print("目前沒有可用模型；請在後台設定有權使用的有效帳號。")
    print("API 鑑權通過不代表真實生成已驗收。")
    return names


def text_test(prompt="請只回答：測試成功", model="auto"):
    """Real text request; requires an authorized account configured by the user."""
    try:
        res = _api("/v1/chat/completions", key=_key(), method="POST", timeout=180,
                   payload={"model": model,
                            "messages": [{"role": "user", "content": prompt}],
                            "stream": False})
        answer = res["choices"][0]["message"]["content"]
        if not answer:
            raise ValueError("Empty completion.")
        print(answer)
        return answer
    except Exception as e:
        print("Real text generation FAILED. Verify account authorization, model access and service logs.")
        raise


def image_test(prompt="一隻站在白色背景前的橘貓", model="gpt-image-2.6"):
    """Real image request; requires account permission. Save and preview result."""
    try:
        res = _api("/v1/images/generations", key=_key(), method="POST", timeout=360,
                   payload={"model": model, "prompt": prompt, "n": 1,
                            "response_format": "b64_json"})
        encoded = res["data"][0]["b64_json"]
        data = base64.b64decode(encoded, validate=True)
        if len(data) < 100:
            raise ValueError("Image payload too small.")
        TEST_IMAGE.write_bytes(data)
        from IPython.display import Image, display
        display(Image(data=data))
        print(f"PASS: image saved to {TEST_IMAGE}")
        return TEST_IMAGE
    except Exception:
        print("Real image generation FAILED. Verify account authorization and image model access.")
        raise


def status():
    pid = _pid()
    print(f"Running: {_alive(pid)}; PID: {pid}; work directory: {HOME}")
    if LOG_FILE.exists():
        print("Recent service log (may contain sensitive metadata):")
        print("\n".join(LOG_FILE.read_text(errors="replace").splitlines()[-20:]))


def stop():
    """Stop only the tracked native process, never an unrelated PID."""
    pid = _pid()
    if _alive(pid):
        os.kill(pid, signal.SIGTERM)
        for _ in range(30):
            if not _alive(pid):
                break
            time.sleep(0.1)
        if _alive(pid):
            os.kill(pid, signal.SIGKILL)
        print(f"Stopped PID {pid}")
    else:
        print("No tracked service is running.")
    PID_FILE.unlink(missing_ok=True)


# State is encrypted before leaving the VM. Only these three files are backed up;
# never copy live SQLite files, logs, upstream source or image directories to Drive.
_STATE_FILES = ("config.yaml", ".local/admin-key.txt", "data/chatgpt2api.db")
_MAGIC = b"C2API-BACKUP-1\x00"
_SECRET_NAME = "CHATGPT2API_BACKUP_PASSWORD"


def _cipher(password, salt):
    import hashlib
    from cryptography.fernet import Fernet
    if not isinstance(password, str) or len(password) < 16:
        raise ValueError("備份密碼至少 16 字元，建議使用隨機長密碼。")
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 600_000)
    return Fernet(base64.urlsafe_b64encode(key))


def backup_state(destination, password, root=None):
    """Save an authenticated encrypted snapshot, using SQLite's online backup API."""
    root = Path(root) if root is not None else HOME
    destination = Path(destination)
    for name in _STATE_FILES:
        if not (root / name).is_file():
            raise RuntimeError(f"尚未建立必要的服務資料：{name}")
    with tempfile.TemporaryDirectory() as work:
        snapshot = Path(work) / "database.sqlite"
        with sqlite3.connect((root / _STATE_FILES[2]).as_uri() + "?mode=ro", uri=True,
                             timeout=30) as source, sqlite3.connect(snapshot) as target:
            source.backup(target)
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(root / _STATE_FILES[0], _STATE_FILES[0])
            archive.write(root / _STATE_FILES[1], _STATE_FILES[1])
            archive.write(snapshot, _STATE_FILES[2])
        salt = secrets.token_bytes(16)
        encrypted = _MAGIC + salt + _cipher(password, salt).encrypt(payload.getvalue())
        destination.parent.mkdir(parents=True, exist_ok=True)
        temp = destination.with_name(destination.name + "." + secrets.token_hex(8) + ".tmp")
        try:
            temp.write_bytes(encrypted)
            os.replace(temp, destination)
        finally:
            temp.unlink(missing_ok=True)
    print("設定與資料庫已加密保存。")


def restore_state(source, password, root=None):
    """Restore a verified snapshot only into an empty runtime; never overwrite state."""
    from cryptography.fernet import InvalidToken
    root = Path(root) if root is not None else HOME
    source = Path(source)
    if not source.exists():
        return False
    present = [(root / name).exists() for name in _STATE_FILES]
    if any(present):
        if not all(present):
            raise RuntimeError("執行階段已有部分資料，為避免覆蓋，請先使用新的執行階段。")
        print("目前執行階段已有資料，保留現有資料，不覆蓋。")
        return False
    raw = source.read_bytes()
    if not raw.startswith(_MAGIC) or len(raw) <= len(_MAGIC) + 16:
        raise ValueError("備份格式不正確。")
    offset = len(_MAGIC)
    try:
        payload = _cipher(password, raw[offset:offset+16]).decrypt(raw[offset+16:])
    except InvalidToken as error:
        raise RuntimeError("備份密碼錯誤或備份毀損；未啟動新服務，也未覆蓋任何資料。") from error
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if sorted(archive.namelist()) != sorted(_STATE_FILES):
            raise ValueError("備份內容不正確。")
        values = {name: archive.read(name) for name in _STATE_FILES}
    if not re.fullmatch(rb"[0-9a-f]{64}\s*", values[_STATE_FILES[1]]):
        raise ValueError("備份金鑰格式不正確。")
    if not values[_STATE_FILES[2]].startswith(b"SQLite format 3\x00"):
        raise ValueError("備份資料庫格式不正確。")
    written = []
    try:
        for name, value in values.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as file:
                written.append(path)
                file.write(value)
            os.chmod(path, 0o600)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    print("已從 Google Drive 還原加密設定與資料庫。")
    return True


def configure_backup(enabled=True):
    """Opt in via a user-owned Colab secret. No secret or data is uploaded to GitHub."""
    if not enabled:
        return None
    try:
        from google.colab import userdata, drive
        password = userdata.get(_SECRET_NAME)
    except ImportError:
        return None
    except Exception as error:
        if type(error).__name__ == "SecretNotFoundError":
            print("未設定加密備份密碼；本次使用暫存模式。")
            return None
        raise RuntimeError("無法讀取 Colab 備份密碼。請授權此 Notebook 讀取秘密金鑰，或取消備份選項。") from error
    if not password:
        return None
    _cipher(password, b"\x00" * 16)
    drive.mount("/content/drive")
    folder = Path("/content/drive/MyDrive/ChatGPT2API")
    if not folder.parent.is_dir():
        raise RuntimeError("Google Drive 尚未掛載。")
    return (folder / "private-state.enc", password)


def launch(backup=None):
    """One action: build, optionally restore, start, authenticate; no public tunnel."""
    if not _alive(_pid()):
        build()
        if backup is not None:
            restore_state(*backup)
    models = start(open_panel=False)
    return models


def interactive_controls(models, backup=None):
    """Show only relevant controls after the single start cell completes."""
    import ipywidgets as widgets
    from IPython.display import display, clear_output

    info = widgets.HTML()
    output = widgets.Output()
    key_field = widgets.Text(description="管理金鑰", layout=widgets.Layout(width="100%"))
    key_field.layout.display = "none"
    opened = widgets.Button(description="開啟管理後台", button_style="primary", icon="external-link")
    reveal = widgets.Button(description="顯示登入金鑰", icon="key")
    save = widgets.Button(description="保存設定", icon="save", disabled=backup is None)
    stop_btn = widgets.Button(description="保存並停止" if backup else "停止服務", button_style="danger", icon="stop")
    start_btn = widgets.Button(description="重新啟動", button_style="success", icon="play", disabled=True)

    def update(active, model_count=0):
        state = "服務運行中 · API 鑑權通過" if active else "服務已停止"
        color = "#16803c" if active else "#656d76"
        sub = f"已取得 {model_count} 個模型" if model_count else "如尚未設定帳號，請先進入管理後台"
        storage = "加密備份已啟用" if backup else "暫存模式（不保存至 Drive）"
        info.value = f'<div style="padding:12px 0"><b style="color:{color}">{state}</b><br>{sub if active else ""}<br>{storage}</div>'
        opened.disabled = not active
        reveal.disabled = not active
        start_btn.disabled = active
        stop_btn.disabled = not active
        if not active:
            key_field.value = ""
            key_field.layout.display = "none"
            reveal.description = "顯示登入金鑰"

    def open_panel(_=None):
        with output:
            clear_output(wait=True)
            panel()

    def show_key_button(_):
        if key_field.layout.display == "none":
            key_field.value = _key()
            key_field.layout.display = "flex"
            reveal.description = "隱藏登入金鑰"
        else:
            key_field.value = ""
            key_field.layout.display = "none"
            reveal.description = "顯示登入金鑰"

    def save_button(_):
        with output:
            clear_output(wait=True)
            try:
                backup_state(*backup)
            except Exception as error:
                print("保存失敗：", error)

    def stop_button(_):
        with output:
            clear_output(wait=True)
            try:
                stop()
                update(False)
                if backup is not None:
                    backup_state(*backup)
            except Exception as error:
                update(_alive(_pid()))
                print("停止或保存失敗：", error)

    def restart_button(_):
        with output:
            clear_output(wait=True)
            try:
                current = launch(backup)
                update(True, len(current))
                panel()
            except Exception as error:
                update(False)
                print("啟動失敗：", error)

    opened.on_click(open_panel)
    reveal.on_click(show_key_button)
    save.on_click(save_button)
    stop_btn.on_click(stop_button)
    start_btn.on_click(restart_button)
    update(True, len(models))
    display(widgets.VBox([info, widgets.HBox([opened, reveal], layout=widgets.Layout(flex_flow="row wrap")),
                          key_field, widgets.HBox([save, stop_btn, start_btn], layout=widgets.Layout(flex_flow="row wrap")),
                          output]))
    open_panel()
