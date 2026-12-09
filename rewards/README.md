# Rewards: pixel-art guideline

A Reward is the pixel-art Scene played when the learner passes an Exercise,
shown with the Ending their Reward level earned (see `GLOSSARY.md`). Each
Scene is one YAML file in this folder; adding one needs no code change.

The same guideline covers every other pixel-art Scene in the game, the
Launch teasers and the Milestone celebrations, which come in Pools (see
"Pools" at the end).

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
can build on the ones before it. `rewards/STORY.md` lists the Cast and plans
every Chapter; each Cast member is drawn once, in the Cast library (see
below), so it looks the same in every Chapter.

## How a Reward plays

When an Exercise passes, the game plays its Chapter's **opening**, then the
**Ending** the learner's Reward level earned. Every Scene in the Story has three:

| Hints revealed | Ending | Key in the file | What it looks like |
|----------------|--------|-----------------|--------------------|
| none (Mastered) | **Big success** | `big` | triumphant: the big finish |
| 1–2 | **Moderate success** | `moderate` | it works, but only just: smaller, a wobble on the way |
| 3–4 (up to the Full answer) | **Poor outcome** | `poor` | small and comic: a shrug, a puff of smoke, a stranded red shirt |

The three Endings must be **clearly different**, from triumphant to comic: a
learner should be able to tell at a glance which one they earned. Gentle
humour is welcome in the Moderate success and the Poor outcome; never mock
the learner.

Any key skips to the last frame, which stays on screen, so make it a pleasant
resting pose. Players can turn Rewards off with `--no-animations`.

## Pixel art

- **Canvas: 40 × 24 pixels.** Each terminal cell shows two stacked pixels
  (half-block characters), so a Scene takes 12 lines × 40 columns. Every
  sprite placement must fit inside the canvas.
- **Colours: at most 24 per Scene**, counting the colours of every Cast pose
  it places as well as its own sprites, so a Scene can bring several
  characters together. Fewer is better.
- **Transparent background.** No sky, ground, star field, border or
  full-screen fill: the Scene sits on the learner's own terminal background,
  light or dark. Leave everything that isn't a character or effect as `.`.
- **Movement, not poses.** Characters should enter, walk, jump, chase, wave.
  A sprite moves by changing its coordinates from frame to frame.
- **Story first, effects second.** Each Ending shows a character *doing
  something*, and how well they do it is the outcome. The pattern: the Big
  success does the thing expertly (swings a spear in a flowing combo), the
  Moderate success does it once, plainly (one clean swing), and the Poor
  outcome tries and fails (swings and drops it). A few sparks or fireworks
  can accent an action, but never replace it.
- **No hearts,** unless the Scene is deliberately about a love interest
  (allowed, but not needed).
- **Length:** the Big success is clearly the longest Ending: it runs 1 to
  2 seconds longer than the longer of the Moderate success and the Poor
  outcome (Ending frames only, not the opening). The opening plus the Big
  success runs at most 7.5 seconds; the Poor outcome alone at most about 2
  seconds. Duration is frames × `delay`. The preview tool warns when a
  Scene's Big success isn't 1 to 2 seconds longer.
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
caption: "Restarts: 3"                    # optional: one line under every Ending (see below)
palette:                                  # one letter per colour; '.' is transparent
  Y: "#ffd43b"
  C: "#66d9e8"
sprites:                                  # this Scene's own props and effects, as rows of palette letters
  orb: |
    .Y.
    YCY
    .Y.
opening:                                  # frames shared by every Ending
  - &stand wizard.standing@0,2            # a frame: sprite@x,y placements; wizard.standing is a Cast pose
  - wizard.standing@2,2
endings:                                  # exactly three, each a list of frames
  big:                                    # the Big success (no hints)
    - wizard.standing@4,2 orb@24,4
    - wizard.standing@4,0 orb@28,2
  moderate:                               # the Moderate success (1-2 hints)
    - *stand                              # YAML anchors repeat a frame
  poor: [...]                             # the Poor outcome (3-4 hints)
