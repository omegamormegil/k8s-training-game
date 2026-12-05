"""Rewards: picking a Scene and Ending for a pass, and the Scene files they're
drawn from."""
import random

import pytest

from game.rewards import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    DEFAULT_DELAY,
    MAX_REWARD_SECONDS,
    REWARDS_DIR,
    Placement,
    RewardPicker,
    Scene,
    load_scenes,
    parse_scene,
    record_review,
    reward_level,
)

ENDINGS = (0, 1, 2, 3, 4)


def scene(name, status="pending"):
    return Scene(
        name=name,
        theme="quest",
        palette={"Y": "#ffd43b"},
        sprites={"dot": ["Y"]},
        opening=[(Placement("dot", 0, 0),)],
        endings={level: [(Placement("dot", level, 0),)] for level in ENDINGS},
        delay=0.2,
        status=status,
    )


# --- Picking a Reward ------------------------------------------------------


@pytest.mark.parametrize("hints, level", [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (7, 4)])
def test_hints_revealed_set_the_reward_level(hints, level):
    assert reward_level(hints) == level


@pytest.mark.parametrize("level", ENDINGS)
def test_the_reward_level_picks_the_ending(level):
    reward = RewardPicker([scene("wizard"), scene("away_team")], rng=random.Random(1)).pick(level)
    assert reward.scene.name in {"wizard", "away_team"}
    assert reward.ending == level
    assert reward.frames == [reward.scene.render(f) for f in reward.scene.opening + reward.scene.endings[level]]


def test_never_plays_the_same_scene_twice_in_a_row():
    scenes = [scene("a"), scene("b"), scene("c")]
    for seed in range(10):
        picker = RewardPicker(scenes, rng=random.Random(seed))
        names = [picker.pick(seed % 5).scene.name for _ in range(50)]
        assert all(x != y for x, y in zip(names, names[1:]))


def test_plays_every_scene():
    picker = RewardPicker([scene("a"), scene("b"), scene("c")], rng=random.Random(0))
    assert {picker.pick(2).scene.name for _ in range(50)} == {"a", "b", "c"}


def test_a_single_scene_repeats_rather_than_showing_nothing():
    picker = RewardPicker([scene("only")], rng=random.Random(0))
    assert [picker.pick(3).scene.name for _ in range(3)] == ["only"] * 3


def test_tossed_scenes_never_play():
    picker = RewardPicker([scene("kept", "approved"), scene("new"), scene("tossed", "tossed")], rng=random.Random(0))
    assert {picker.pick(0).scene.name for _ in range(30)} == {"kept", "new"}


def test_no_reward_when_every_scene_is_tossed_or_there_are_none():
    assert RewardPicker([scene("tossed", "tossed")]).pick(0) is None
    assert RewardPicker([]).pick(0) is None


# --- Scene files -----------------------------------------------------------

TINY = """\
# Two dots meet.
theme: quest
delay: 0.25
palette: { R: "#ff0000", B: "#0000ff" }
sprites:
  red: |
    RR
    R.
  blue: |
    BB
opening:
  - red@0,0
  - red@1,0
endings:
  0:
    - red@0,0 blue@0,1
  1:
    - blue@0,1 red@0,0
  2:
    - red@2,2
  3:
    - blue@3,3
  4:
    - ""
    - blue@0,0
"""

R, B, O = "#ff0000", "#0000ff", None  # O: transparent


def blank(width=40, height=24):
    return [[O] * width for _ in range(height)]


def test_parses_a_scene_file():
    s = parse_scene(TINY, name="dots", path="dots.yaml")
    assert (s.name, s.theme, s.delay, s.path) == ("dots", "quest", 0.25, "dots.yaml")
    assert (s.status, s.note) == ("pending", "")
    assert s.palette == {"R": R, "B": B}
    assert s.sprites == {"red": ["RR", "R."], "blue": ["BB"]}
    assert s.opening == [(Placement("red", 0, 0),), (Placement("red", 1, 0),)]
    assert sorted(s.endings) == list(ENDINGS)
    assert s.endings[2] == [(Placement("red", 2, 2),)]
    assert s.endings[4] == [(), (Placement("blue", 0, 0),)]


