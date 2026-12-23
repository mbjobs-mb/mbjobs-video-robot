# Spare voice for the daily video (v218): used only when Google's voice did not answer or said something wrong.
# Kokoro (Apache 2.0) runs here, no key and no daily limit. Every line is spoken on its own, so the times are exact.
#   python say.py say.json voice.wav out.json f|m
import json, re, sys
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

GAP = 0.35
say = json.load(open(sys.argv[1], encoding="utf-8"))
voice = "hm_omega" if len(sys.argv) > 4 and sys.argv[4] == "m" else "hf_alpha"
k = Kokoro("voice/kokoro.onnx", "voice/voices.bin")
out, parts, t = [], [], 0.0
for line in say:
    s = re.sub(r"mbjobs\.in", "M B jobs dot in", line, flags=re.I)
    s = re.sub(r"MB-Ask", "M B Ask", s).replace("&", "and").replace("QA/QC", "Q A Q C")
    a, sr = k.create(s, voice=voice, speed=1.05, lang="en-us")
    loud = np.where(np.abs(a) > 0.01)[0]
    if len(loud) < sr // 5:
        raise SystemExit("The voice is empty: " + s[:60])
    a = a[max(0, loud[0] - 500): loud[-1] + 1500]
    a = np.concatenate([a, np.zeros(int(sr * GAP), dtype=a.dtype)])
    parts.append({"a": round(t, 2), "b": round(t + len(a) / sr, 2)})
    out.append(a)
    t += len(a) / sr
sf.write(sys.argv[2], np.concatenate(out), sr)
json.dump({"ok": True, "why": "", "parts": parts}, open(sys.argv[3], "w"))
print("spare voice", round(t, 1), "s")
