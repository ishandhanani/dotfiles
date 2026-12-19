#!/usr/bin/env node
// Mix the soundtrack from audio/timeline.json. Run from the film project directory.
//
//   node mix.mjs
//
// Reads   voice/script.json, voice/<key>.mp3, audio/<id>.wav, audio/timeline.json
// Writes  out/mix.wav              stereo master, 44.1 kHz
//         out/stems/*.wav          dialogue, effects and music, each starting at zero
//         out/cues.json            final start and end of every spoken line (use these for picture timing)
//         out/levels.json          loudness of every line per video frame (drives mouths)
//         out/captions.srt, .vtt   dialogue plus any sound captions
//
// audio/timeline.json:
// { "fps": 24, "duration": 87.75,
//   "roles": { "h": { "name": "Host", "pitch": 1.09 } },
//   "dialogue": [ { "k": "intro", "start": 0.18, "speed": 1.18, "end": 5.25, "gain": -3 } ],
//   "sound":    [ { "id": "hammer", "start": 6.1, "gain": -6, "dur": 0.7, "offset": 0, "fade": 0.1, "pan": 0,
//                   "stem": "effects", "caption": "[hammering]" } ] }
// speed changes tempo only; a role's pitch shifts every line that role speaks; end trims a line (seconds);
// gain is in dB; fade is a fade-out in seconds; pan runs from -1 (left) to 1 (right).
import fs from 'node:fs'
import { execFileSync } from 'node:child_process'
import { ffmpegPath } from './lib.mjs'

const FF = ffmpegPath()
const RATE = 44100
const tl = JSON.parse(fs.readFileSync('audio/timeline.json', 'utf8'))
const script = JSON.parse(fs.readFileSync('voice/script.json', 'utf8'))
const fps = tl.fps || 24
const total = Math.round(tl.duration * RATE)
const stems = { dialogue: new Float32Array(total * 2), effects: new Float32Array(total * 2), music: new Float32Array(total * 2) }

function decode(file, filter = 'anull') {
  const raw = execFileSync(FF, ['-v', 'error', '-i', file, '-af', filter, '-ar', String(RATE), '-ac', '2', '-f', 'f32le', '-'], { maxBuffer: 1 << 30 })
  return new Float32Array(raw.buffer, raw.byteOffset, raw.length / 4)
}

function add(buf, data, start, { gain = 0, dur = 1e9, offset = 0, fade = 0, pan = 0 } = {}) {
  const g = 10 ** (gain / 20), a = Math.round(start * RATE), b = Math.floor(offset * RATE)
  const n = Math.min(data.length / 2 - b, Math.round(dur * RATE), total - a)
  for (let i = 0; i < n; i++) {
    const vol = g * (fade ? Math.min(1, (n - i) / (RATE * fade)) : 1)
    buf[2 * (i + a)] += data[2 * (i + b)] * vol * (1 - Math.max(0, pan))
    buf[2 * (i + a) + 1] += data[2 * (i + b) + 1] * vol * (1 + Math.min(0, pan))
  }
  return n / RATE
}

const cues = [], levels = {}, captions = []
const shown = (line) => line.show ?? line.text.replace(/\[[^\]]*\]\s*/g, '')

