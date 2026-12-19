#!/usr/bin/env node
// ElevenLabs helper for skit videos. Run from the film project directory.
//
//   node eleven.mjs voices                 list voice ids, names and labels (free)
//   node eleven.mjs tts [key ...]          voice/script.json -> voice/<key>.mp3 + voice/<key>.json (character timings)
//   node eleven.mjs sound [id ...]         audio/catalog.json -> audio/<id>.wav (effects, loops, music)
//   node eleven.mjs stt <audio> [out.json] transcript with word times, to check that the mix is intelligible
//
// Existing outputs are kept: delete a file to regenerate it. The key is read from
// $ELEVENLABS_API_KEY, or from the file named by $ELEVEN_KEY_FILE.
import fs from 'node:fs'

function apiKey() {
  if (process.env.ELEVENLABS_API_KEY) return process.env.ELEVENLABS_API_KEY.trim()
  if (process.env.ELEVEN_KEY_FILE) return fs.readFileSync(process.env.ELEVEN_KEY_FILE, 'utf8').trim()
  console.error('Set ELEVENLABS_API_KEY, or ELEVEN_KEY_FILE to a file that holds the key.')
  process.exit(2)
}
const KEY = apiKey()
const API = 'https://api.elevenlabs.io/v1/'

async function call(path, init = {}) {
  const r = await fetch(API + path, { ...init, headers: { 'xi-api-key': KEY, ...(init.headers || {}) } })
  if (!r.ok) throw new Error(`${path.split('?')[0]} -> ${r.status} ${(await r.text()).slice(0, 300)}`)
  return r
}
const json = (body) => ({ method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })

async function pool(items, n, fn) {
  const queue = [...items]
  let failed = 0
  await Promise.all(Array.from({ length: n }, async () => {
    while (queue.length) {
      const it = queue.shift()
      try { await fn(it) } catch (e) { failed++; console.error(`FAIL ${it}: ${e.message}`) }
    }
  }))
  if (failed) process.exitCode = 1
}

function wavHeader(bytes, rate = 44100, channels = 2) {
  const h = Buffer.alloc(44)
  h.write('RIFF', 0); h.writeUInt32LE(bytes + 36, 4); h.write('WAVEfmt ', 8); h.writeUInt32LE(16, 16)
  h.writeUInt16LE(1, 20); h.writeUInt16LE(channels, 22); h.writeUInt32LE(rate, 24)
  h.writeUInt32LE(rate * channels * 2, 28); h.writeUInt16LE(channels * 2, 32); h.writeUInt16LE(16, 34)
  h.write('data', 36); h.writeUInt32LE(bytes, 40)
  return h
}

async function voices() {
  const v = await (await call('voices')).json()
  for (const x of v.voices) console.log([x.voice_id, x.name, Object.values(x.labels || {}).join(', ')].join('  |  '))
  const s = await (await call('user/subscription')).json().catch(() => null)
  if (s) console.error(`credits used ${s.character_count} of ${s.character_limit}`)
}

// voice/script.json: { "voices": {"n": "<voice id>"}, "seed": 38382,
//   "lines": { "intro": { "who": "n", "text": "[dryly] Spoken text.", "speed": 1.0 } } }
async function tts(only) {
  const script = JSON.parse(fs.readFileSync('voice/script.json', 'utf8'))
  const keys = Object.keys(script.lines).filter((k) => (!only.length || only.includes(k)) && !fs.existsSync(`voice/${k}.mp3`))
  await pool(keys, 3, async (k) => {
    const line = script.lines[k]
    const voice = script.voices[line.who]
    if (!voice) throw new Error(`no voice id for role "${line.who}"`)
    const body = {
      text: line.text, model_id: script.model || 'eleven_v3', seed: line.seed ?? script.seed ?? 38382,
      voice_settings: { stability: 0.5, similarity_boost: 0.8, speed: line.speed ?? 1 },
    }
    const v = await (await call(`text-to-speech/${voice}/with-timestamps?output_format=mp3_44100_128`, json(body))).json()
    fs.writeFileSync(`voice/${k}.mp3`, Buffer.from(v.audio_base64, 'base64'))
    fs.writeFileSync(`voice/${k}.json`, JSON.stringify(v.alignment))
    console.log(`ok ${k}  ${v.alignment.character_end_times_seconds.at(-1).toFixed(2)} s`)
  })
}

// audio/catalog.json: { "bell": { "seconds": 1.0, "prompt": "A small desk bell, one clear ding ...", "kind": "sfx" | "loop" | "music" } }
async function sound(only) {
  const catalog = JSON.parse(fs.readFileSync('audio/catalog.json', 'utf8'))
  const ids = Object.keys(catalog).filter((k) => (!only.length || only.includes(k)) && !fs.existsSync(`audio/${k}.wav`))
  await pool(ids, 3, async (id) => {
    const c = catalog[id]
    let r
    if (c.kind === 'music') {
      r = await call('music?output_format=pcm_44100', json({ prompt: c.prompt, music_length_ms: Math.round(c.seconds * 1000), force_instrumental: c.instrumental ?? true, model_id: 'music_v1' }))
      const pcm = Buffer.from(await r.arrayBuffer())
      fs.writeFileSync(`audio/${id}.wav`, Buffer.concat([wavHeader(pcm.length), pcm]))
    } else {
      r = await call('sound-generation?output_format=wav_44100', json({ text: c.prompt, duration_seconds: c.seconds, loop: c.kind === 'loop', prompt_influence: c.influence ?? 0.5, model_id: c.model || 'eleven_text_to_sound_v2' }))
      fs.writeFileSync(`audio/${id}.wav`, Buffer.from(await r.arrayBuffer()))
    }
    console.log(`ok ${id}  cost ${r.headers.get('character-cost') ?? '?'}`)
  })
}

async function stt(file, out) {
  const data = new FormData()
  data.append('file', new Blob([fs.readFileSync(file)]), 'audio.wav')
  data.append('model_id', 'scribe_v2')
  const r = await (await call('speech-to-text', { method: 'POST', body: data })).json()
  if (out) fs.writeFileSync(out, JSON.stringify(r))
  console.log(r.text)
}

const [cmd, ...rest] = process.argv.slice(2)
const run = { voices, tts: () => tts(rest), sound: () => sound(rest), stt: () => stt(rest[0], rest[1]) }[cmd]
if (!run) { console.error('usage: eleven.mjs voices | tts [key ...] | sound [id ...] | stt <audio> [out.json]'); process.exit(2) }
run().catch((e) => { console.error(e.message); process.exit(1) })
