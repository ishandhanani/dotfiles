// Starter film: copy to <film>/src/film.mjs and replace the scenes.
// Its content is a sample of the drawing conventions only. It is not a suggested format or premise.
// It shows the conventions the renderer expects: one pure draw(frame) function, scenes chosen by time,
// picture timing read from the cue sheet, mouths driven by the recorded voices, text that writes on.
export const meta = { fps: 24, duration: 12, W: 1600, H: 900 }

const ink = '#221925', cream = '#fff5d9', navy = '#213559', red = '#a52826', green = '#0d674e'
let c, t, q, kit, art = {}

export async function setup(k) {
  kit = k
  k.font('Pen', 'caveat', 700)
  k.font('Mark', 'permanent-marker', 400)
  k.font('Type', 'ibm-plex-mono', 600)
  k.font('Serif', 'fraunces', 800)
  k.font('Clean', 'dm-sans', 600)
  // background plates are optional: art.room = await k.image('art/room.png')
}

// ---- small drawing helpers -------------------------------------------------
const clamp = (x) => Math.min(1, Math.max(0, x))
const step = (a, b, v = t) => clamp((v - a) / (b - a))            // 0..1 while v runs from a to b
const ease = (x) => x * x * (3 - 2 * x)
const P = (d, fill, line = ink, w = 4) => { const p = new kit.canvas.Path2D(d); if (fill) { c.fillStyle = fill; c.fill(p) } if (line) { c.strokeStyle = line; c.lineWidth = w; c.stroke(p) } }
const rect = (x, y, w, h, f) => { c.fillStyle = f; c.fillRect(x, y, w, h) }
const oval = (x, y, rx, ry, f, l = null, w = 4) => { c.beginPath(); c.ellipse(x, y, Math.abs(rx), Math.abs(ry), 0, 0, 7); if (f) { c.fillStyle = f; c.fill() } if (l) { c.strokeStyle = l; c.lineWidth = w; c.stroke() } }
function T(text, x, y, size, color = ink, font = 'Clean', align = 'left') { c.font = `${size}px ${font}`; c.textAlign = align; c.textBaseline = 'middle'; c.fillStyle = color; c.fillText(text, x, y) }
// text that writes itself on from `at` seconds, like a marker
function note(text, x, y, size, color, at, font = 'Pen') {
  if (t < at) return
  c.save(); c.beginPath(); c.rect(x - 20, y - size, 1400 * step(at, at + 0.35), size * 2); c.clip(); T(text, x, y, size, color, font); c.restore()
}
const blink = (seed) => { const x = (q + seed) % 3.6; return x < 0.09 ? 0.08 : x < 0.16 ? 0.5 : 1 }

// ---- a character: the mouth opens with the loudness of role "h" ------------
function host(x, y, s) {
  const m = kit.amp('h', t), bob = Math.sin(q * 4) * 3 + m * 6
  c.save(); c.translate(x, y + bob); c.scale(s, s)
  P('M-150 330 Q-160 150 0 140 Q160 150 150 330Z', '#3d5a80')                       // body
  oval(0, 0, 120, 135, '#f2aa73', ink, 5)                                           // head
  for (const i of [-1, 1]) { oval(45 * i, -20, 30, 32 * blink(0.7), cream, ink, 4); oval(45 * i + 6, -16, 8, 9 * blink(0.7), ink) }
  if (m < 0.05) P('M-26 62 Q0 72 26 62', null, ink, 5)                              // closed
  else oval(0, 66, 22 - m * 6, 6 + m * 30, '#421c2b', ink, 4)                       // open with the voice
  c.restore()
}

// ---- scenes ----------------------------------------------------------------
function scene() {
  rect(0, 0, 1600, 900, '#6b4a2f')                                                  // wall (or c.drawImage(art.room, 0, 0, 1600, 900))
  rect(70, 110, 1080, 600, '#f6f1e4'); c.strokeStyle = '#b9b9b9'; c.lineWidth = 10; c.strokeRect(70, 110, 1080, 600)
  T('PANEL TITLE', 110, 180, 54, navy, 'Mark')
  const a = kit.cue('point').start                                                  // board follows the recorded line
  note('exact_real_name', 130, 300, 52, navy, a + 0.4, 'Type')
  note('79', 930, 300, 64, green, a + 0.9)
  note('something_slightly_wrong', 130, 400, 52, navy, a + 1.6, 'Type')
  note('!', 930, 400, 64, red, a + 2.2)
  host(1360, 420, 1)
}
function card() {
  rect(0, 0, 1600, 900, '#000')
  T('Product name', 800, 410, 90, '#fff', 'Clean', 'center')
  T('One plain line.', 800, 520, 52, '#a0d93b', 'Clean', 'center')
}

export function draw(ctx, frame, k) {
  c = ctx; kit = k
  t = frame / meta.fps
  q = Math.floor(frame / 2) / 12          // clock that advances every second frame, for a hand-animated feel
  rect(0, 0, 1600, 900, '#0d1218')
  if (t < kit.cue('point').end + 1.5) scene()
  else card()
}
