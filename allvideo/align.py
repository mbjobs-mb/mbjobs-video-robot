# mbjobs voice check (v218, 23 Dec 2026): listens to the finished voice, checks that every line was really spoken, and gives the exact time each line starts.
# Free and offline: Parakeet (NVIDIA, CC-BY-4.0) through sherpa-onnx. No key, nothing is sent anywhere.
#   python align.py say.json voice.wav out.json [name=url_or_text]   -> out.json {ok, why, parts:[{a,b}], heard}
import json, re, sys, difflib
import numpy as np
import soundfile as sf
import sherpa_onnx

NUM = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}


def words(t):
    t = t.lower().replace("&", " and ").replace("'", "").replace("’", "")
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    t = re.sub(r"(\d)([a-z])", r"\1 \2", t)
    return [NUM.get(w, w) for w in re.findall(r"[a-z]+|\d+", t)]


def loud(a, sr):
    fr = int(sr * 0.02)
    return np.sqrt(np.array([np.mean(a[k:k + fr] ** 2) for k in range(0, len(a) - fr, fr)]) + 1e-12)


def hear(path, d):
    r = sherpa_onnx.OfflineRecognizer.from_transducer(encoder=d + "/encoder.int8.onnx", decoder=d + "/decoder.int8.onnx", joiner=d + "/joiner.int8.onnx", tokens=d + "/tokens.txt", num_threads=4, model_type="nemo_transducer")
    a, sr = sf.read(path, dtype="float32", always_2d=True)
    a = a.mean(axis=1)
    # in pieces of up to about 9 seconds, cut in a silence: with long sound the listener sometimes skips a sentence
    rms = loud(a, sr)
    quiet, L, st = np.percentile(rms, 95) * 0.08, [], -1
    for k, v in enumerate(rms):
        if v < quiet and st < 0:
            st = k
        if v >= quiet and st >= 0:
            if k - st >= 9:
                L.append((st + k) / 2 * 0.02)
            st = -1
    P, at, end = [], 0.0, len(a) / sr
    while end - at > 9:
        c = [g for g in L if at + 2 < g <= at + 9] or [g for g in L if g > at + 9][:1]
        if not c:
            break
        P.append((at, c[-1]))
        at = c[-1]
    P.append((at, end))
    W, text = [], []   # W = [word, start, end]
    for p0, p1 in P:
        s = r.create_stream()
        s.accept_waveform(sr, np.concatenate([np.zeros(sr // 5, dtype=a.dtype), a[int(p0 * sr):int(p1 * sr)], np.zeros(sr // 5, dtype=a.dtype)]))
        r.decode_stream(s)
        text.append(s.result.text.strip())
        new = True
        for tok, t in zip(s.result.tokens, s.result.timestamps):
            t = max(0.0, float(t) - 0.2) + p0
            if tok.startswith((" ", "▁")) or new:
                W.append([tok.strip(" ▁"), t, t])
            else:
                W[-1][0] += tok
                W[-1][2] = t
            new = False
    H = []
    for tx, a0, a1 in W:
        for k in words(tx):
            H.append((k, a0, a1))
    return a, sr, " ".join(text), H


def sim(x, y):
    if x == y:
        return 1.0
    if x.isdigit() != y.isdigit():
        return 0.0
    return difflib.SequenceMatcher(None, x, y).ratio()


def match(E, H):
    # best one-to-one match of expected words and heard words, in order
    n, m = len(E), len(H)
    S = np.zeros((n + 1, m + 1))
    B = np.zeros((n + 1, m + 1), dtype=np.int8)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            q = sim(E[i - 1][0], H[j - 1][0])
            c = [S[i - 1][j], S[i][j - 1], S[i - 1][j - 1] + (q if q >= 0.6 else -1)]
            k = int(np.argmax(c))
            S[i][j], B[i][j] = c[k], k
    got, i, j = {}, n, m
    while i and j:
        k = B[i][j]
        if k == 2:
            got[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif k == 0:
            i -= 1
        else:
            j -= 1
    return got


def check(say, path, model):
    a, sr, heard, H = hear(path, model)
    E = [(w, i) for i, s in enumerate(say) for w in words(s)]
    got = match(E, H)
    dur = len(a) / sr
    rms = loud(a, sr)
    quiet = np.percentile(rms, 95) * 0.08
    first, last, why = [], [], []
    for i in range(len(say)):
        ix = [k for k, e in enumerate(E) if e[1] == i]
        hit = [k for k in ix if k in got]
        # brand words (mbjobs.in, MB-Ask) are heard in many ways, so three out of five words is enough for a line
        if len(hit) < 0.6 * len(ix):
            why.append("line %d not heard (%d of %d words)" % (i + 1, len(hit), len(ix)))
        first.append(H[got[hit[0]]][1] if hit else None)
        last.append(H[got[hit[-1]]][2] if hit else None)
    extra = len(H) - len(got)
    if extra > max(8, 0.22 * len(E)):
        why.append("%d extra words" % extra)
    run = longest = 0
    lead = int(np.argmax(rms > quiet)) if (rms > quiet).any() else 0
    for v in rms[lead:]:
        run = run + 1 if v < quiet else 0
        longest = max(longest, run)
    if longest * 0.02 > 2.5:
        why.append("a silence of %.1f s" % (longest * 0.02))
    if None in first:
        return {"ok": False, "why": "; ".join(why), "heard": heard, "parts": None}
    cut = [0.0]
    for i in range(1, len(say)):
        # the line starts where the last silence before its first word ends
        lo, hi = last[i - 1] + 0.05, first[i] + 0.12
        k0, k1 = int(lo / 0.02), min(len(rms), int(hi / 0.02) + 1)
        best, st = None, -1
        for k in range(k0, k1 + 1):
            q = k < k1 and rms[k] < quiet
            if q and st < 0:
                st = k
            if not q and st >= 0:
                if best is None or k - st >= best[1] - best[0]:
                    best = (st, k)
                st = -1
        t = best[1] * 0.02 if best else first[i]
        cut.append(max(cut[-1] + 0.3, round(t, 2)))
    cut.append(round(dur, 2))
    return {"ok": not why, "why": "; ".join(why), "heard": heard, "parts": [{"a": cut[i], "b": cut[i + 1]} for i in range(len(say))]}


if __name__ == "__main__":
    r = check(json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[2], sys.argv[4] if len(sys.argv) > 4 else "voice/ears")
    json.dump(r, open(sys.argv[3], "w"), ensure_ascii=False)
    print("voice check:", "OK" if r["ok"] else "NOT OK: " + r["why"])
    print("heard:", r["heard"])
    print("line starts:", [p["a"] for p in r["parts"]] if r["parts"] else None)
