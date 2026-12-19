#!/usr/bin/env node
// Render src/film.mjs. Run from the film project directory.
//
//   node render.mjs still <width> <seconds> [seconds ...]        -> out/stills/<seconds>.jpg
//   node render.mjs video <width> [out/film.mp4] [--from s] [--to s]
//
// src/film.mjs exports:
//   meta                 { fps, duration, W, H }   W x H is the drawing coordinate space, for example 1600 x 900
//   async setup(kit)     optional; load fonts and images here
//   draw(c, frame, kit)  draw one frame on the 2D context c; it must depend only on the frame number
// kit: { canvas, fps, W, H, cues, cue(k), amp(role, t), font(family, pkg, weight), image(path) }
//   cue(k)        -> { start, end } of a spoken line from out/cues.json
//   amp(role, t)  -> 0..1 loudness of that role's voice at time t, from out/levels.json (use it to open mouths)
// The video gets out/mix.wav as its soundtrack when that file exists.
import fs from 'node:fs'
import path from 'node:path'
import { spawn } from 'node:child_process'
import { pathToFileURL } from 'node:url'
import { ffmpegPath, projectRequire } from './lib.mjs'

const [mode, widthArg, ...rest] = process.argv.slice(2)
if (!['still', 'video'].includes(mode) || !+widthArg) {
  console.error('usage: render.mjs still <width> <seconds ...> | video <width> [out.mp4] [--from s] [--to s]')
  process.exit(2)
}
const canvasLib = projectRequire('@napi-rs/canvas')
const film = await import(pathToFileURL(path.resolve('src/film.mjs')).href)
const { fps = 24, duration, W = 1600, H = 900 } = film.meta
const width = +widthArg, height = Math.round(width * H / W / 2) * 2

const read = (f, d) => (fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : d)
const cues = read('out/cues.json', [])
const levels = read('out/levels.json', { lines: {} }).lines
const kit = {
  canvas: canvasLib, fps, W, H, cues,
  cue: (k) => cues.find((c) => c.k === k) || { start: Infinity, end: Infinity },
  amp(role, t) {
    for (const v of Object.values(levels)) {
      const j = Math.floor((t - v.start) * fps)
      if (v.role === role && j >= 0 && j < v.energy.length) return v.energy[j] * 0.62 + (v.energy[j + 1] || 0) * 0.38
    }
    return 0
  },
  font(family, pkg, weight) {
    const dir = path.dirname(projectRequire.resolve(`@fontsource/${pkg}/package.json`))
    canvasLib.GlobalFonts.registerFromPath(path.join(dir, 'files', `${pkg}-latin-${weight}-normal.woff`), family)
  },
  image: (p) => canvasLib.loadImage(p),
}
if (film.setup) await film.setup(kit)

const canvas = canvasLib.createCanvas(width, height)
const c = canvas.getContext('2d')
function frame(i) {
  c.setTransform(width / W, 0, 0, height / H, 0, 0)
  c.lineJoin = c.lineCap = 'round'
  c.imageSmoothingQuality = 'high'
  c.save()
  film.draw(c, i, kit)
  c.restore()
}

if (mode === 'still') {
  fs.mkdirSync('out/stills', { recursive: true })
  for (const s of rest) {
    frame(Math.round(+s * fps))
    fs.writeFileSync(`out/stills/${s}.jpg`, canvas.toBuffer('image/jpeg', 92))
    console.log(`out/stills/${s}.jpg`)
  }
} else {
  const opt = (name, d) => (rest.includes(name) ? +rest[rest.indexOf(name) + 1] : d)
  const out = rest[0] && !rest[0].startsWith('--') ? rest[0] : 'out/film.mp4'
  const from = opt('--from', 0), to = opt('--to', duration)
  const first = Math.round(from * fps), last = Math.round(to * fps)
  fs.mkdirSync(path.dirname(out), { recursive: true })
  const audio = fs.existsSync('out/mix.wav') ? ['-ss', String(from), '-t', String(to - from), '-i', 'out/mix.wav', '-c:a', 'aac', '-b:a', '256k'] : ['-an']
  const ff = spawn(ffmpegPath(), ['-loglevel', 'error', '-y', '-f', 'rawvideo', '-pixel_format', 'rgba', '-video_size', `${width}x${height}`, '-framerate', String(fps), '-i', '-',
    ...audio, '-c:v', 'libx264', '-preset', 'fast', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] })
  const t0 = Date.now()
  for (let i = first; i < last; i++) {
    frame(i)
    if (!ff.stdin.write(Buffer.from(canvas.data()))) await new Promise((r) => ff.stdin.once('drain', r))
  }
  ff.stdin.end()
  const code = await new Promise((r) => ff.on('close', r))
  console.log(`${out}  ${last - first} frames at ${width}x${height} in ${((Date.now() - t0) / 1000).toFixed(1)} s`)
  process.exitCode = code
}
