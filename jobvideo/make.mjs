// mbjobs job video robot (v215, 23 Dec 2026): a short video (about 13 seconds) for every new job: music, animation, voice, presenter, the agency name.
// Same way as allvideo/make.mjs: the job comes from mbjobs.in, the site's own page draws, the voice is made here (say.py), ffmpeg makes it small. Nothing is posted. No key: GitHub's signed token.
import puppeteer from 'puppeteer-core';
import fs from 'fs';
import { execFileSync, spawn } from 'child_process';

const SITE = process.env.SITE || 'https://mbjobs.in/portal';
const log = (...a) => console.log(new Date().toISOString(), ...a);

async function jwt() {
  const u = process.env.ACTIONS_ID_TOKEN_REQUEST_URL, t = process.env.ACTIONS_ID_TOKEN_REQUEST_TOKEN;
  if (!u || !t) throw new Error('No GitHub token (permissions: id-token: write).');
  const r = await fetch(u + '&audience=mbjobs.in', { headers: { Authorization: 'bearer ' + t } }); return (await r.json()).value;
}
let J = '', jt = 0;
async function call(a, body = {}) {
  if (Date.now() - jt > 150000) { J = await jwt(); jt = Date.now(); }   // GitHub's token lives only a few minutes: take a fresh one
  const r = await fetch(SITE + '/api/rbj.php?a=' + a, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + J, 'User-Agent': 'mbjobs-video-robot' }, body: JSON.stringify(Object.assign({ jwt: J }, body)) });
  const t = await r.text(); let j; try { j = JSON.parse(t); } catch (e) { throw new Error(a + ': HTTP ' + r.status + ' ' + t.slice(0, 300)); }
  if (j.ok === false || j.error) throw new Error(a + ': ' + (j.error || j.msg || t.slice(0, 200))); return j;
}


const PY = process.env.PY || 'python3', FPS = 30;
const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', protocolTimeout: 300000, args: ['--no-sandbox', '--disable-dev-shm-usage'] });
const t0 = Date.now(); let bad = 0;
for (let k = 0; k < 20 && Date.now() - t0 < 20 * 60000; k++) {
  const p = await call('plan'); if (!p.job) { log(p.why || 'Nothing more to make.'); break; }
  const jid = p.job.id; log('job', jid, p.job.title); let page = null;
  try {
    fs.writeFileSync('say.json', JSON.stringify(p.say.map(s => s.t))); log(execFileSync(PY, ['say.py'], { encoding: 'utf8', timeout: 120000 }).trim());   // no voice = no video, never a silent one
    page = await browser.newPage(); page.on('pageerror', e => log('page error:', e.message));
    await page.goto(SITE + '/admin/rbj.html?t=' + Date.now(), { waitUntil: 'load', timeout: 120000 });
    if (!(await page.evaluate(() => window.rbjReady))) throw new Error('The drawing page did not load.');
    const info = await page.evaluate((pl, w) => window.JobShort.init(pl, w), { job: p.job, say: p.say, len: JSON.parse(fs.readFileSync('len.json', 'utf8')) }, fs.readFileSync('voice.wav').toString('base64'));
    if (p.job.poster && !info.poster) throw new Error('The poster did not load.');
    fs.writeFileSync('mix.wav', Buffer.from(info.wav, 'base64'));
    const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-i', 'mix.wav', '-c:v', 'libx264', '-preset', 'medium', '-crf', '24', '-maxrate', '1600k', '-bufsize', '3200k', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', '-shortest', 'final.mp4'], { stdio: ['pipe', 'inherit', 'inherit'] });
    const closed = new Promise((ok, no) => { ff.on('close', c => c ? no(new Error('ffmpeg stopped: ' + c)) : ok()); ff.on('error', no); ff.stdin.on('error', () => {}); });
    for (let f = 0, N = Math.round(info.total * FPS); f < N; f++) if (!ff.stdin.write(Buffer.from(await page.evaluate(f => window.JobShort.shot(f), f), 'base64'))) await Promise.race([new Promise(ok => ff.stdin.once('drain', ok)), closed]);
    ff.stdin.end(); await closed;
    const vid = fs.readFileSync('final.mp4'), P = 1500000, parts = Math.ceil(vid.length / P); if (process.env.KEEP) fs.copyFileSync('final.mp4', process.env.KEEP + '-' + jid + '.mp4');
    for (let i = 0; i < parts; i++) await call('up', { jid, part: i, last: i === parts - 1 ? 1 : 0, secs: info.total, data: vid.subarray(i * P, (i + 1) * P).toString('base64') });
    log('DONE job', jid, info.total.toFixed(1) + ' s,', Math.round(vid.length / 1024) + ' KB');
  } catch (e) { log('FAILED job', jid, e.message); bad++; try { await call('fail', { jid, error: e.message.slice(0, 180) }); } catch (x) {} if (bad > 2) break; }
  if (page) await page.close();
}
await browser.close(); process.exit(bad ? 1 : 0);
