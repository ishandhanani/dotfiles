---
name: skit-video
description: Come up with the theme, treatment and script for a short deadpan comedy video about a technical topic in the style of Anomaly's launch videos, then produce it with ElevenLabs voices and a code-drawn 2D render. Run only when explicitly invoked.
user-invocable: true
disable-model-invocation: true
---

# Skit Video

Turn a topic into a 45 to 90 second video in the style of Anomaly's launch videos: a product demonstrated correctly, inside a sincere genre, with exactly one thing wrong. The target feeling is a late-night comedy short that a marketing department approved through an administrative error: the viewer sends it to a friend first, and only afterwards notices they learned how the product works.

Most of the value is in the idea. Spend the effort on the theme, the treatment and the script; production is a mechanical step after that.

**Input:** a topic (a PR, design doc, deck, feature, or a plain description). Optional: beats or gags the user already wants, whether Clod should appear, reference videos, length, a deadline.

**Output:** three scored treatments with a recommendation, a script package (beat table, cast sheet, sound cues, callbacks, alternative endings), and, unless the user only wants the writing, a finished film with captions and stems.

## Rules

- **The demo is the joke.** The product works exactly as it really does. Only its content, its target, its scale or the feeling about it is wrong. The best version is an irresponsible but technically valid use of the product. If the jokes would survive swapping in a different product, start again.
- **Facts come from the source.** Every name, number and claim about the product, on screen or in a line, must exist in the source material. Check by reading it. Do not build or run the product to get numbers unless the user asks for a live demo.
- **Only the wrong thing is invented.** Made-up content is allowed where it is the engine's wrong thing (the absurd input, a fictional person). It is never a claim about the product, and it is listed separately from the facts.
- **The user's beats are fixed points.** Keep any outline, character or gag the user supplies and build around it. Suggest changes; do not make them silently.
- **Play it straight.** The characters live in this world. Nobody acknowledges a joke or the audience, and no joke is explained. A character may acknowledge the production crew once, as texture.
- **Dark premise, clean words.** Follow the references into crime and ruin if the idea calls for it, without profanity unless the user asks.
- **Original content, characters and art.** Reusing a reference video's engine, wrapper or shape is the method. Reusing its content, characters or look is copying. The user's own recurring character, Clod, is available for any film: see [references/clod.md](references/clod.md).
- **ElevenLabs is the only paid service.** The key comes from `ELEVENLABS_API_KEY` or `ELEVEN_KEY_FILE`; ask if neither is set. Do not add other paid generation services unless the user asks.

## Workflow

1. **Ground the topic.** Read the source, then write the mechanism sentence and the fact pool as described in step 1 of [references/ideation.md](references/ideation.md).
2. **Load the style.** Read [references/anomaly-style.md](references/anomaly-style.md): four reference videos taken apart, the rules they share, and the rubric. If the user names newer or different reference videos, study them with the method at the end of that file and add what you find. Then read [references/influences.md](references/influences.md) for the two secondary influences, Eric André and Adult Swim, which shape editing and texture.
3. **Ideate.** Follow the rest of `ideation.md`: engine, wrapper, turn, ladder, ending, cast, texture. Write three treatments that use different engines and wrappers, score each against the rubric, and recommend one.
4. **Send the treatments** in one message. If the user asked to approve the idea first, stop here. Otherwise continue with the recommended one and say so.
5. **Write the script package.** Read [references/script.md](references/script.md) for what it contains, the shapes, the budgets and how to write lines for text-to-speech.
6. **Produce it.** Read [references/production.md](references/production.md). Sound is finished before picture, because picture timing is read from the recorded lines. State an ETA, deliver a complete rough cut early, and say which parts are rough.
7. **Score the cut** against the rubric, fix what fails, and report the table honestly, including what still fails. Then iterate on feedback one change at a time.

## Toolkit

Run from the film directory. Each script's header documents its input files.

| Script | Purpose |
|---|---|
| `scripts/eleven.mjs` | List voices; generate lines, sound effects and music; transcribe a mix to check it |
| `scripts/mix.mjs` | Mix the soundtrack from a timeline; writes the master, stems, cue sheet, mouth levels and captions |
| `scripts/render.mjs` | Render stills or the full video from `src/film.mjs` |
| `scripts/framesheet.sh` | Timestamped contact sheets of any video, for review without playback |
| `assets/film.mjs`, `assets/package.json` | Starter film and its dependencies |

## Done when

- Three treatments were scored and one was chosen, by the user or by recommendation.
- The script package is complete and at or under the word budget, and its fact list marks every item as verified, derived or invented.
- If a film was requested: a full-length 1080p MP4 with soundtrack and captions exists, its link is in the reply, and the rubric table is reported with failures named.
