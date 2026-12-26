"""Local test menu. Called through Test-Local.cmd from a disposable virtual environment."""

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(*args):
    subprocess.run([sys.executable, *args], check=True)


def setup():
    if sys.version_info[:2] not in ((3, 12), (3, 13)) or sys.maxsize < 2**32:
        sys.exit("This launcher needs 64-bit Python 3.13 or 3.12.")
    if sys.prefix == sys.base_prefix:
        sys.exit("Launch Test-Local.cmd to use an isolated virtual environment.")
    req = ROOT / "requirements.txt"
    digest = hashlib.sha256(req.read_bytes()).hexdigest()
    marker = Path(sys.prefix) / ".motorline-installed"
    if not marker.exists() or marker.read_text() != digest:
        print(
            "Installing the required packages in .venv. The first run needs internet."
        )
        run("-m", "pip", "install", "--disable-pip-version-check", "-r", str(req))
        run("-m", "pip", "check")
        marker.write_text(digest)


def open_when_ready(url):
    for _ in range(60):
        try:
            with urllib.request.urlopen(url + "/healthz", timeout=1) as r:
                if json.load(r).get("ok"):
                    webbrowser.open(url)
                    return
        except (OSError, ValueError):
            time.sleep(0.5)


def main():
    os.chdir(ROOT)
    os.environ.update(
        PYTHONUTF8="1",
        PYTHONUNBUFFERED="1",
        RUN_LOCATION="Local machine",
        DAILY_SIMULATIONS="0",
        HOSTED="0",
        PROMPT_VERSION="v7",
    )
    setup()
    print(
        "\nMotorline - local testing\n"
        "1. Offline microphone call (no API key)\n"
        "2. Gemini-only microphone call via GapGPT (uses API credit)\n"
        "3. Check Gemini audio compatibility (one short billed request)\n"
        "4. Exit"
    )
    choice = input("Choose 1, 2, 3 or 4 [1]: ").strip() or "1"
    if choice == "4":
        return
    if choice not in ("1", "2", "3"):
        sys.exit("Please enter 1, 2, 3 or 4.")
    mode = "offline" if choice == "1" else "gemini"
    os.environ["MODE"] = mode
    os.environ["DATA_DIR"] = str(Path("data") / mode)
    if mode == "offline":
        os.environ.pop("GAPGPT_API_KEY", None)
        if not os.getenv("VOSK_PATH"):
            run("scripts/model.py")
    else:
        import getpass

        if not os.getenv("GAPGPT_API_KEY", "").strip():
            if not sys.stdin.isatty():
                sys.exit(
                    "Open Test-Local.cmd in an interactive console for secure key entry."
                )
            key = getpass.getpass("GapGPT key (hidden, this session only): ").strip()
            if not key:
                sys.exit("No key entered. No requests were made.")
            os.environ["GAPGPT_API_KEY"] = key
            del key

    if choice == "3":
        run("-m", "scripts.check_gemini_audio")
        input("Press Enter to close this test window.")
        return

    print(
        "Use the Live call tab for your microphone. Run the four cases separately in Evaluations."
    )
    url = "http://127.0.0.1:8000"
    print("Dashboard:", url, "  Keep this window open. Press Ctrl+C to stop.")
    if not os.getenv("MOTORLINE_NO_BROWSER"):
        threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
    import uvicorn

    uvicorn.run("app.server:app", host="127.0.0.1", port=8000)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit("Setup or tests failed. Please review the first error above.")
    except KeyboardInterrupt:
        print("Stopped.")
