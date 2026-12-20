#!/usr/bin/env python3
"""mbjobs.in video robot (owner 19 Dec 2026).
Asks mbjobs.in what today's video needs (job posters since the last video, your start / end clips, music),
makes one tall 1080 x 1920 MP4 (H.264 + AAC, the kind Instagram and Facebook Reels take) with ffmpeg,
and leaves out/reel.mp4, out/thumb.jpg and out/day.txt for the workflow to put on the "today" release.
It sends nothing anywhere: the website fetches the video and posts it at its time, only when you switched that on.

v162 (owner 20 Dec 2026): a speaking presenter. When Admin > Message timings > Video robot > Presenter is set, the plan has the
presenter's photo and the voice the website made. SadTalker (free, Apache 2.0, runs on GitHub's own computers) moves the lips,
eyes and head with the voice, and the presenter is put in a round frame at the bottom left, with the name, on the same video.
The music goes quiet under the voice. If the presenter cannot be made, the video is made as before, with the voice kept."""
import glob, json, os, shutil, subprocess, sys, time, urllib.request

PLAN = os.environ.get('PLAN_URL', 'https://mbjobs.in/portal/api/reelplan.php')
TALKER = os.environ.get('TALKER_DIR', 'SadTalker')   # set up by the workflow only when a presenter is needed
W, H, FPS, SR = 1080, 1920, 25, 48000
WORK, OUT = 'work', 'out'
FONT = next((f for f in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf'] if os.path.exists(f)), '')

def get(url, path=None):
    if url.startswith('talker:'):   # test runs only: a sample file that comes with SadTalker (examples/...)
        want = os.path.join(TALKER, url[7:]); kind = os.path.splitext(want)[1]
        if not os.path.exists(want):
            found = sorted(glob.glob(os.path.join(os.path.dirname(want), '*' + kind)))
            if not found: raise FileNotFoundError(want)
            want = found[0]
        data = open(want, 'rb').read()
        if path: open(path, 'wb').write(data)
        return data
    req = urllib.request.Request(url, headers={'User-Agent': 'mbjobs-video-robot'})
    with urllib.request.urlopen(req, timeout=180) as r:   # the website may make the voice first (up to 2 minutes)
        data = r.read()
    if path:
        open(path, 'wb').write(data)
    return data

def ff(*args):
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *args], check=True)

def dur(path):
    try:
        out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True, check=True).stdout
        return float(out.strip() or 0)
    except Exception:
        return 0.0

