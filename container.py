"""Prepare the mounted volume then permanently switch to an unprivileged user."""

import os
from pathlib import Path

if os.getuid() == 0:
    data = Path("/data")
    data.mkdir(exist_ok=True)
    os.chown(data, 10001, 10001)
    os.setgroups([])
    os.setgid(10001)
    os.setuid(10001)
os.umask(0o077)
import uvicorn

uvicorn.run(
    "app.server:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), workers=1
)
