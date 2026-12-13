// Beat-spec builder: one episode, any number of sources.
//
// A spec names, per beat, where the picture comes from and which WAV speaks over it.
// Sources: {cap, from, to} a capture and its mark-relative window, {still} a PNG,
// {clip, from, to} an existing mp4. Length comes from the WAV: lead + narration + tail,
// never from the estimate, and a still or clip that is too short holds its last frame.
//
//   node beatspec.mjs spec-ep0.json [--no-audio] [--fps 30]
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const HOME = process.env.HOME;
const PROD = path.join(HOME, 'work/prod');
const LEAD = 0.20, TAIL = 0.30;   // section 12: 0.20 lead, 0.30 tail, so a single-WAV beat and an assembled beat begin and end the same way
const args = process.argv.slice(2);
const specPath = args[0];
const NO_AUDIO = args.includes('--no-audio');
const FPS = Number((args.find((a) => a.startsWith('--fps')) || '').split('=')[1] || 30);

const probe = (f) => Number(execFileSync('ffprobe', ['-v', 'error', '-show_entries',
  'format=duration', '-of', 'csv=p=0', f], { encoding: 'utf8' }).trim());
const abs = (p) => (path.isAbsolute(p) ? p : path.join(PROD, p));

const spec = JSON.parse(fs.readFileSync(abs(specPath), 'utf8'));
const outDir = path.join(PROD, 'build', spec.key);
fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(outDir, { recursive: true });

// ---- resolve every source into {file, t} frame lists (t in seconds from the source's start)
const caps = new Map();
function capFrames(name) {
  if (caps.has(name)) return caps.get(name);
  const dir = path.join(PROD, name);
  const cap = JSON.parse(fs.readFileSync(path.join(dir, 'capture.json'), 'utf8'));
  const frames = cap.frames.map((f) => ({ n: path.join(dir, path.basename(f.f)), t: f.t }));
  caps.set(name, frames);
  return frames;
}

function sourceFrames(src) {
  if (src.cap) {
    const frames = capFrames(src.cap);
    const from = src.from ?? 0;
    const to = src.to ?? frames[frames.length - 1].t + 0.12;
    const inWin = frames.filter((f) => f.t >= from && f.t < to);
    if (!inWin.length) throw new Error(`${src.cap}: no frames in ${from}-${to}`);
    return {
      kind: 'cap',
      natural: to - from,
      list: inWin.map((f, k) => ({
        f: f.n,
        d: Math.max(0.012, (k + 1 < inWin.length ? inWin[k + 1].t : to) - f.t),
      })),
    };
  }
  if (src.clip) {
    const from = src.from ?? 0;
    const to = src.to ?? probe(abs(src.clip));
    return { kind: 'clip', natural: to - from, list: [{ f: abs(src.clip), d: to - from }], trim: from };
  }
  if (src.still) return { kind: 'still', natural: 0, list: [{ f: abs(src.still), d: 0 }] };
  throw new Error('source needs cap, clip or still: ' + JSON.stringify(src));
}