for (const d of tl.dialogue) {
  const line = script.lines[d.k]
  if (!line) throw new Error(`timeline line "${d.k}" is not in voice/script.json`)
  const role = (tl.roles || {})[line.who] || {}
  const pitch = role.pitch || 1, speed = d.speed || 1
  const data = decode(`voice/${d.k}.mp3`, `highpass=f=75,asetrate=${Math.round(RATE * pitch)},aresample=${RATE},atempo=${(speed / pitch).toFixed(5)}`)
  const dur = add(stems.dialogue, data, d.start, { gain: d.gain ?? -3, dur: d.end ?? 1e9, fade: 0.009 })
  const energy = []
  for (let i = 0; i < dur * fps; i++) {
    const a = Math.round(RATE * i / fps), b = Math.round(RATE * (i + 1) / fps)
    let v = 0
    for (let j = a; j < b; j++) v += (data[2 * j] || 0) ** 2
    energy.push(+Math.min(1, Math.sqrt(v / (b - a)) * 7).toFixed(3))
  }
  levels[d.k] = { role: line.who, start: d.start, dur, energy }
  cues.push({ k: d.k, who: role.name || line.who, start: d.start, end: +(d.start + dur).toFixed(3), text: shown(line) })
  // captions: lines of at most about 42 characters, balanced so no caption is a lone short word
  const words = shown(line).split(/\s+/), textLen = words.join(' ').length
  const parts = Math.max(1, Math.ceil(textLen / 42)), target = textLen / parts, chunks = ['']
  for (const w of words) {
    const cur = chunks.at(-1)
    if (cur && chunks.length < parts && cur.length + w.length / 2 > target) chunks.push('')
    chunks[chunks.length - 1] = (chunks.at(-1) + ' ' + w).trim()
  }
  const chars = chunks.reduce((s, c) => s + c.length, 0)
  let t = d.start
  for (const c of chunks) { const len = dur * c.length / chars; captions.push([t, t + len, c]); t += len }
}

for (const s of tl.sound || []) {
  const data = decode(`audio/${s.id}.wav`)
  const dur = add(stems[s.stem || 'effects'], data, s.start, s)
  if (s.caption) captions.push([s.start, s.start + Math.max(dur, 0.8), s.caption])
}

// master: sum of stems with a gentle soft clip above 0.69
const mix = new Float32Array(total * 2)
let peak = 0
for (let i = 0; i < mix.length; i++) {
  let a = stems.dialogue[i] + stems.effects[i] + stems.music[i]
  peak = Math.max(peak, Math.abs(a))
  if (Math.abs(a) > 0.69) a = Math.sign(a) * (0.69 + 0.215 * Math.tanh((Math.abs(a) - 0.69) / 0.215))
  mix[i] = a
}

fs.mkdirSync('out/stems', { recursive: true })
function writeWav(name, buf) {
  execFileSync(FF, ['-v', 'error', '-y', '-f', 'f32le', '-ar', String(RATE), '-ac', '2', '-i', '-', '-c:a', 'pcm_s24le', name], { input: Buffer.from(buf.buffer, buf.byteOffset, buf.byteLength) })
}
writeWav('out/mix.wav', mix)
for (const [k, v] of Object.entries(stems)) writeWav(`out/stems/${k}.wav`, v)
fs.writeFileSync('out/cues.json', JSON.stringify(cues, null, 1))
fs.writeFileSync('out/levels.json', JSON.stringify({ fps, lines: levels }))

captions.sort((x, y) => x[0] - y[0])
const stamp = (t) => new Date(Math.round(t * 1000)).toISOString().slice(11, 23)
for (const kind of ['srt', 'vtt']) {
  const f = (t) => (kind === 'vtt' ? stamp(t) : stamp(t).replace('.', ','))
  fs.writeFileSync(`out/captions.${kind}`, (kind === 'vtt' ? 'WEBVTT\n\n' : '') + captions.map(([a, b, s], i) => `${i + 1}\n${f(a)} --> ${f(b)}\n${s}`).join('\n\n') + '\n')
}

const words = cues.reduce((n, c) => n + c.text.split(/\s+/).length, 0)
console.log(`mix ${tl.duration}s  lines ${cues.length}  spoken words ${words}  raw peak ${peak.toFixed(2)}`)
for (const c of cues) console.log(`${c.start.toFixed(2).padStart(6)} - ${c.end.toFixed(2).padStart(6)}  ${c.who.padEnd(9)} ${c.text}`)
for (let i = 1; i < cues.length; i++) if (cues[i].start < cues[i - 1].end - 0.01) console.log(`OVERLAP: "${cues[i - 1].k}" runs into "${cues[i].k}" by ${(cues[i - 1].end - cues[i].start).toFixed(2)} s`)