```

- A **frame** is one line of space-separated `sprite@x,y` placements; `x,y`
  is the sprite's top-left pixel, from `0,0` at the canvas's top left.
  Placements are drawn in order, so later ones cover earlier ones, except
  where a sprite is transparent (`.`). An empty frame is `""`.
- A placement names one of the Scene's own `sprites`, or a Cast member's
  pose as `<member>.<pose>`, e.g. `wizard.staff_high`. Never redraw a Cast
  member in a Scene file. A Scene drawn only from Cast poses can leave out
  `palette` and `sprites`.
- Palette letters belong to their own file: the Scene's `B` and a Cast
  file's `B` can be different colours. Every sprite is turned into real
  colours as it loads, so letters never clash.
- Write each frame as its own `- ` line: inside `[...]` YAML splits on the
  comma in `x,y`.
- A **caption** is one line of text shown, dim and centred, under the Scene
  for the whole Reward. Scenes are wordless, so captions are only for what
  the art alone can't make clear, such as a gremlin that is a crash-looping
  Pod (`"Restarts: 3"`); keep them rare and short. `caption:` is either one
  line for every Ending, or one per Ending, and an Ending left out shows
  none. Each is at most 40 characters (the canvas's width); quote it if it
  has a `:`.

  ```yaml
  caption:
    big: "Restarts: 0"
    poor: "Restarts: 99"
  ```
- Overlays are cheap: a two-pixel `blink` pose placed over a character's
  eyes, or a `cough` pose over its mouth, saves redrawing the character.

## The Cast library

Each Cast member (the Story's recurring characters, listed in
`rewards/STORY.md`) is drawn once, in `rewards/cast/<member>.yaml`, and
every Scene it appears in places its poses by name. **A character joins the
Cast library in the Chapter where it first appears, and every later Chapter
reuses it** rather than drawing its own copy. One-off things (props, spell
effects, a passing drone) stay in the Scene file's own `sprites`.

```yaml
# The Wizard: blue robe, pointy hat with a gold star, white beard, staff.
palette:                                  # this file's own letters; '.' is transparent
  B: "#3b5bdb"
  K: "#1a1a1a"
poses:                                    # the member's sprites, each as rows of palette letters
  standing: |                             # placed as wizard.standing@x,y
    ..B..
    .BKB.
    BBBBB
  blink: |                                # an overlay, placed over the eyes
    B.B
