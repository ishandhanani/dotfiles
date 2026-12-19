# Production: sound, picture, review

Read this once the script is agreed. The pipeline is a 2D film drawn in code, with every sound from ElevenLabs. `SK` below is this skill's directory.

## Set up

```bash
mkdir -p film/{voice,audio,art,src,out} && cd film
cp "$SK/assets/package.json" . && npm install
cp "$SK/assets/film.mjs" src/film.mjs
export ELEVEN_KEY_FILE=/path/to/key.txt     # or ELEVENLABS_API_KEY
```

Put the film directory in thread storage or another scratch location, not inside a source repository.

## Sound first

1. **Cast voices.** `node "$SK/scripts/eleven.mjs" voices` lists ids with their labels. Give each role a clearly different voice. Voices labelled for animation or characters suit comic authority figures.
2. **Record lines.** Write `voice/script.json` (format in the header of `eleven.mjs`) and run `eleven.mjs tts`. Lines are cached by key; delete `voice/<key>.mp3` to re-record one.
3. **Generate effects and music.** Write `audio/catalog.json` and run `eleven.mjs sound`. Describe one isolated sound per prompt, say where the microphone is, and end with what must be absent: "Close isolated foley, no music or speech." Use `"kind": "loop"` for room tone and `"kind": "music"` for score. For score, name the genre, tempo, key and instruments, and say how it starts.
4. **Place everything on the timeline.** Write `audio/timeline.json` (format in the header of `mix.mjs`) and run `mix.mjs`. It prints every line's final times, the spoken word count, and any lines that overlap.
5. **Fit lines to their windows** with `speed` (tempo only, up to about 1.28 before it sounds rushed) and `end` (trim). Give a comic character a `pitch` on its role (1.06 to 1.13) in place of hunting for a stranger voice.
6. **Check the mix by transcription:** `eleven.mjs stt out/mix.wav`. Every line should come back as written. A name that comes back as another word needs an on-screen caption card.

Music is the easiest place to break the deadpan. Use it to sell the wrapper (a sincere orchestral swell, a perfume-advert pad) and cut it dead at the turn.

## Picture

`src/film.mjs` exports `meta`, an optional `setup(kit)` and `draw(c, frame, kit)`. The starter is a sample of conventions, not a suggested format; replace its scene with whatever the script calls for (product screens, a set, a title sequence):

- `draw` is a pure function of the frame number, so any frame can be rendered alone.
- Scenes are chosen by time, and times come from `kit.cue('<line key>')`, never from numbers typed into the drawing code.
- Mouths open with `kit.amp('<role>', t)`, the loudness of that role's recorded voice at that moment.
- A second clock that advances every other frame gives motion a hand-animated feel.
- Board and caption text writes on with a clip rectangle that grows.

Guidance:

- **Design in a 1600 x 900 space** and render at any width.
- **Characters are drawn in code** from paths: a body, a head, eyes that blink, a mouth with a closed and an open state, and two or three poses. Do not copy an existing cartoon's look.
- **Backgrounds** can be drawn in code. If the host has an image-generation tool, generated plates in `art/` look better; load them in `setup`.
- **Text that carries facts is always drawn in code,** never baked into a generated image.
- **Stage it like film.** Cut between wide shots, close-ups and full-screen inserts. Change something at least every eight seconds.
- **Keep text clear of characters and other text.** This is the most common visible defect.
- **Commit to the wrapper's details:** a clock, a caption card with a title, period-appropriate typography.

Render:

```bash
node "$SK/scripts/render.mjs" still 1280 3.2 41.5 78     # single frames to out/stills/
node "$SK/scripts/render.mjs" video 1920 out/film.mp4    # full film with out/mix.wav
```

Rendering is fast: about 70 frames per second at 1600 x 900 on a workstation, so a 90 second film takes roughly half a minute. Re-render freely.

## Review loop

1. `"$SK/scripts/framesheet.sh" out/film.mp4 1.5` and read every sheet.
2. Look for overlapping text, a pose or framing held too long, text that is unreadable when small, and any stretch with nothing odd in it.
3. Read `out/captions.srt` against the script. Re-split captions by hand if a line breaks badly.
4. Check every on-screen identifier and number against the fact list.
5. Score the rubric in `anomaly-style.md`.

Frame sheets show picture only. Say so when reporting, and ask the user to judge the voice performances by ear.

## Changes after feedback

- **Change one line:** edit it in `voice/script.json`, delete its MP3, then run `eleven.mjs tts <key>`, `mix.mjs` and the render.
- **Cut a section:** remove its entries from the timeline and move later entries earlier; the picture follows because it reads the cue sheet.
- **Keep earlier cuts.** Write each revision to a new file name so the user can compare.

## Deliver

- `out/film.mp4` at 1080p, and a 720p copy if it will be shared in chat.
- `out/captions.srt` and `out/captions.vtt`.
- `out/stems/` with dialogue, effects and music.
- Links to the frame sheets, the rubric table, and a list of anything still rough.
