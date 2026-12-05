# Rewards: content guideline

A Reward is the short ASCII-art animation played when the learner passes an
Exercise (see `GLOSSARY.md`). Each one is a plain text file in this folder;
adding one needs no code change.

## Where they live

One folder per Reward level, named after its number. The level is set by the
highest Hint level revealed in the Attempt that passed:

| Folder | Reward level | Feel |
|--------|--------------|------|
| `0_mastered/` | no hints (Mastered) | the most elaborate: a little scene, ~7-9 frames, up to 12 lines |
| `1_hint/` | Concept revealed | a small piece, ~5-6 frames, ~4-6 lines |
| `2_hints/` | Discovery nudge revealed | a tiny piece, ~4 frames, 2-3 lines |
| `3_hints/` | Partial answer revealed | a flicker: ~3 frames, 2 lines |
| `4_full_answer/` | Full answer revealed | very subtle: a single static line |

The game picks at random from the level's folder, mixing both themes, and
never plays the same animation twice in a row. Every level needs at least two
animations, at least one per theme. Players can turn Rewards off with
`--no-animations`, and any key skips one.

## Art style

- **Small and cute, not ASCII movies.** Every frame fits in 12 lines × 40
  columns. "More elaborate" at a higher Reward level means a little bigger
  or a few more frames, not a bigger scene.
- **A handful of frames**, and the whole animation runs at most 5 seconds
  (frames × `delay`). The last frame stays on screen afterwards, so make it a
  pleasant resting pose.
- **Mostly black and white.** At most two accent colours per animation, where
  they add charm: a glowing ring, a sparkle, a plain coloured shirt on a
  crew member. Never a colour scheme or gradient.
- **No background or full-screen effects**: no background colours, star
  fields, borders or screen fills. Plain ASCII characters only.
- **Two themes**, both original and gentle: `quest` (fantasy quest: wizards,
  halflings, hills, lanterns, glowing rings) and `starship` (starships,
  shuttles, streaks of light, transporter sparkles, consoles, crew).

## Copyright rule

Evoke the genres only.

- No character, ship, race or place names; no quotes, catchphrases or
  well-known lines.
- No logos, insignia, badges or emblems, and no recognisable specific designs
  (no famous ship silhouettes, no famous rings or weapons). Crew may wear
  plain coloured shirts: a colour, nothing on it.
- All art is original to this project. Never copy or adapt art from ASCII-art
  archives or elsewhere.

## File format

A UTF-8 `.txt` file: a short header, then frames, each starting with a
`=== frame ===` line.

```
# A halfling waves hello.           <- comments start with #
theme: quest                        <- required: quest or starship
delay: 0.4                          <- optional: seconds per frame (default 0.3)
status: pending                     <- optional: pending (default), approved or tossed
note: too busy                      <- optional: why it was tossed, or any review note

=== frame ===
   o
  /|\
  / \
=== frame ===
   o/
  /|
  / \
```

- Leading spaces and blank lines at the top of a frame are kept; blank lines
  at the end of a frame are dropped.
- Colour uses [rich markup](https://rich.readthedocs.io/en/stable/markup.html):
  `[yellow]*[/yellow]`. Use only colour names plus `bold`/`dim`/`italic`.
- Watch out for square brackets: `[` followed by a letter, `#`, `/` or `@`
  reads as markup, so write `\[` to show a literal one. A backslash right
  before a colour tag must be doubled (`[red]/|\\[/red]` shows `/|\`).
- The file name (without `.txt`) is the animation's name.

## Adding a Reward

1. Draw it in a new `.txt` file in the right level's folder.
2. Run `python -m pytest`. `tests/test_rewards.py` checks every bundled file
   parses, fits 12 × 40, stays under 5 seconds, uses at most two colours and no
   background, that each level has both themes, and that Rewards get more
   elaborate as fewer hints were revealed.
3. Check it against the copyright rule above.

## Reviewing

Every animation needs the maintainer's approval. New art is `pending`: it
plays in the game, but isn't approved yet. The maintainer keeps it
(`approved`) or tosses it (`tossed`, with an optional note saying why).
Tossed art never plays. The file stays, so whoever draws a replacement can see
what didn't work.

```bash
python scripts/preview_rewards.py --review        # play each pending animation, then keep or toss it
python scripts/preview_rewards.py --review --all  # revisit animations that already have a decision
python scripts/preview_rewards.py --status        # every animation's status, plus levels that need a replacement
```

The review writes the decision into the file's `status:` and `note:` lines.
Commit those changes like any other. A level should keep at least two
animations that aren't tossed, across both themes. `--status` flags any level
that falls short, and the tests fail only if a level has nothing left to play.

## Previewing

`python scripts/preview_rewards.py` plays every animation in turn. Add
`--frames` to print every frame instead, or `--level N` / `--name <file name>`
to narrow it down.