```

Groups: a character the Story treats on its own gets its own file, even
inside a group. The Crew are `captain.yaml`, `science_officer.yaml` and
`red_shirt.yaml`, drawn on one shared body so their poses line up. A group
that only ever acts together and whose members aren't singled out, like the
Orc Trio, is one file (`orc_trio.yaml`) whose pose names start with the
member they draw (`big_standing`, `small_fallen`).

The file name, without `.yaml`, is the member's name (letters, digits and
`_`). Poses are full figures or overlays drawn over one (a blink, a shrug, a
held staff); give them names that say what they are. Every pose must fit the
canvas.

To add a Cast member:

1. Check `rewards/STORY.md`: use the name and look it gives the character,
   and add it there first if it's new.
2. Draw it in `rewards/cast/<member>.yaml` with the poses its first Chapter
   needs. Later Chapters add the poses they need to the same file; never
   change an existing pose's look, because earlier Chapters use it too.
3. Run `python scripts/preview_rewards.py --cast <member>` to print every
   pose.

A Scene that places an unknown Cast member or pose doesn't load: the error
names the Scene file.

## Adding a Scene

1. Draw it in a new `.yaml` file here, with all three Endings, named for the
   next Chapter (e.g. `002_away_team.yaml`). Place Cast members from the
   Cast library; if a character appears for the first time, add it to the
   library first (see above).
2. Run `python scripts/preview_rewards.py --name <scene>` (the name without
   the Chapter number) to watch it, and `--frames` to print every frame.
3. Run `python -m pytest`. `tests/test_rewards.py` checks every bundled
   Scene and Cast file parses, every Scene in the Story has all three Endings, fits the
   canvas, stays within the colour limit, and keeps to the length limits,
   and every Cast pose fits the canvas.
4. Check it against the copyright rule above.
5. Look at it once (see "Checking the art" below).

## Checking the art

The tests check a Scene's structure, not whether it looks right, so whoever
draws it looks at it once before handing it over. Keep this cheap: images are
expensive to look at, and the maintainer's review is the final judge.

- **One Chapter at a time.** Draw and check one Chapter per session, so old
  images don't pile up.
- **Key frames only.** Render one small contact sheet of the opening's first
  and last frames plus the last frame of each of the three Endings (5
  frames), not every frame.
- **One round of fixes.** Look for the obvious problems: a character that
  doesn't read as itself, an overlay (eyes, blink, held item) out of place,
  something clipped at the edge, or Endings that aren't clearly different
  from one another. Fix what you find, re-render once to confirm, and stop.
  Smaller polish is left to the maintainer's review.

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

The preview plays and prints a Scene's Endings worst to best: the Poor
outcome, the Moderate success, then the Big success. During a review, press
`p`, `m` or `b` to replay the Poor outcome, the Moderate success or the Big
success, or `a` to replay all three. Outside a
review, `--ending big` (or `moderate`, `poor`) narrows playing or `--frames`
to one Ending. The decision is written into the file's `status:` and `note:` lines,
leaving everything else as it was; commit those changes like any other.

## Pools

Scenes outside the Story come in **Pools**: a folder of Scenes that plays
one at random each time (see `docs/adr/0002-scenes-outside-the-story-come-in-pools.md`).
Any key skips one, and `--no-animations` turns them all off.

| Pool | Folder | Plays when | Length |
|------|--------|------------|--------|
| `teasers` | `rewards/teasers/` | the game starts (a **Launch teaser**) | about 2 seconds: 1.5 to 2.5, cut off after 2.5 |
| `celebrations` | `rewards/celebrations/` | a pass masters the last Exercise of a Competency (a **Competency celebration**) | 3 to 5 seconds, cut off after 5 |
| `finales` | `rewards/finales/` | a pass masters the last Exercise of a Track (the **Track finale**) | 5 to 8 seconds, cut off after 8 |

The Milestone celebrations play after the Exercise's own Reward, so the
Reward still answers "how did I do on this one?" and the celebration comes
last, as the bigger moment. When one pass masters both a Competency and its
Track, only the Track finale plays (or, if every finale is tossed, a
Competency celebration). Mastering a Domain gets a one-line
message, not a Scene, and each Competency, Domain and Track mastered gets a
line too, even with `--no-animations`.

A Milestone celebration is "bigger" only in having more frames: a
Competency celebration is about as long as a Reward, and the Track finale,
the biggest piece in the game, a little longer, with a few beats. It's
still small, cute and story first: characters *do* something (plant a flag,
high-five, hand over a trophy), with effects only as accents, and never a
cinematic scene or a background.

A Pool Scene follows everything above (canvas, colours, transparent
background, movement, story first, themes, the copyright rule and the Cast
library) with two differences:

- **No Endings and no Chapter.** It has a `frames:` list instead of
  `opening:` and `endings:`, and its file is named for the Scene alone, e.g.
  `rewards/teasers/quest_begins.yaml` is the teaser `quest_begins`.
- **Length:** its Pool's, in the table above.

```yaml
# The Halfling hurries up to the Wizard, who raises his staff.
theme: quest
status: pending
delay: 0.15
frames:
  - wizard.standing@18,2 halfling.step_a@0,7
  - wizard.standing@18,2 halfling.step_b@2,7
```

A new one starts `pending` and plays; tossed ones never play. Check it with
one contact sheet as in "Checking the art": a Pool Scene has no Endings, so
use its first and last frames and two from the action in between. Review
and preview it with the same tool, adding `--pool`:

```bash
python scripts/preview_rewards.py --pool teasers            # play each teaser
python scripts/preview_rewards.py --pool teasers --review   # play each pending teaser, then keep or toss it
python scripts/preview_rewards.py --pool teasers --status   # every teaser and its review status
python scripts/preview_rewards.py --pool celebrations --review   # the same for the Competency celebrations
python scripts/preview_rewards.py --pool finales --review        # and the Track finales
```

A new Pool is a folder here and one entry in `POOLS` in `game/rewards.py`
(its folder and length limits).

During a review, `a` plays it again.