def test_a_frame_draws_its_sprites_at_their_coordinates():
    s = parse_scene(TINY, name="dots")
    expected = blank()
    expected[2][2:4] = [R, R]
    expected[3][2] = R
    assert s.render(s.endings[2][0]) == expected
    assert s.render(()) == blank()


def test_later_placements_draw_over_earlier_ones_and_transparent_pixels_dont():
    s = parse_scene(TINY, name="dots")
    # blue over red: blue covers red's second row, including its transparent pixel
    over = s.render(s.endings[0][0])
    assert over[0][:3] == [R, R, O] and over[1][:3] == [B, B, O]
    # red over blue: red's transparent pixel leaves blue showing through
    under = s.render(s.endings[1][0])
    assert under[0][:3] == [R, R, O] and under[1][:3] == [R, B, O]


def test_duration_is_the_opening_plus_the_ending():
    s = parse_scene(TINY, name="dots")
    assert s.duration(0) == pytest.approx(0.25 * 3)
    assert s.ending_duration(4) == pytest.approx(0.25 * 2)


def test_delay_and_status_have_defaults_and_a_note_is_read():
    s = parse_scene(TINY.replace("delay: 0.25\n", "status: tossed\nnote: too busy\n"), name="dots")
    assert s.delay == DEFAULT_DELAY
    assert (s.status, s.note) == ("tossed", "too busy")


@pytest.mark.parametrize(
    "old, new",
    [
        ("theme: quest", "theme: western"),  # unknown theme
        ("theme: quest", "colour: red"),  # unknown key (and no theme)
        ("delay: 0.25", "delay: soon"),  # delay not a number
        ("delay: 0.25", "status: maybe"),  # unknown review status
        ('R: "#ff0000"', 'R: "red"'),  # palette colour not #rrggbb
        ('R: "#ff0000"', 'RR: "#ff0000"'),  # palette key not one letter
        ("    R.", "    RX"),  # a sprite letter not in the palette
        ("  - red@1,0", "  - green@1,0"),  # an unknown sprite
        ("  - red@1,0", "  - red 1,0"),  # not sprite@x,y
        ("    - red@2,2", "    - red@39,2"),  # off the right edge
        ("    - red@2,2", "    - red@2,23"),  # off the bottom edge
        ("    - red@2,2", "    - red@-1,2"),  # off the left edge
        ("  3:\n    - blue@3,3\n", ""),  # an Ending missing
        ("  3:\n    - blue@3,3", "  3: []"),  # an Ending with no frames
        ("  3:\n", "  5:\n"),  # an Ending that isn't a Reward level
    ],
)
def test_rejects_malformed_scene_files(old, new):
    assert old in TINY
    with pytest.raises(ValueError):
        parse_scene(TINY.replace(old, new), name="bad")


def test_rejects_a_scene_file_that_isnt_a_mapping():
    with pytest.raises(ValueError):
        parse_scene("- just\n- a list\n", name="bad")


def test_loads_every_scene_file_in_name_order(tmp_path):
    for name in ("wizard", "away_team"):
        (tmp_path / f"{name}.yaml").write_text(TINY)
    (tmp_path / "README.md").write_text("not a Scene")
    assert [s.name for s in load_scenes(str(tmp_path))] == ["away_team", "wizard"]


def test_a_bad_scene_file_names_itself(tmp_path):
    (tmp_path / "broken.yaml").write_text(TINY.replace("theme: quest", "theme: western"))
    with pytest.raises(ValueError, match="broken.yaml"):
        load_scenes(str(tmp_path))


# --- The bundled Scenes ----------------------------------------------------

