"""Rewards: picking a Reward for a pass, and the art files they're made of."""
import random

import pytest
from rich.color import Color
from rich.text import Text

from game.rewards import (
    DEFAULT_DELAY,
    MAX_REWARD_SECONDS,
    REWARDS_DIR,
    Animation,
    RewardPicker,
    load_rewards,
    parse_animation,
    record_review,
    reward_level,
)


def anim(name, theme="quest"):
    return Animation(name=name, theme=theme, frames=["*"], delay=0.3)


# --- Reward selection -------------------------------------------------------


@pytest.mark.parametrize("hints, level", [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (7, 4)])
def test_hints_revealed_set_the_reward_level(hints, level):
    assert reward_level(hints) == level


def test_picks_from_the_pool_for_the_reward_level():
    pools = {0: [anim("wizard"), anim("starship")], 4: [anim("lantern")]}
    picker = RewardPicker(pools, rng=random.Random(1))
    assert picker.pick(4).name == "lantern"
    for _ in range(20):
        assert picker.pick(0).name in {"wizard", "starship"}


def test_never_plays_the_same_animation_twice_in_a_row():
    pools = {1: [anim("a"), anim("b"), anim("c")]}
    for seed in range(10):
        picker = RewardPicker(pools, rng=random.Random(seed))
        names = [picker.pick(1).name for _ in range(50)]
        assert all(x != y for x, y in zip(names, names[1:]))


def test_uses_every_animation_in_a_pool():
    pools = {2: [anim("a"), anim("b"), anim("c")]}
    picker = RewardPicker(pools, rng=random.Random(0))
    assert {picker.pick(2).name for _ in range(50)} == {"a", "b", "c"}


def test_a_pool_of_one_repeats_rather_than_showing_nothing():
    picker = RewardPicker({3: [anim("only")]}, rng=random.Random(0))
    assert [picker.pick(3).name for _ in range(3)] == ["only"] * 3


def test_an_empty_pool_has_no_reward():
    assert RewardPicker({}, rng=random.Random(0)).pick(2) is None


# --- Art files --------------------------------------------------------------

WAVE = """\
# A halfling waves.
theme: quest
delay: 0.5

=== frame ===
  o
 /|\\
=== frame ===
  o/
 /|

=== frame ===

 \\o/
"""


def test_parses_an_art_file_into_frames():
    a = parse_animation(WAVE, name="wave")
    assert a.name == "wave"
    assert a.theme == "quest"
    assert a.delay == 0.5
    # Trailing blank lines are dropped; leading ones and indentation are kept.
    assert a.frames == ["  o\n /|\\", "  o/\n /|", "\n \\o/"]


def test_frame_delay_defaults_when_not_given():
    a = parse_animation("theme: starship\n=== frame ===\n<=>\n", name="ship")
    assert a.delay == DEFAULT_DELAY
    assert a.frames == ["<=>"]


@pytest.mark.parametrize(
    "text",
    [
        "theme: quest\n",  # no frames
        "=== frame ===\n*\n",  # no theme
        "theme: western\n=== frame ===\n*\n",  # unknown theme
        "theme: quest\ncolour: red\n=== frame ===\n*\n",  # unknown header key
        "theme: quest\ndelay: soon\n=== frame ===\n*\n",  # delay not a number
        "theme: quest\n=== frame ===\n\n\n",  # an empty frame
    ],
)
def test_rejects_malformed_art_files(text):
    with pytest.raises(ValueError):
        parse_animation(text, name="bad")


# --- Review status ----------------------------------------------------------


def test_an_unreviewed_animation_is_pending():
    a = parse_animation("theme: quest\n=== frame ===\n*\n", name="new")
    assert a.status == "pending"
    assert a.note == ""


def test_parses_review_status_and_note():
    a = parse_animation("theme: quest\nstatus: tossed\nnote: too busy\n=== frame ===\n*\n", name="busy")
    assert a.status == "tossed"
    assert a.note == "too busy"


def test_tossed_animations_never_play():
    kept, tossed = anim("kept"), anim("tossed")
    tossed.status = "tossed"
    picker = RewardPicker({0: [kept, tossed]}, rng=random.Random(0))
    assert {picker.pick(0).name for _ in range(20)} == {"kept"}