// ---- render one source for exactly `dur` seconds into `mp4`
function renderSource(src, dur, mp4, tag) {
  const framesOut = path.join(outDir, tag);
  fs.rmSync(framesOut, { recursive: true, force: true });
  fs.mkdirSync(framesOut, { recursive: true });
  if (src.kind === 'still') {
    execFileSync('ffmpeg', ['-y', '-v', 'error', '-loop', '1', '-i', src.list[0].f,
      '-vf', `scale=1920:1080:flags=lanczos,fps=${FPS},format=yuv420p`,
      '-t', dur.toFixed(3), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
      '-g', String(FPS * 2), '-r', String(FPS), '-movflags', '+faststart', mp4],
      { stdio: ['ignore', 'inherit', 'inherit'] });
    fs.rmSync(framesOut, { recursive: true, force: true });
    return;
  }
  if (src.kind === 'clip') {
    const pad = Math.max(0, dur - src.natural);
    execFileSync('ffmpeg', ['-y', '-v', 'error', '-ss', String(src.trim || 0), '-i', src.list[0].f,
      '-vf', `scale=1920:1080:flags=lanczos,fps=${FPS},tpad=stop_mode=clone:stop_duration=${pad.toFixed(3)},format=yuv420p`,
      '-t', dur.toFixed(3), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
      '-g', String(FPS * 2), '-r', String(FPS), '-movflags', '+faststart', mp4],
      { stdio: ['ignore', 'inherit', 'inherit'] });
    fs.rmSync(framesOut, { recursive: true, force: true });
    return;
  }
  // capture: walk its frame list, loop the last 2 s if the line is longer than the window
  const seg = src.list.map((x) => ({ f: x.f, d: x.d }));
  let acc = seg.reduce((a, x) => a + x.d, 0);
  if (dur > acc + 0.02) {
    const tail = [];
    let took = 0;
    for (let k = src.list.length - 1; k >= 0 && took < 2.0; k--) { tail.unshift(src.list[k]); took += src.list[k].d; }
    let added = 0;
    while (added < dur - acc - 0.02) {
      for (const fr of tail) { if (added >= dur - acc - 0.02) break; seg.push({ f: fr.f, d: fr.d }); added += fr.d; }
    }
    const total = seg.reduce((a, x) => a + x.d, 0);
    if (total > dur) seg[seg.length - 1].d -= total - dur;
  }
  const totalD = seg.reduce((a, x) => a + x.d, 0);
  const nFrames = Math.max(1, Math.round(Math.min(totalD, dur) * FPS));
  let idx = 0, cursorT = 0;
  for (let k = 0; k < nFrames; k++) {
    const t = k / FPS;
    while (idx < seg.length - 1 && cursorT + seg[idx].d <= t) { cursorT += seg[idx].d; idx++; }
    fs.symlinkSync(seg[idx].f, path.join(framesOut, `${String(k + 1).padStart(6, '0')}.jpg`));
  }
  execFileSync('ffmpeg', ['-y', '-v', 'error', '-framerate', String(FPS),
    '-i', path.join(framesOut, '%06d.jpg'),
    '-vf', 'scale=1920:1080:flags=lanczos,format=yuv420p',
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-g', String(FPS * 2),
    '-r', String(FPS), '-movflags', '+faststart', mp4], { stdio: ['ignore', 'inherit', 'inherit'] });
  fs.rmSync(framesOut, { recursive: true, force: true });
}

