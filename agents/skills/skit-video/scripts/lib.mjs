// Shared helpers: find ffmpeg and load modules from the film project (the current directory).
import { createRequire } from 'node:module'
import { execFileSync } from 'node:child_process'
import path from 'node:path'

export const projectRequire = createRequire(path.join(process.cwd(), 'package.json'))

export function ffmpegPath() {
  if (process.env.FFMPEG) return process.env.FFMPEG
  try { return projectRequire('@ffmpeg-installer/ffmpeg').path } catch {}
  try { execFileSync('ffmpeg', ['-version'], { stdio: 'ignore' }); return 'ffmpeg' } catch {}
  throw new Error('No ffmpeg: run `npm install` in the film directory (see assets/package.json) or set FFMPEG.')
}