def test_a_level_with_only_tossed_animations_has_no_reward():
    tossed = anim("tossed")
    tossed.status = "tossed"
    assert RewardPicker({0: [tossed]}).pick(0) is None


def test_recording_a_review_updates_the_file_and_keeps_the_frames(tmp_path):
    path = tmp_path / "wave.txt"
    path.write_text(WAVE)
    record_review(str(path), "tossed", note="arms look odd")
    tossed = parse_animation(path.read_text(), name="wave")
    assert (tossed.status, tossed.note) == ("tossed", "arms look odd")
    assert tossed.frames == parse_animation(WAVE, name="wave").frames

    record_review(str(path), "approved")  # a later decision replaces the earlier one
    kept = parse_animation(path.read_text(), name="wave")
    assert (kept.status, kept.note) == ("approved", "")
    assert path.read_text().count("status:") == 1


def test_rejects_an_unknown_review_status():
    with pytest.raises(ValueError, match="status"):
        parse_animation("theme: quest\nstatus: maybe\n=== frame ===\n*\n", name="bad")


def test_loads_one_pool_per_reward_level_folder(tmp_path):
    for folder, files in {"0_mastered": ["a", "b"], "4_full_answer": ["c"]}.items():
        (tmp_path / folder).mkdir()
        for f in files:
            (tmp_path / folder / f"{f}.txt").write_text("theme: quest\n=== frame ===\n*\n")
    (tmp_path / "README.md").write_text("not art")
    (tmp_path / "0_mastered" / "notes.md").write_text("not art either")

    pools = load_rewards(str(tmp_path))
    assert {lv: [a.name for a in pool] for lv, pool in pools.items()} == {0: ["a", "b"], 4: ["c"]}


MAX_LINES, MAX_COLUMNS, MAX_COLOURS = 12, 40, 2
TEXT_ATTRIBUTES = {"bold", "dim", "italic"}


def bundled():
    """The bundled art that can play: everything except tossed animations."""
    return {level: [a for a in pool if a.status != "tossed"] for level, pool in load_rewards(REWARDS_DIR).items()}


def all_bundled():
    return [a for pool in bundled().values() for a in pool]


def test_every_reward_level_has_an_animation_that_can_play():
    # Tossing art can leave a level short of the two-per-level target until a
    # replacement is drawn (the review script reports that); it must never
    # leave a level with nothing to play.
    pools = bundled()
    assert sorted(pools) == [0, 1, 2, 3, 4]
    for level, pool in pools.items():
        assert pool, f"Reward level {level} has no animation that isn't tossed"


@pytest.mark.parametrize("animation", all_bundled(), ids=lambda a: a.name)
def test_bundled_animation_fits_the_art_guideline(animation):
    colours = set()
    assert animation.duration <= MAX_REWARD_SECONDS
    for frame in animation.frames:
        text = Text.from_markup(frame)  # raises on broken markup
        assert text.plain.isascii(), "art is plain ASCII"
        lines = text.plain.split("\n")
        assert len(lines) <= MAX_LINES
        assert max(len(line) for line in lines) <= MAX_COLUMNS
        for span in text.spans:
            # Only colours and bold/dim/italic: this catches background
            # colours ("on red") and stray tags in the art, like [o].
            for word in str(span.style).split():
                if word not in TEXT_ATTRIBUTES:
                    colours.add(Color.parse(word).name)
    assert len(colours) <= MAX_COLOURS, f"at most {MAX_COLOURS} accent colours, got {sorted(colours)}"


def test_rewards_get_more_elaborate_with_fewer_hints():
    def size(a):  # frames x the tallest frame's height
        return len(a.frames) * max(f.count("\n") + 1 for f in a.frames)

    means = [sum(map(size, pool)) / len(pool) for _, pool in sorted(bundled().items())]
    assert means == sorted(means, reverse=True) and len(set(means)) == len(means)
    assert all(len(a.frames) == 1 and "\n" not in a.frames[0] for a in bundled()[4]), (
        "Full answer Rewards are a single static line"
    )


def test_a_bad_art_file_names_itself(tmp_path):
    (tmp_path / "2_hints").mkdir()
    (tmp_path / "2_hints" / "broken.txt").write_text("no frames here\n")
    with pytest.raises(ValueError, match="broken.txt"):
        load_rewards(str(tmp_path))
