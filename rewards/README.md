# Rewards: pixel-art guideline

A Reward is the pixel-art Scene played when the learner passes an Exercise,
shown with the Ending their Reward level earned (see `GLOSSARY.md`). Each
Scene is one YAML file in this folder; adding one needs no code change.

## The Story

The Scenes tell one **Story**, shared by every Track, a **Chapter** at a
time. A Scene's Chapter is the number its file name starts with:
`001_wizard_spell.yaml` is Chapter 1, the Scene named `wizard_spell`.

- The learner's first completion of an Exercise, in any Track or Domain,
  plays the next Chapter: the first completion plays Chapter 1, the second
  Chapter 2, and so on. Tossed Chapters are skipped; pending and approved
  ones play.
- That Exercise keeps its Chapter (it's recorded in Progress). A Reattempt,
  or passing it again after a Track reset, replays the same Chapter with
  the Ending the new Attempt earned, and doesn't move the Story forward.
- If an Exercise's Chapter has since been tossed, another Chapter the
  learner has already reached plays instead.
- When the learner has completed more Exercises than there are Chapters, a
  random earlier Chapter plays (and is recorded for that Exercise), so a
  Reward never fails for want of art. A Chapter drawn later carries the
  Story on from there.
- A Full reset (`--reset-progress`, or the main menu's reset) starts the
  Story over.

The Story needs **one Chapter per Exercise** to play through without
repeats: 58 for today's bundled content. `python scripts/preview_rewards.py
--status` lists the Chapters in Story order and says how many more are
needed. The Cast (see `GLOSSARY.md`) recurs across Chapters, so a Chapter
can build on the ones before it.

## How a Reward plays

When an Exercise passes, the game plays its Chapter's **opening**, then the
**Ending** for the learner's Reward level:

| Reward level | Hints revealed | Ending |
|--------------|----------------|--------|
| 0 | none (Mastered) | triumphant: the big finish |
| 1 | Concept | a good result, smaller |
| 2 | Discovery nudge | it half works |
| 3 | Partial answer | it fizzles, gently funny |
| 4 | Full answer | small and comic: a shrug, a puff of smoke, a stranded red shirt |

The Endings must be **clearly ordered** from triumphant (0) to comic (4): a
learner should be able to tell at a glance which one they earned. Gentle
humour is welcome at the lower levels; never mock the learner.

Any key skips to the last frame, which stays on screen, so make it a pleasant
resting pose. Players can turn Rewards off with `--no-animations`.

## Pixel art

- **Canvas: 40 × 24 pixels.** Each terminal cell shows two stacked pixels
  (half-block characters), so a Scene takes 12 lines × 40 columns. Every
  sprite placement must fit inside the canvas.
- **Palette: at most 12 colours**, one letter each. Fewer is better.
- **Transparent background.** No sky, ground, star field, border or
  full-screen fill: the Scene sits on the learner's own terminal background,
  light or dark. Leave everything that isn't a character or effect as `.`.
- **Movement, not poses.** Characters should enter, walk, jump, chase, wave.
  A sprite moves by changing its coordinates from frame to frame.
- **Length:** the opening plus the Mastered Ending runs at most 6 seconds;
  the Full answer Ending alone at most about 2 seconds. Duration is frames ×
  `delay`.
- **Themes:** `quest` (wizards, knights, orcs, dragons, halflings, hills),
  `starship` (crews in coloured uniform shirts, shuttles, consoles,
  transporter sparkles), or `crossover`, mixing the two.

## Copyright rule

Evoke the genres only.

- No character, ship, race or place names; no quotes, catchphrases or
  well-known lines.
- No logos, insignia, badges or emblems, and no recognisable specific
  designs: no Klingons, no saucer-and-nacelles starship, no Eye-in-a-tower,
  no famous ring or weapon.
- Coloured uniform shirts (a colour, nothing on it) and generic wizards,
  orcs, knights and dragons are fine.
- All art is original to this project. Never copy or trace existing art.

## File format

A UTF-8 `.yaml` file in this folder, named `<Chapter number>_<scene>.yaml`,
e.g. `001_wizard_spell.yaml`. The number (zero-padded to three digits, so the
files sort in Story order) is the Scene's Chapter, and must be one no other
file uses; the rest of the name is the Scene's name.

```yaml
# A wizard casts a spell.                 <- comments are welcome
theme: quest                              # quest, starship or crossover
status: pending                           # pending (default), approved or tossed
note: ""                                  # optional: why it was tossed, or any review note
delay: 0.18                               # seconds per frame (default 0.18)
palette:                                  # one letter per colour; '.' is transparent
  B: "#3b5bdb"
  Y: "#ffd43b"
sprites:                                  # each drawn once, as rows of palette letters
  wizard: |
    ..B..
    .BBB.
    BBBBB
  orb: |
    .Y.
    YYY
    .Y.
opening:                                  # frames shared by every Ending
  - &stand wizard@0,10                    # a frame: sprite@x,y placements
  - wizard@2,10
endings:                                  # one list of frames per Reward level, 0 to 4
  0:
    - wizard@4,10 orb@10,4
    - wizard@4,8 orb@14,2
  1:
    - *stand                              # YAML anchors repeat a frame
  2: [...]
  3: [...]
  4: [...]
```

- A **frame** is one line of space-separated `sprite@x,y` placements; `x,y`
  is the sprite's top-left pixel, from `0,0` at the canvas's top left.
  Placements are drawn in order, so later ones cover earlier ones, except
  where a sprite is transparent (`.`). An empty frame is `""`.
- Write each frame as its own `- ` line: inside `[...]` YAML splits on the
  comma in `x,y`.
- Overlays are cheap: a two-pixel `blink` sprite placed over a character's
  eyes, or a `cough` sprite over its mouth, saves redrawing the character.

## Adding a Scene

1. Draw it in a new `.yaml` file here, with all five Endings, named for the
   next Chapter (e.g. `002_away_team.yaml`).
2. Run `python scripts/preview_rewards.py --name <scene>` (the name without
   the Chapter number) to watch it, and `--frames` to print every frame.
3. Run `python -m pytest`. `tests/test_rewards.py` checks every bundled
   Scene parses, has all five Endings, fits the canvas, stays within the
   palette limit, and keeps to the length limits.
4. Check it against the copyright rule above.

## Reviewing

Every Scene needs the maintainer's approval. A new Scene is `pending`: it
plays in the game, but isn't approved yet. The maintainer reviews whole
Scenes, watching the opening with each Ending, and keeps it (`approved`) or
tosses it (`tossed`), with an optional note. Tossed Scenes never play: the
Story skips their Chapter. The file stays, so whoever draws a replacement can
see what didn't work. To replace it at the same place in the Story, redraw
it in the same file and set its status back to `pending` (git history keeps
the old art); a Chapter number belongs to one file only.

```bash
python scripts/preview_rewards.py --review        # play each pending Scene's Endings, then keep or toss it
python scripts/preview_rewards.py --review --all  # revisit Scenes that already have a decision
python scripts/preview_rewards.py --status        # the Chapters in Story order, their review status, and how many more are needed
```

During a review, press `0`–`4` to replay one Ending or `a` to replay them
all. The decision is written into the file's `status:` and `note:` lines,
leaving everything else as it was; commit those changes like any other.
