"""Single-instance macOS launcher for PDF Translate Workbench."""

from __future__ import annotations

import json
import os
import signal
import socket
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

from .config import AppPaths


HOST = "127.0.0.1"
PREFERRED_PORT = 8765
STATE_FILENAME = "server.json"
SERVICE_NAME = "pdf-translate-workbench"


def main() -> int:
    state_path = AppPaths.from_environment().data_dir / STATE_FILENAME
    existing_port = _find_existing_instance(state_path)
    if existing_port is not None:
        url = _url(existing_port)
        print(f"PDF Translate Workbench 已在运行：{url}")
        _open_browser(url)
        return 0

    port = _choose_port()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    _write_state(state_path, port)

    config = uvicorn.Config(
        "pdf_translate_workbench.app:app",
        host=HOST,
        port=port,
        log_level="info",
    )
    server = uvicorn.Server(config)
    previous_hup = signal.getsignal(signal.SIGHUP)

    def request_shutdown(_signal_number, _frame) -> None:
        print("\n正在关闭 PDF Translate Workbench…")
        server.should_exit = True

    signal.signal(signal.SIGHUP, request_shutdown)
    opener = threading.Thread(target=_open_when_ready, args=(port,), daemon=True)
    opener.start()

    print(f"PDF Translate Workbench 正在启动：{_url(port)}")
    print("保持此终端窗口打开；关闭窗口或按 Control+C 即可停止服务。")
    try:
        server.run()
        return 0
    finally:
        signal.signal(signal.SIGHUP, previous_hup)
        _remove_own_state(state_path, port)


def _find_existing_instance(state_path: Path) -> int | None:
    state = _read_state(state_path)
    if state:
        port = state.get("port")
        pid = state.get("pid")
        if isinstance(port, int) and isinstance(pid, int):
            for _ in range(20 if _pid_is_running(pid) else 1):
                if _is_workbench(port):
                    return port
                time.sleep(0.1)
        state_path.unlink(missing_ok=True)

    if _is_workbench(PREFERRED_PORT):
        return PREFERRED_PORT
    return None


def _choose_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as candidate:
        try:
            candidate.bind((HOST, PREFERRED_PORT))
            return PREFERRED_PORT
        except OSError:
            candidate.bind((HOST, 0))
            return int(candidate.getsockname()[1])


def _read_state(state_path: Path) -> dict | None:
    try:
        return json.loads(state_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None


def _write_state(state_path: Path, port: int) -> None:
    temporary = state_path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps({"pid": os.getpid(), "port": port, "service": SERVICE_NAME}),
        encoding="utf-8",
    )
    os.chmod(temporary, 0o600)
    temporary.replace(state_path)


def _remove_own_state(state_path: Path, port: int) -> None:
    state = _read_state(state_path)
    if state and state.get("pid") == os.getpid() and state.get("port") == port:
        state_path.unlink(missing_ok=True)


def _pid_is_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def _is_workbench(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"{_url(port)}/api/health", timeout=0.4) as response:
            payload = json.load(response)
        return payload.get("service") == SERVICE_NAME and payload.get("status") == "ok"
    except (OSError, ValueError, urllib.error.URLError):
        return False


def _open_when_ready(port: int) -> None:
    for _ in range(80):
        if _is_workbench(port):
            _open_browser(_url(port))
            return
        time.sleep(0.1)
    print("工作台启动超时，请查看上方日志。")


def _open_browser(url: str) -> None:
    if os.environ.get("PDF_TRANSLATE_NO_BROWSER") == "1":
        return
    webbrowser.open(url)


def _url(port: int) -> str:
    return f"http://{HOST}:{port}"


if __name__ == "__main__":
    raise SystemExit(main())
