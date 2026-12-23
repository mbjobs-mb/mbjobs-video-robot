// mbjobs daily all-jobs video robot (v209, 22 Dec 2026). Makes the 9 am / 4 pm video on GitHub instead of an open Admin page:
// asks mbjobs.in which jobs, gets the AI voice from mbjobs.in, draws the video with the site's own drawing code in Chrome,
// makes the sound AAC for Instagram, uploads it, and mbjobs.in posts it at the video time. No password or key: GitHub's signed token.
import puppeteer from 'puppeteer-core';
import fs from 'fs';
import { execFileSync } from 'child_process';

const SITE = 'https://mbjobs.in/portal';
const TEST = process.env.TEST === '1';
const log = (...a) => console.log(new Date().toISOString(), ...a);

async function jwt() {
  const u = process.env.ACTIONS_ID_TOKEN_REQUEST_URL, t = process.env.ACTIONS_ID_TOKEN_REQUEST_TOKEN;
  if (!u || !t) throw new Error('No GitHub token (permissions: id-token: write).');
  const r = await fetch(u + '&audience=mbjobs.in', { headers: { Authorization: 'bearer ' + t } }); return (await r.json()).value;
}
let J = '', jt = 0;
async function call(a, body = {}) {
  if (Date.now() - jt > 150000) { J = await jwt(); jt = Date.now(); }   // GitHub's token lives only a few minutes: take a fresh one
  const r = await fetch(SITE + '/api/rbv.php?a=' + a, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + J, 'User-Agent': 'mbjobs-video-robot' }, body: JSON.stringify(Object.assign({ jwt: J, test: TEST ? 1 : 0 }, body)) });
  const t = await r.text(); let j; try { j = JSON.parse(t); } catch (e) { throw new Error(a + ': HTTP ' + r.status + ' ' + t.slice(0, 300)); }
  if (j.ok === false || j.error) throw new Error(a + ': ' + (j.error || j.msg || t.slice(0, 200))); return j;
}

// v218 (owner 23 Dec 2026): the voice is listened to before it is used. Every line must really be spoken, and the time each line starts
// is measured, so a job's picture comes exactly when its name is said. Google's voice twice, then the spare voice made here.
const py = (f, ...a) => { const o = execFileSync(process.env.PY || 'python3', [f, ...a], { stdio: ['ignore', 'pipe', 'inherit'], timeout: 400000 }).toString().trim(); o.split('\n').forEach(l => log('  ' + l)); };
async function getVoice(plan) {
  fs.writeFileSync('say.json', JSON.stringify(plan.say)); let last = '';
  for (let k = 1; k <= 2; k++) { try {
    const v = await call('voice', { text: plan.say.join('\n'), lang: plan.lang, presenter: plan.presenter }); fs.writeFileSync('voice.wav', Buffer.from(v.wav, 'base64')); log('voice', k, Math.round(v.wav.length * 0.75 / 1024) + ' KB');
    if (plan.lang !== 'en') return { wav: v.wav, parts: null, by: 'google, not checked (not English)' };
    py('align.py', 'say.json', 'voice.wav', 'parts.json'); const r = JSON.parse(fs.readFileSync('parts.json', 'utf8')); if (r.ok) return { wav: v.wav, parts: r.parts, by: 'google' }; last = r.why;
  } catch (e) { last = e.message; } log('voice', k, 'not used:', last); }
  if (plan.lang !== 'en') throw new Error('No voice: ' + last);
  py('say.py', 'say.json', 'voice.wav', 'parts.json', /^m/.test(plan.presenter) ? 'm' : 'f'); return { wav: fs.readFileSync('voice.wav').toString('base64'), parts: JSON.parse(fs.readFileSync('parts.json', 'utf8')).parts, by: 'spare' };
}