def has_audio(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0', path], capture_output=True, text=True).stdout
    return bool(out.strip())

def esc(t):
    return t.replace('\\', '\\\\').replace(':', '\\:').replace("'", "\u2019").replace('%', '\\%')

def clip(src, dst, max_len=20):
    """a start or end clip: fills the tall frame (blurred copy behind), its own sound kept"""
    d = min(dur(src), max_len)
    if d <= 0.2:
        return 0.0
    vf = (f"[0:v]split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:2,eq=brightness=-0.2[bg];"
          f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,fps={FPS},format=yuv420p,setsar=1[v]")
    a = ['-map', '0:a:0'] if has_audio(src) else ['-f', 'lavfi', '-t', str(d), '-i', f'anullsrc=r={SR}:cl=stereo']
    if has_audio(src):
        ff('-i', src, '-t', str(d), '-filter_complex', vf, '-map', '[v]', *a, '-ar', str(SR), '-ac', '2', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-c:a', 'aac', '-b:a', '128k', dst)
    else:
        ff('-i', src, *a, '-t', str(d), '-filter_complex', vf, '-map', '[v]', '-map', '1:a', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-c:a', 'aac', '-b:a', '128k', dst)
    return dur(dst)

def pictures(imgs, per, footer, music, dst, voice='', face='', name=''):
    """the job posters: blurred background, the whole poster, a slow zoom, the footer line, soft music
    (v162: with a voice, the music goes quiet under it; with a face video, the presenter speaks in a round frame)"""
    n = len(imgs); total = n * per; parts = []
    for i, img in enumerate(imgs):
        seg = os.path.join(WORK, f'p{i}.mp4'); frames = int(per * FPS)
        txt = f",drawtext=fontfile={FONT}:text='{esc(footer)}':fontcolor=white:fontsize=46:box=1:boxcolor=0x0d2f86@0.85:boxborderw=24:x=(w-text_w)/2:y=h-200" if FONT and footer else ''
        vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=40:2,eq=brightness=-0.25[bg];"
              f"[0:v]scale={W-80}:{H-420}:force_original_aspect_ratio=decrease[fg];"
              f"[bg][fg]overlay=(W-w)/2:(H-h)/2-60,zoompan=z='1+0.0006*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}{txt},"
              f"fade=t=in:st=0:d=0.3,fade=t=out:st={per-0.3}:d=0.3,format=yuv420p,setsar=1[v]")
        ff('-i', img, '-filter_complex', vf, '-map', '[v]', '-t', str(per), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-an', seg)
        parts.append(seg)
    lst = os.path.join(WORK, 'pics.txt'); open(lst, 'w').write(''.join(f"file '{os.path.abspath(p)}'\n" for p in parts))
    silent = os.path.join(WORK, 'pics-v.mp4'); ff('-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', silent)
    if music:
        aud = ['-stream_loop', '-1', '-i', music]; af = f"[1:a]atrim=0:{total},volume=0.35,afade=t=in:st=0:d=0.8,afade=t=out:st={max(0, total-1)}:d=1,aresample={SR},aformat=channel_layouts=stereo[a]"
    else:   # soft warm chords, like the Admin maker
        chords = [[220, 277.2, 329.6], [196, 246.9, 293.7], [174.6, 220, 261.6], [196, 246.9, 329.6]]
        expr = '+'.join(f"0.045*sin(2*PI*{f}*t)*between(mod(t,9.6),{k*2.4},{k*2.4+2.4})" for k, ch in enumerate(chords) for f in ch)
        aud = ['-f', 'lavfi', '-t', str(total), '-i', f"aevalsrc='{expr}|{expr}':s={SR}"]; af = f"[1:a]afade=t=in:st=0:d=0.8,afade=t=out:st={max(0, total-1)}:d=1[a]"
    if not voice and not face:
        ff('-i', silent, *aud, '-filter_complex', af, '-map', '0:v', '-map', '[a]', '-t', str(total), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-ar', str(SR), '-ac', '2', dst)
        return total
    # v162: the voice over the music (music low), and the speaking presenter at the bottom left
    vin = ['-i', voice] if voice else ['-f', 'lavfi', '-t', '1', '-i', f'anullsrc=r={SR}:cl=stereo']
    fc = af.replace('[a]', '[m]').replace('volume=0.35', 'volume=0.12') if music else af.replace('[a]', '[m]').replace('0.045*', '0.02*')
    fc += f";[2:a]adelay=600|600,aresample={SR},aformat=channel_layouts=stereo,apad=whole_dur={total}[vo];[m][vo]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]"
    vmap = '0:v'
    if face:
        S, B = 400, 12   # the round frame and its white ring
        tag = f",drawtext=fontfile={FONT}:text='{esc(name)}':fontcolor=0x0b1b3a:fontsize=44:box=1:boxcolor=white@0.95:boxborderw=18:x={60 + S + 2 * B + 24}:y={H - 200 - 70 - S // 2 - 60}" if FONT and name else ''
        tag += f",drawtext=fontfile={FONT}:text='mbjobs.in':fontcolor=0x1d4ed8:fontsize=34:box=1:boxcolor=white@0.95:boxborderw=14:x={60 + S + 2 * B + 24}:y={H - 200 - 70 - S // 2 + 20}" if FONT else ''
        fc += (f";[3:v]scale={S}:{S}:force_original_aspect_ratio=increase,crop={S}:{S},fps={FPS},format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='if(lte(hypot(X-{S/2},Y-{S/2}),{S/2 - 1}),255,0)'[fc0];"
               f"[fc0]tpad=start_duration=0.6:start_mode=clone:stop_mode=clone:stop_duration={total}[fcp];"
               f"color=c=white:s={S + 2 * B}x{S + 2 * B}:r={FPS},format=rgba,geq=r=255:g=255:b=255:a='if(lte(hypot(X-{(S + 2 * B)/2},Y-{(S + 2 * B)/2}),{(S + 2 * B)/2 - 1}),255,0)'[ring];"
               f"[0:v][ring]overlay=60:{H - 200 - 70 - S - 2 * B}:shortest=1[v1];[v1][fcp]overlay={60 + B}:{H - 200 - 70 - S - B}:shortest=1:eof_action=repeat{tag},format=yuv420p[vv]")
        vmap = '[vv]'
    fin = ['-i', face] if face else []
    ff('-i', silent, *aud, *vin, *fin, '-filter_complex', fc, '-map', vmap, '-map', '[a]', '-t', str(total),
       '-c:v', 'libx264' if face else 'copy', *(['-preset', 'veryfast', '-crf', '20'] if face else []), '-c:a', 'aac', '-b:a', '128k', '-ar', str(SR), '-ac', '2', dst)
    return total

def talking_face(photo, voice):
    """SadTalker: the photo speaks the voice (lips, eyes, head). Returns the face video, or '' if it could not be made."""
    if not os.path.isdir(TALKER):
        print('No SadTalker here, the video is made without the presenter.'); return ''
    res = os.path.abspath(os.path.join(WORK, 'talker')); os.makedirs(res, exist_ok=True); t0 = time.time()
    cmd = [sys.executable, 'inference.py', '--driven_audio', os.path.abspath(voice), '--source_image', os.path.abspath(photo), '--result_dir', res,
           '--preprocess', 'crop', '--size', '256', '--cpu', '--batch_size', '2']
    if os.environ.get('STILL') == '1':   # parallel parts: the head keeps the photo's pose, so the parts join without a jump
        cmd += ['--still']
    if os.environ.get('ENHANCE', '1') == '1':
        cmd += ['--enhancer', 'gfpgan']
    try:
        subprocess.run(cmd, cwd=TALKER, check=True, timeout=int(os.environ.get('TALKER_MAX', '2400')))
    except Exception as e:
        print('SadTalker did not finish:', e); return ''
    vids = sorted(glob.glob(os.path.join(res, '**', '*.mp4'), recursive=True), key=os.path.getmtime)
    vids = [v for v in vids if 'enhanced' in v] or vids
    if not vids:
        print('SadTalker made no video.'); return ''
    print('Presenter made in', int(time.time() - t0), 's:', vids[-1]); return vids[-1]

def cut_points(wav, n):
    """where to cut the voice into n parts for the parallel face makers: at a short pause near each equal share"""
    d = dur(wav)
    if n <= 1 or d <= 0: return [0.0, d]
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', wav, '-af', 'silencedetect=noise=-32dB:d=0.12', '-f', 'null', '-'], capture_output=True, text=True).stderr
    st = [float(x.split('silence_start: ')[1].split()[0]) for x in r.splitlines() if 'silence_start: ' in x]
    en = [float(x.split('silence_end: ')[1].split()[0]) for x in r.splitlines() if 'silence_end: ' in x]
    mids = [(a + b) / 2 for a, b in zip(st, en)]
    pts = [0.0]
    for k in range(1, n):
        t = d * k / n; near = [m for m in mids if abs(m - t) < 1.5 and m > pts[-1] + 1]
        pts.append(round(min(near, key=lambda m: abs(m - t)) if near else t, 3))
    return pts + [d]

def face_part(i, n):
    """one parallel face maker: part i of n of the voice, as its own short talking video (out-face/face-i.mp4)"""
    plan = json.load(open(os.path.join(WORK, 'plan.json'))); wav = os.path.join(WORK, 'voice16.wav'); ph = os.path.join(WORK, 'presenter.jpg')
    pts = cut_points(wav, n); a, b = pts[i], pts[i + 1]; seg = os.path.join(WORK, f'seg{i}.wav')
    ff('-i', wav, '-ss', str(a), '-to', str(b), '-ar', '16000', '-ac', '1', seg)
    v = talking_face(ph, seg); os.makedirs('out-face', exist_ok=True)
    if v:
        ff('-i', v, '-an', '-vf', f'fps={FPS},scale=512:512,setsar=1', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-t', str(b - a), os.path.join('out-face', f'face-{i}.mp4'))
    print('Part', i, 'of', n, round(a, 2), '-', round(b, 2), 'done' if v else 'FAILED')
    return 0

def read_plan():
    if os.environ.get('TEST_PLAN'):   # a test run from the Actions page: test/plan.json, nothing goes to the website
        return json.load(open(os.environ['TEST_PLAN'], encoding='utf-8'))
    return json.loads(get(PLAN).decode('utf-8'))

def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'plan':   # step 1 of the workflow: is a presenter needed today?
        plan = read_plan(); os.makedirs(WORK, exist_ok=True); json.dump(plan, open(os.path.join(WORK, 'plan.json'), 'w'))
        if not os.environ.get('TEST_PLAN') and plan.get('tag') and os.environ.get('GITHUB_REPOSITORY'):   # the first try already made it: nothing to do
            try:
                if get(f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/releases/download/today/day.txt").decode().strip() == plan['tag']:
                    plan['done'] = 1; print('Already made today:', plan['tag'])
            except Exception:
                pass
        need = bool(plan.get('presenter') and plan.get('voice')) and not (plan.get('off') or plan.get('none') or plan.get('done'))
        parts = []
        if need:   # the voice and photo now, so every face maker uses the same ones
            try:
                v = os.path.join(WORK, 'voice' + os.path.splitext(plan['voice'].split('?')[0])[1][:5]); get(plan['voice'], v)
                get(plan['presenter']['photo'], os.path.join(WORK, 'presenter.jpg'))
                ff('-i', v, '-ar', '16000', '-ac', '1', os.path.join(WORK, 'voice16.wav'))
                n = max(1, min(6, int((dur(os.path.join(WORK, 'voice16.wav')) + 6.9) // 7))); parts = list(range(n))
            except Exception as e:
                print('Presenter files could not be fetched:', e); need = False
        print('Plan:', json.dumps({k: plan.get(k) for k in ('tag', 'off', 'none', 'presenter', 'note')}), 'face parts:', len(parts))
        if os.environ.get('GITHUB_OUTPUT'):
            open(os.environ['GITHUB_OUTPUT'], 'a').write(f"talker={'yes' if need else 'no'}\nmake={'no' if (plan.get('off') or plan.get('none') or plan.get('done')) else 'yes'}\nparts={json.dumps(parts or [0])}\nn={len(parts) or 1}\n")
        return 0
    if len(sys.argv) > 3 and sys.argv[1] == 'face':
        return face_part(int(sys.argv[2]), int(sys.argv[3]))
    pj = os.path.join(WORK, 'plan.json')
    plan = json.load(open(pj)) if os.path.exists(pj) else read_plan()
    if plan.get('off') or plan.get('none') or plan.get('done'):
        print('Nothing to make now:', json.dumps(plan)); return 0
    keep = {f: open(os.path.join(WORK, f), 'rb').read() for f in ('voice16.wav', 'presenter.jpg') if os.path.exists(os.path.join(WORK, f))}
    shutil.rmtree(WORK, ignore_errors=True); shutil.rmtree(OUT, ignore_errors=True); os.makedirs(WORK); os.makedirs(OUT)
    json.dump(plan, open(os.path.join(WORK, 'plan.json'), 'w'))
    for f, b in keep.items(): open(os.path.join(WORK, f), 'wb').write(b)
    imgs = []
    for i, u in enumerate(plan.get('images') or []):
        p = os.path.join(WORK, f'img{i}.jpg')
        try:
            get(u, p); subprocess.run(['ffprobe', '-v', 'error', p], check=True); imgs.append(p)
        except Exception as e:
            print('skip picture', u, e)
    if not imgs:
        print('No pictures today.'); return 0
    def opt(k):
        u = plan.get(k) or ''
        if not u: return ''
        p = os.path.join(WORK, k + os.path.splitext(u.split('?')[0])[1][:5])
        try: get(u, p); return p
        except Exception as e: print('skip', k, e); return ''
    A, B, M = opt('start'), opt('end'), opt('music')
    # v162: the speaking presenter
    V, face, P = '', '', plan.get('presenter') or {}
    if P and plan.get('voice'):
        V = opt('voice')
        ph = os.path.join(WORK, 'presenter.jpg')
        try:
            get(P['photo'], ph)
        except Exception as e:
            print('skip presenter photo', e); ph = ''
        n = int(os.environ.get('FACE_PARTS', '0') or 0); got = [os.path.join('out-face', f'face-{i}.mp4') for i in range(n)]
        if n and all(os.path.exists(g) for g in got):   # made in parallel by the face makers: join the parts
            face = os.path.join(WORK, 'face.mp4'); lst = os.path.join(WORK, 'face.txt'); open(lst, 'w').write(''.join(f"file '{os.path.abspath(g)}'\n" for g in got))
            ff('-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', face); print('Presenter joined from', n, 'parts')
        elif n:
            print('A face part is missing, the video is made without the presenter face.')
        elif V and ph:
            wav = os.path.join(WORK, 'voice16.wav'); ff('-i', V, '-ar', '16000', '-ac', '1', wav)
            face = talking_face(ph, wav)
    vd = dur(V) if V else 0
    pieces = []
    sa = clip(A, os.path.join(WORK, 'a.mp4')) if A else 0
    sb = clip(B, os.path.join(WORK, 'b.mp4')) if B else 0
    mx = max(15, min(90, float(plan.get('max') or 60))); per = max(2.5, min(6, float(plan.get('per') or 4)))
    room = mx - sa - sb
    if len(imgs) * per > room:
        per = max(2.5, room / len(imgs)); imgs = imgs[:max(1, int(room // per))]
    if vd and len(imgs) * per < vd + 1.5:   # the posters stay on until the presenter has finished speaking
        per = min(8.0, (vd + 1.5) / len(imgs))
        if len(imgs) * per < vd + 1.5 and len(imgs) < 30:
            imgs = (imgs * 30)[:max(len(imgs), int((vd + 1.5) // per) + 1)]
    pictures(imgs, per, plan.get('footer') or 'Apply free on the mbjobs.in app', M, os.path.join(WORK, 'm.mp4'), V, face, P.get('name', '') if face else '')
    if sa: pieces.append(os.path.join(WORK, 'a.mp4'))
    pieces.append(os.path.join(WORK, 'm.mp4'))
    if sb: pieces.append(os.path.join(WORK, 'b.mp4'))
    ins = sum((['-i', p] for p in pieces), []); n = len(pieces)
    fc = ''.join(f'[{i}:v][{i}:a]' for i in range(n)) + f'concat=n={n}:v=1:a=1[v][a]'
    ff(*ins, '-filter_complex', fc, '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'medium', '-crf', '21', '-pix_fmt', 'yuv420p', '-r', str(FPS),
       '-c:a', 'aac', '-b:a', '128k', '-ar', str(SR), '-ac', '2', '-movflags', '+faststart', os.path.join(OUT, 'reel.mp4'))
    ff('-ss', str(sa + min(1.0, per / 2)), '-i', os.path.join(OUT, 'reel.mp4'), '-frames:v', '1', '-q:v', '3', os.path.join(OUT, 'thumb.jpg'))
    open(os.path.join(OUT, 'day.txt'), 'w').write(plan['tag'])
    info = {'tag': plan['tag'], 'seconds': round(dur(os.path.join(OUT, 'reel.mp4')), 1), 'pictures': len(imgs), 'voice': bool(V), 'presenter': bool(face), 'name': P.get('name', '')}
    json.dump(info, open(os.path.join(OUT, 'info.json'), 'w'))
    print('Made', json.dumps(info))
    return 0

if __name__ == '__main__':
    sys.exit(main())
