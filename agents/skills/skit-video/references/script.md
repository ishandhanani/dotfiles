# Script and cue sheet

Start from the chosen treatment. The dialogue is the smallest part of the script.

## The script package

Deliver these together:

- **Beat table:** every shot with its time, shot size or camera move, picture and sound. Format below.
- **Cast sheet:** one line per character for the look, including the deflating detail, and one line of voice direction written as a specific comparison ("a hotel receptionist reading out a ransom note"), not a list of adjectives.
- **Sound cues:** where music enters and where it stops dead, each effect, and each deliberate silence.
- **Callbacks:** every planted detail with the beat that pays it off.
- **Alternative endings:** three to five, increasingly unhinged, each still a valid use of the mechanism. Recommend one.
- **Fact list:** described under the beat table.

## Shapes

Pick the shape the engine implies. The skeleton times are for 75 to 90 seconds; scale them down for shorter films.

| Shape | Suits | Skeleton |
|---|---|---|
| **One voice over product pictures** | Wrong content, wrong feeling | Straight open 0-12 s; one feature per line, each line a rung; the last line is the ending; card |
| **Runaway demo** | Too much authority | Wrapper 0-15 s; the instruction; escalation told through screens; consequence; card |
| **Host and control room** | Turned on the presenter | Straight explanation 0-18 s; turn; reveal who is doing it; ladder with pull-backs; card |
| **Literal staging** | Taken literally, wrong scale | A genre host sets the scene 0-14 s; the product's vocabulary is acted out; ladder; the real product appears to resolve it; card |
| **Character story** | Any engine, when the user wants characters | The problem in pictures; the product arrives; it is used correctly; it is used on the wrong thing; consequence; card |

## Budgets

- **Length:** 45 to 90 seconds. Shorter is better; the shortest reference is 44 seconds.
- **Words:** at most 1.2 spoken words per second, which is about 110 at 90 seconds and 55 at 45. Count them. First drafts run a third over; cut narration that describes what the picture shows, then cut adjectives.
- **Straight section:** 10 to 20 seconds of sincere genre before the turn, or none at all in a plain demo under 45 seconds.
- **Longest shot:** 8 seconds without a cut or a visible change.
- **End card:** 3 to 4 seconds, unless a sound gag needs longer.

## Beat table

Write the beats as rows. Every row has a picture; rows without dialogue are normal. Times are provisional until the lines are recorded and mixed.

```
#   time        picture                                   sound / line
1   0.0-4.5     wide, slow push in: title frame           NARRATOR: ...
2   4.5-8.5     ...                                       [one soft tick]
```

After the table, give the spoken word count and a fact list: every item that appears on screen or in a line, marked as verified (with its source location), derived (computed from source figures, to be confirmed with the user) or invented (the wrong thing, never a claim about the product).

## Writing lines

- One idea per line, eight words or fewer where possible. Single-word lines are the strongest.
- Technical lines must be correct as written. Do not trade accuracy for rhythm.
- Reactions are understated or absent. Never explain a joke, and do not make every line a punchline.
- The technical explanation is the anchor. Write it so someone who works on the product would call it correct and clear, then leave it alone.
- Name the product once, at the end, or let the card do it.

## Timing and sound

These come from the secondary influences in [influences.md](influences.md).

- **Silence is a beat.** Leave at least half a second after the turn and a full second before the last line. Let a pause run slightly too long.
- **Music sells the wrapper sincerely,** then cuts to dead silence. Do not fade it.
- **Cut hard.** No transitions between scenes, and no wind-down before the card.
- **Sound effects are specific and a little too loud.** One exact, isolated sound is funnier than a bed of noise.

## Writing lines for text-to-speech

Each line has spoken text and, optionally, caption text (the `show` field in `voice/script.json`).

- Put a delivery tag in square brackets at the start of the spoken text: `[deadpan]`, `[dryly]`, `[whispers]`, `[matter-of-fact]`, `[hesitant]`, `[nervous]`. Avoid tags that produce wordless noises.
- Spell acronyms and symbols the way they are said (`A P I`, `p ninety-five`) and put the correct written form in `show`.
- Write a longer and a shorter version of any line that must fit a fixed window, and keep whichever fits.
- If a name sounds like a common word, put it on screen when it is first spoken.

## The cue sheet is the only clock

Lines are placed on a timeline (`audio/timeline.json`), mixed, and the mixer writes the final start and end of every line to `out/cues.json`. Picture timing reads from that file. When a section is cut or a line changes length, edit the timeline and re-mix; do not keep a second set of times in the drawing code.