MAX_COLOURS = 12
MAX_FULL_ANSWER_ENDING_SECONDS = 2.0
BUNDLED = load_scenes(REWARDS_DIR)  # parses every bundled Scene, or fails naming the file


def test_there_is_a_scene_that_can_play():
    assert [s for s in BUNDLED if s.status != "tossed"]


@pytest.mark.parametrize("s", BUNDLED, ids=lambda s: s.name)
def test_bundled_scene_fits_the_art_guideline(s):
    assert sorted(s.endings) == list(ENDINGS)
    assert len(set(s.palette.values())) <= MAX_COLOURS
    for frame in s.opening + [f for level in ENDINGS for f in s.endings[level]]:
        for p in frame:
            rows = s.sprites[p.sprite]
            assert 0 <= p.x and p.x + max(map(len, rows)) <= CANVAS_WIDTH, f"{p.sprite} at {p.x},{p.y}"
            assert 0 <= p.y and p.y + len(rows) <= CANVAS_HEIGHT, f"{p.sprite} at {p.x},{p.y}"
    for level in ENDINGS:
        assert s.duration(level) <= MAX_REWARD_SECONDS, f"opening + Ending {level} runs {s.duration(level):.1f}s"
    assert s.ending_duration(4) <= MAX_FULL_ANSWER_ENDING_SECONDS, "the Full answer Ending is short"


# --- Half-block rendering --------------------------------------------------


def test_each_terminal_cell_shows_two_stacked_pixels():
    from game.ui import half_block_cells

    pixels = [
        [R, R, O, O],
        [B, O, B, O],
        [O, R, R, O],  # an odd last row: the missing row below is transparent
    ]
    assert half_block_cells(pixels) == [
        [("▀", f"{R} on {B}"), ("▀", R), ("▄", B), (" ", "")],
        [(" ", ""), ("▀", R), ("▀", R), (" ", "")],
    ]


def test_a_frame_renders_as_twelve_lines_of_forty_cells():
    from game.ui import half_block_cells

    cells = half_block_cells(blank())
    assert len(cells) == 12 and all(len(line) == 40 for line in cells)


# --- Review ----------------------------------------------------------------


def test_recording_a_review_changes_only_the_status_and_note(tmp_path):
    path = tmp_path / "dots.yaml"
    path.write_text(TINY)
    original = parse_scene(TINY, name="dots")

    record_review(str(path), "tossed", note='arms look odd: "too stiff"')
    tossed = parse_scene(path.read_text(), name="dots")
    assert (tossed.status, tossed.note) == ("tossed", 'arms look odd: "too stiff"')
    assert {**vars(tossed), "status": "pending", "note": ""} == vars(original)
    # Everything else, comments and layout included, is left exactly as it was.
    kept_lines = [line for line in path.read_text().splitlines() if not line.startswith(("status:", "note:"))]
    assert kept_lines == TINY.splitlines()

    record_review(str(path), "approved")  # a later decision replaces the earlier one
    kept = parse_scene(path.read_text(), name="dots")
    assert (kept.status, kept.note) == ("approved", "")
    assert path.read_text().count("status:") == 1 and "note:" not in path.read_text()


def test_recording_a_review_replaces_the_status_where_it_is(tmp_path):
    path = tmp_path / "dots.yaml"
    path.write_text(TINY.replace("delay: 0.25\n", "delay: 0.25\nstatus: pending\nnote: first look\n"))
    record_review(str(path), "approved", note="lovely")
    lines = path.read_text().splitlines()
    assert lines[2:6] == ["delay: 0.25", "status: approved", 'note: "lovely"', "palette: { R: \"#ff0000\", B: \"#0000ff\" }"]


def test_rejects_an_unknown_review_decision(tmp_path):
    path = tmp_path / "dots.yaml"
    path.write_text(TINY)
    with pytest.raises(ValueError, match="status"):
        record_review(str(path), "maybe")
    assert path.read_text() == TINY
