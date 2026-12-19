# Ideation: from a topic to a theme and a treatment

Read [anomaly-style.md](anomaly-style.md) first. This file is the method for producing ideas in that style for a new topic. Do the steps in order; each one narrows the next.

## 1. Write the mechanism sentence

State what the thing does in one literal sentence, with a verb and no adjectives. Not "intelligent dictation", but "it deletes the words you did not mean to say". Not "a deterministic simulation framework", but "it runs your program thousands of times while changing the clock, the network and the disk".

Then list three to six true, specific facts worth showing: real names, real numbers, one surprising property. These are the only raw material. If a joke needs a fact that is not on the list, the joke is about something else.

## 2. Choose an engine

An engine is the single wrong thing in an otherwise correct demonstration. The four reference videos each use a different one. Generate at least one idea per engine before choosing.

| Engine | The question to ask | Reference |
|---|---|---|
| **Wrong content** | What is the worst thing this could correctly process? | Hex: a dictation cleaner tidying instructions for hiding a body |
| **Too much authority** | What happens if it pursues a trivial goal with no limits? | OpenCode iOS: an agent sells a house to win a $15 mug |
| **Turned on the presenter** | What if the mechanism were applied to the person explaining it? | tear: a simulation tool run on its own host |
| **Wrong feeling** | What is the least appropriate emotion to have about this specification? | OpenMono: desire for a font |

Two more that follow the same logic:

- **Wrong scale:** the mechanism applied to something far too small or far too large (a distributed lock deciding who gets the last biscuit).
- **Taken literally:** a metaphor in the product's own vocabulary treated as physical fact (workers, pools, heartbeats, orphans, zombies, kill signals, starvation).

The engine must pass the **swap test**: if another product could be dropped into the same joke, the idea is about comedy in general and not about this topic. Rework it until the product's mechanism is what causes the events.

## 3. Choose a wrapper

The wrapper is the sincere genre the video pretends to be for its first 10 to 20 seconds. Pick one whose own rituals resemble the mechanism, so the explanation can be delivered inside the genre without stopping it.

| Mechanism is about | Wrappers whose rituals fit |
|---|---|
| Ordering, priority, fairness | Airline boarding, hospital triage, a nightclub door, a deli counter with numbered tickets |
| Routing, dispatch, placement | Air traffic control, a postal sorting office, a dating show, a wartime operations room |
| Observation, metrics, tracing | A nature documentary, a true-crime documentary, a museum audio guide |
| Testing, verification, simulation | Educational television, a crash-test facility, a courtroom |
| Automation, agents | A prestige phone advertisement, a butler training film, a heist briefing |
| Storage, caching, cleanup | A cooking show, an estate sale, a home-organising programme |
| A specification or a list of features | A perfume advertisement, a wine tasting, an auction |
| Security, permissions | An airline safety video, a customs desk, a bank advertisement |

Other reliable wrappers: a pharmaceutical advertisement with a side-effects reading, a 1990s corporate training video, a shopping channel, a children's programme, a public-information film, sports commentary.

Choose by fit, then by how much the genre lets the picture carry: wrappers with a strong visual grammar need fewer words.

## 4. Find the turn

The turn is the first moment something is wrong, placed after the straight section. Make it small and unremarked: a mug becomes a coconut, the beautiful object is a novelty mug, the sentence being dictated is about a body. Nobody comments. The audience should have a second of doubt about whether they saw it.

## 5. Build the ladder

Three rungs after the turn, each worse and each still a correct use of the mechanism. Write them as events, not lines. Then add a pull-back if the engine allows one: the scene was one of many, or was being watched, or has been running for years.

When the video has a teaching section, the examples on screen climb the same way:

1. Real examples from the domain, slightly odd but plausible.
2. One that is wrong in kind, shown without comment.
3. The one the ending depends on.
4. A name with no explanation.

Put the first odd example in the first third of the teaching section.

## 6. Write the ending first

Decide the last ten seconds before writing anything else. It is the mechanism taken one step further than the third rung, shown as a consequence. Then two flat words from whoever is left. Then a hard cut to the product name with a plain descriptor.

Useful shapes: the absurd example was real all along; the smallest character was in control; the mechanism has now been applied to the narrator; a news crawl reports the outcome; the genre swerves into a different one for five seconds.

## 7. Cast it

- At most three speaking roles. One voice is often enough.
- A sufferer who has the problem, an authority who explains, and optionally an object or animal that turns out to matter.
- Give the authority one deflating detail that is never mentioned: a general with a lanyard, a surgeon in swimming goggles.
- Dull names. Dale, Colin, Brenda.
- Add one background detail in the first scene that the ending explains.

## 8. Write three treatments and recommend one

Produce three treatments that use different engines and different wrappers. Use this form for each, and keep each under 150 words:

```
Title
Mechanism sentence:
Engine:            (one of the six)
Wrapper:           (the genre, in five words)
Straight section:  what is explained sincerely, and for how long
Turn:              the first wrong thing
Ladder:            rung 1 / rung 2 / rung 3 / pull-back
Ending:            consequence, the two words, the card
Facts used:        the real names and numbers that appear
```

Score all three against the rubric in `anomaly-style.md`, recommend one, and say in a sentence why the other two lose. If the user supplied beats, characters or a gag, every treatment keeps them and varies only what is left.

## Checks before leaving ideation

- **Swap test:** the jokes depend on this product's mechanism.
- **Mute test:** the escalation is clear with the sound off.
- **Explain test:** a viewer could say the mechanism sentence afterwards.
- **One wrong thing:** only the engine is wrong. A wrong content joke stacked on a wrong feeling joke on a talking animal reads as noise.
- **No inside jokes as load-bearing beats.** A reference only the team understands can be a background detail, never a rung.

## Common ways ideas go wrong

- Characters who are trying to be funny, or who react to the absurdity.
- Random events that are not caused by the mechanism.
- A premise that needs a paragraph of narration to set up.
- Jokes about the industry, the team or artificial intelligence in general.
- An explanation paused for a sketch, then resumed. The explanation and the joke have to be the same footage.
