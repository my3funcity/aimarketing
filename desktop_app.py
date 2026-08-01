"""
Desktop entry point. Runs the Flask app on a local port in a background
thread and opens it in a native OS window (via pywebview) instead of a
browser tab — this is what makes it feel like a real desktop app rather
than "open your browser".

Run directly:  python desktop_app.py
Package into an .exe / .app / binary: see build instructions in README.md
"""
import os
import socket
import threading
import time

# Must be set before `app` is imported, since config.py reads it at
# import time to decide where to store the database/posters/uploads.
os.environ["DESKTOP_MODE"] = "1"

import webview  # noqa: E402  (import after env var is set)
from app import app  # noqa: E402


def _find_free_port(preferred=5000):
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return preferred


def _run_flask(port):
    # threaded=True so the poster-generation request doesn't block the UI;
    # use_reloader is already off (see app.py) so this only ever runs once.
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False,
            threaded=True)


def main():
    port = _find_free_port()

    server_thread = threading.Thread(target=_run_flask, args=(port,), daemon=True)
    server_thread.start()

    # Give Flask a moment to bind the port before pointing the window at it.
    time.sleep(1.0)

    webview.create_window(
        "AI Marketing OS",
        f"http://127.0.0.1:{port}",
        width=1280,
        height=860,
        min_size=(1000, 650),
    )
    webview.start()


if __name__ == "__main__":
    main()
