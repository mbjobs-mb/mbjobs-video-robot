# Free voice for the job videos: Kokoro (Apache 2.0), runs here, no key and no daily limit.
# in: say.json [line, ...]   out: voice.wav and len.json [seconds of each line]
import json
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

GAP = 0.22
lines = json.load(open("say.json", encoding="utf-8"))
k = Kokoro("voice/kokoro.onnx", "voice/voices.bin")
out, secs, sr = [], [], 24000
for text in lines:
    a, sr = k.create(text, voice="hf_alpha", speed=1.16, lang="en-us")
    loud = np.where(np.abs(a) > 0.01)[0]
    if len(loud) < sr // 5:
        raise SystemExit("The voice is empty: " + text[:60])
    a = a[max(0, loud[0] - 500): loud[-1] + 1500]
    secs.append(len(a) / sr)
    out += [a, np.zeros(int(sr * GAP), dtype=a.dtype)]
sf.write("voice.wav", np.concatenate(out), sr)
json.dump(secs, open("len.json", "w"))
print("voice", [round(s, 1) for s in secs])
