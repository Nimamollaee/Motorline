"""Convenient local launcher. Never creates a dotenv file."""

import argparse
import getpass
import os
import subprocess
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
parser = argparse.ArgumentParser()
parser.add_argument("--offline", action="store_true", help="Use local Vosk and rules")
parser.add_argument(
    "--evaluate", action="store_true", help="Run the four spoken tests before serving"
)
parser.add_argument("--eval-only", action="store_true", help="Run tests and exit")
parser.add_argument("--port", type=int, default=8000)
args = parser.parse_args()
mode = "offline" if args.offline else "gemini"
os.environ["MODE"] = mode
os.environ.setdefault("DATA_DIR", str(Path("data") / mode))
if mode == "offline":
    os.environ.pop("GAPGPT_API_KEY", None)
if mode == "offline" and not os.getenv("VOSK_PATH"):
    from scripts.model import install

    install()
elif mode == "gemini" and not os.getenv("GAPGPT_API_KEY", "").strip():
    if not sys.stdin.isatty():
        sys.exit("Set GAPGPT_API_KEY in this process environment.")
    key = getpass.getpass("GapGPT key (hidden, kept only in this process): ").strip()
    if not key:
        sys.exit("A GapGPT key is required. Use --offline for a rehearsal.")
    os.environ["GAPGPT_API_KEY"] = key
    del key
if args.evaluate or args.eval_only:
    from app import agent, store

    path = store.DB.parent / "reports" / f"{agent.VERSION}-{mode}"
    outcome = subprocess.run(
        [sys.executable, "-m", "app.evaluate", "--mode", mode, "--output", str(path)]
    )
    print("Evaluation directory:", path, flush=True)
    if args.eval_only:
        sys.exit(outcome.returncode)
import uvicorn

uvicorn.run("app.server:app", host="127.0.0.1", port=args.port)
