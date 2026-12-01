"""Temporary interactive ChatGPT2API runner for Google Colab.

No Docker, public tunnel, unattended serving, or credential uploads.
"""
from __future__ import annotations

import base64
import json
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
        print(f"Service already running (PID {_pid()}).")
        if open_panel:
            panel()
        return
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
            if _api("/version", timeout=2):
                print(f"PASS: running on 127.0.0.1:{PORT} (PID {proc.pid})")
                auth_test()
                if open_panel:
                    panel()
                return
        except Exception:
            pass
        time.sleep(0.5)
    print("Last log messages:\n", LOG_FILE.read_text(errors="replace")[-2000:])
    raise RuntimeError("Service failed to start. Inspect the output above.")


def panel():
    """Open management panel through Colab's own authenticated port proxy."""
    try:
        from google.colab import output
    except ImportError:
        print(f"Local Jupyter environment: {BASE}/")
        return
    print("Use the Colab-generated link below to open the management UI.")
    print("To log in, run show_key() in the next cell and copy your private key.")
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
    print("This does not prove actual generation. Add an authorized account in the admin panel.")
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
