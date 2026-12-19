# Script and cue sheet

Start from the chosen treatment. The script is a table of beats with times; the dialogue is the smallest part of it.

## Shapes

Pick the shape the engine implies. Times are for a 75 to 90 second film.

| Shape | Use when | Skeleton |
|---|---|---|
| **One voice over product pictures** | Wrong content, wrong feeling | Straight open 0-12 s; one feature per line, each line a rung; last line is the ending; card |
| **Runaway demo** | Too much authority | Wrapper 0-15 s; the instruction; escalation told through screens; consequence; card |
| **Host and control room** | Turned on the presenter | Straight lesson 0-18 s; turn; reveal who is doing it; ladder with pull-backs; card |
| **Sufferer, visitor, lesson** | The user wants a character story | Problem in pictures 0-14 s; a visitor arrives; 25 s lesson with the example ladder; the sufferer misuses it; consequence; card |

## Budgets

- **Length:** 45 to 90 seconds. Shorter is better; the shortest reference is 44 seconds.
- **Words:** 110 or fewer. Count them. First drafts run 130 to 150; cut narration that describes what the picture shows, then cut adjectives.
- **Straight section:** 10 to 20 seconds of sincere genre before the turn.
- **Teaching section,** if there is one: 25 seconds at most, in three to five steps, with a picture change at each step.
- **Longest shot:** 8 seconds without a cut or a visible change.
- **End card:** 3 to 4 seconds, unless a sound gag needs longer.

## Beat table

Write the script as rows. Every row has a picture; rows without dialogue are normal.

```
#   time        picture                                   sound / line
1   0.0-5.5     wide: ...                                 NARRATOR: ...
2   5.5-9.6     ...                                       [hammering]
```

After the table, list every fact that appears on screen or in a line, with its source location. Check each against the source before recording.

## Writing lines

- One idea per line, eight words or fewer where possible. Single-word lines are the strongest ("Yes." "Wait." "Dale.").
- Authority figures speak plainly and literally. Technical lines must be correct as written; do not trade accuracy for rhythm.
- Reactions are understated. "Oh, cool." "Oh no."
- Name the product once, at the end, or let the card do it.

## Writing lines for text-to-speech

- Put a delivery tag in square brackets at the start of a line: `[deadpan]`, `[dryly]`, `[whispers]`, `[matter-of-fact]`, `[hesitant]`, `[nervous]`. Avoid tags that produce wordless noises.
- Spell acronyms the way they are said: `G R P C`, `K V`, `A.I.`. Keep the correct spelling for captions in the line's `show` field.
- Write a longer and a shorter version of any line that must fit a fixed window, and keep whichever fits.
- If a name sounds like a common word, put it on screen in a caption card when it is first spoken.

## The cue sheet is the only clock

Lines are placed on a timeline (`audio/timeline.json`), mixed, and the mixer writes the final start and end of every line to `out/cues.json`. Picture timing reads from that file. When a section is cut or a line changes length, edit the timeline and re-mix; do not keep a second set of times in the drawing code.
