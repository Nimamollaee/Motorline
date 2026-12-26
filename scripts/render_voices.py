"""Optional build helper. Regenerate the bundled voices after editing prompt lines.

Use kokoro-onnx==0.5.0, numpy and scipy in a separate build environment.
Pass the two upstream v1.0 files as arguments. Only the WAV files ship at runtime.
"""

import json
import sys
import wave
from pathlib import Path

import numpy as np
import onnxruntime as rt
from kokoro_onnx import Kokoro
from scipy.signal import resample_poly

root = Path(__file__).resolve().parents[1]
prompt = json.loads((root / "prompts/v7.json").read_text(encoding="utf-8"))
options = rt.SessionOptions()
options.intra_op_num_threads = 4
session = rt.InferenceSession(
    sys.argv[1], sess_options=options, providers=["CPUExecutionProvider"]
)
k = Kokoro.from_session(session, sys.argv[2])
for label, name, speed in [("iris", "af_heart", 0.99), ("miles", "am_michael", 1.0)]:
    out = root / "app" / "voices" / label
    out.mkdir(exist_ok=True, parents=True)
    for action, text in prompt["lines"].items():
        y, rate = k.create(text, voice=name, speed=speed, lang="en-us")
        assert rate == 24000
        y = resample_poly(y, 2, 3)
        peak = np.abs(y).max()
        assert peak > 0.01
        # Similar perceived level across short and long lines, with peak headroom.
        y *= min(0.935 / peak, 0.115 / np.sqrt(np.mean(y**2)))
        y[:96] *= np.linspace(0, 1, 96)
        y[-200:] *= np.linspace(1, 0, 200)
        with wave.open(str(out / (action + ".wav")), "wb") as f:
            f.setparams((1, 2, 16000, 0, "NONE", ""))
            f.writeframes(
                bytes(2400) + (y * 32767).astype("<i2").tobytes() + bytes(4800)
            )
        print(label, action, len(y) / 16000, flush=True)
(out.parent / "lines.json").write_text(
    json.dumps(prompt["lines"], indent=2) + "\n", encoding="utf-8"
)
