"""Install the optional, checksum-pinned English recognizer."""

import hashlib
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

NAME = "vosk-model-small-en-us-0.15"
SHA256 = "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"


def install():
    root = Path(__file__).resolve().parents[1] / "models"
    if (root / NAME / "am/final.mdl").is_file():
        return
    root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        dest = Path(tmp) / "model.zip"
        print("Downloading the small English Vosk model...")
        with (
            urllib.request.urlopen(
                f"https://alphacephei.com/vosk/models/{NAME}.zip", timeout=120
            ) as r,
            dest.open("wb") as f,
        ):
            shutil.copyfileobj(r, f)
        if hashlib.sha256(dest.read_bytes()).hexdigest() != SHA256:
            raise RuntimeError("Model checksum mismatch")
        with zipfile.ZipFile(dest) as z:
            z.extractall(tmp)
        (Path(tmp) / NAME).rename(root / NAME)


if __name__ == "__main__":
    install()