let row = 0;
try {
  if (!TEST) { const n = await (await fetch(SITE + '/api/rbv.php?a=need', { headers: { 'User-Agent': 'mbjobs-video-robot' } })).json(); log('need', JSON.stringify(n)); if (!n.need) { log('No video time needs a video now. Done.'); process.exit(0); } }
  const p = await call('plan'); const plan = p.many; if (!plan) { log('Nothing to make:', p.why || ''); process.exit(0); }
  log('plan', plan.slot, plan.kind, plan.jobs.length + ' jobs:', plan.jobs.map(j => j.id + ' ' + j.title).join(' | '));
  plan.say.forEach((x, i) => log('line', i + 1, x));
  const v = await getVoice(plan); log('voice used:', v.by); plan.parts = v.parts;
  const c = await call('create', { jid: plan.jobs[0].id, lang: plan.lang, presenter: plan.presenter, hook: (TEST ? 'TEST robot ' : '') + (plan.kind === 'new' ? "Today's " + plan.jobs.length + ' jobs' : plan.kind === 'week' ? "This week's jobs" : 'Recent jobs'), lines: plan.say.slice(0, 12), caption: plan.cap + '\nApply free on the mbjobs.in app (link in bio).', hashtags: '#GulfJobs #JobsForIndians #mbjobs' }); row = c.id; log('video row', row);

  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', protocolTimeout: 900000, args: ['--no-sandbox', '--autoplay-policy=no-user-gesture-required', '--disable-dev-shm-usage'] });
  const page = await browser.newPage(); page.on('console', m => log('page:', m.text())); page.on('pageerror', e => log('page error:', e.message));
  await page.goto(SITE + '/admin/rbv.html?t=' + Date.now(), { waitUntil: 'networkidle0', timeout: 120000 });
  if (!(await page.evaluate(() => window.rbvReady))) throw new Error('The drawing page did not load the new video code.');
  const tick = setInterval(async () => { try { log('drawing', JSON.stringify(await page.evaluate(() => window.rbvProg || null))); } catch (e) {} }, 20000);
  const info = await page.evaluate((pl, w) => window.rbvMake(pl, w), plan, v.wav); clearInterval(tick); log('drawn', JSON.stringify(info));
  const pull = async (which, size) => { const out = []; const CH = 3 * 1024 * 1024; for (let s = 0; s < size; s += CH) out.push(Buffer.from(await page.evaluate((w, a, b) => window.rbvChunk(w, a, b), which, s, Math.min(size, s + CH)), 'base64')); return Buffer.concat(out); };
  fs.writeFileSync('raw.mp4', await pull('video', info.size)); if (info.thumb) fs.writeFileSync('thumb.jpg', await pull('thumb', info.thumb));
  await browser.close();

  let ac = ''; try { ac = execFileSync('ffprobe', ['-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', 'raw.mp4']).toString().trim(); } catch (e) {}
  log('sound codec', ac);
  if (ac !== 'aac') execFileSync('ffmpeg', ['-y', '-v', 'error', '-i', 'raw.mp4', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', 'final.mp4']); else fs.copyFileSync('raw.mp4', 'final.mp4');
  const vid = fs.readFileSync('final.mp4'); log('final', Math.round(vid.length / 1024) + ' KB');

  const up = async (buf, kind, extra) => { const CH = 1500000, k = Math.max(1, Math.ceil(buf.length / CH)); for (let i = 0; i < k; i++) { const last = i === k - 1; await call('up', Object.assign({ id: row, kind, part: i, data: buf.subarray(i * CH, (i + 1) * CH).toString('base64'), last: last ? 1 : 0 }, last ? extra || {} : {})); } };
  if (fs.existsSync('thumb.jpg')) await up(fs.readFileSync('thumb.jpg'), 'thumb').catch(e => log('thumb', e.message));
  await up(vid, 'video', { duration: info.duration.toFixed(1) });
  const d = await call('done', { id: row, n: plan.jobs.length, cap: plan.cap }); log('DONE:', d.apmsg || JSON.stringify(d));
  fs.mkdirSync('out', { recursive: true }); fs.copyFileSync('final.mp4', 'out/video.mp4');
} catch (e) {
  log('FAILED:', e.message);
  if (row) { try { await call('fail', { id: row, error: e.message.slice(0, 240) }); } catch (x) {} }
  process.exit(1);
}
