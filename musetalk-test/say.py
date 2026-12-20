import sys, soundfile as sf
from kokoro_onnx import Kokoro
k = Kokoro('kok/kokoro-v1.0.onnx', 'kok/voices-v1.0.bin')
text, voice, lang, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
a, sr = k.create(text, voice=voice, speed=1.0, lang=lang); sf.write(out, a, sr); print(len(a)/sr)