// ---- one segment per beat; a beat may carry several sources with split points
const segFiles = [];
const timeline = [];
let cursor = 0;
spec.beats.forEach((beat, i) => {
  const srcs = Array.isArray(beat.src) ? beat.src.map(sourceFrames) : [sourceFrames(beat.src)];
  const wav = beat.audio ? abs(beat.audio) : null;
  const narr = wav && fs.existsSync(wav) ? probe(wav) : (beat.assumeNarr || 6);
  const target = Math.max(srcs.reduce((a, s) => a + s.natural, 0), LEAD + narr + TAIL);

  // how long each source gets: an explicit share wins, the rest divides what is left evenly
  const shares = srcs.map((s, k) => {
    const want = Array.isArray(beat.src) ? beat.src[k].share : undefined;
    return typeof want === 'number' ? want : null;
  });
  const fixed = shares.reduce((a, x) => a + (x || 0), 0);
  const free = shares.filter((x) => x === null).length;
  const each = free ? Math.max(0.4, (target - fixed) / free) : 0;
  const durs = shares.map((x) => x === null ? each : x);
  const over = durs.reduce((a, x) => a + x, 0) - target;
  if (over > 0.02) durs[durs.length - 1] -= over;

  // Frame counts, not durations, are what a segment actually is. Rounding each
  // part on its own let the errors add up: a four part beat came out three
  // frames short and the sync gate caught it at -100 ms. So the beat's total
  // frames are fixed first, each part takes its own rounded share, and the last
  // part absorbs the difference. Every part is then rendered at an exact frame
  // boundary and the parts sum to the beat.
  const wantFrames = Math.max(1, Math.round(Math.min(target, durs.reduce((a, x) => a + x, 0)) * FPS));
  const partFrames = durs.map((d) => Math.max(1, Math.round(d * FPS)));
  const sumFrames = partFrames.reduce((a, x) => a + x, 0);
  partFrames[partFrames.length - 1] += wantFrames - sumFrames;
  if (partFrames[partFrames.length - 1] < 1) partFrames[partFrames.length - 1] = 1;
  const dursFrames = partFrames.map((f) => f / FPS);

  const parts = [];
  srcs.forEach((src, k) => {
    const partMp4 = path.join(outDir, `seg${String(i).padStart(2, '0')}_p${k}.mp4`);
    renderSource(src, dursFrames[k], partMp4, `seg${String(i).padStart(2, '0')}_p${k}`);
    parts.push(partMp4);
  });
  const mp4 = path.join(outDir, `seg${String(i).padStart(2, '0')}.mp4`);
  if (parts.length === 1) {
    fs.renameSync(parts[0], mp4);
  } else {
    const list = path.join(outDir, `seg${String(i).padStart(2, '0')}.txt`);
    fs.writeFileSync(list, parts.map((f) => `file '${f}'`).join('\n') + '\n');
    execFileSync('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', mp4],
      { stdio: ['ignore', 'inherit', 'inherit'] });
    parts.forEach((f) => fs.rmSync(f, { force: true }));
  }
  const totalD = probe(mp4);
  segFiles.push(mp4);
  timeline.push({ id: beat.id, src: beat.src, start: +cursor.toFixed(3), narrStart: +(cursor + LEAD).toFixed(3), dur: +dur3(totalD), narr: +narr.toFixed(3) });
  cursor += totalD;
  console.log(`${spec.key} ${beat.id.padEnd(10)} ${srcs.map((s) => s.kind).join('+').padEnd(11)} narr ${narr.toFixed(1)}s -> ${totalD.toFixed(1)}s  (${durs.map((d) => d.toFixed(1)).join(' + ')})`);
});

function dur3(x) { return Math.round(x * 1000) / 1000; }

// ---- concat
const concatList = path.join(outDir, 'concat.txt');
fs.writeFileSync(concatList, segFiles.map((f) => `file '${f}'`).join('\n') + '\n');
const clean = path.join(outDir, 'clean.mp4');
execFileSync('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', concatList, '-c', 'copy', clean],
  { stdio: ['ignore', 'inherit', 'inherit'] });

const finalPath = abs(spec.out || `/downloads/web-security-${spec.key}.mp4`);
if (NO_AUDIO) {
  execFileSync('cp', [clean, finalPath]);
} else {
  const inputs = [], filters = [];
  spec.beats.forEach((b, i) => {
    const wav = abs(b.audio);
    inputs.push('-i', wav);
    filters.push(`[${i}:a]aresample=48000,adelay=delays=${Math.round(timeline[i].narrStart * 1000)}:all=1[a${i}]`);
  });
  const mix = spec.beats.map((b, i) => `[a${i}]`).join('') +
    `amix=inputs=${spec.beats.length}:normalize=0:dropout_transition=0,loudnorm=I=-16:TP=-1.5:LRA=11,apad=whole_dur=${cursor.toFixed(3)}[aout]`;
  const mixWav = path.join(outDir, 'mix.wav');
  execFileSync('ffmpeg', ['-y', '-v', 'error', ...inputs,
    '-filter_complex', filters.join(';') + ';' + mix, '-map', '[aout]', '-ar', '48000', '-ac', '2', mixWav],
    { stdio: ['ignore', 'inherit', 'inherit'] });
  execFileSync('ffmpeg', ['-y', '-v', 'error', '-i', clean, '-i', mixWav, '-map', '0:v', '-map', '1:a',
    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', finalPath],
    { stdio: ['ignore', 'inherit', 'inherit'] });
}

fs.writeFileSync(path.join(outDir, 'timeline.json'), JSON.stringify({ key: spec.key, total: cursor, timeline }, null, 1));
console.log(`\n${spec.key}: ${finalPath}  ${Math.floor(probe(finalPath) / 60)}m${(probe(finalPath) % 60).toFixed(1)}s  (${timeline.length} beats)`);
