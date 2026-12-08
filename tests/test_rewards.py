"""Rewards: the Story's Chapter and the Ending played for a pass, and the Scene
files they're drawn from."""
import random
import shutil
from pathlib import Path

import pytest
import yaml

from game.rewards import (
    BIG,
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    CAST_DIR,
    DEFAULT_DELAY,
    ENDINGS,
    MAX_REWARD_SECONDS,
    MAX_SCENE_COLOURS,
    MODERATE,
    POOR,
    REWARDS_DIR,
    Placement,
    Reward,
    Scene,
    Story,
    chapters_needed,
    load_cast,
    load_scenes,
    parse_cast,
    parse_scene,
    record_review,
    reward_level,
)

def scene(name, status="pending"):
    return Scene(
        name=name,
        theme="quest",
        sprites={"dot": [["#ffd43b"]]},
        opening=[(Placement("dot", 0, 0),)],
        endings={ending: [(Placement("dot", x, 0),)] for x, ending in enumerate(ENDINGS)},
        delay=0.2,
        status=status,
    )


# --- The Story -------------------------------------------------------------


def chapter(n, name=None, status="pending"):
    s = scene(name or f"ch{n}", status)
    s.chapter = n
    return s


class StoryRecord:
    """An in-memory stand-in for the Story part of Progress."""

    def __init__(self, chapters=None, reached=0):
        self.chapters = dict(chapters or {})
        self.reached = reached

    def chapter(self, exercise_id):
        return self.chapters.get(exercise_id)

    def story_reached(self):
        return self.reached

    def record_chapter(self, exercise_id, number, reached=None):
        self.chapters[exercise_id] = number
        if reached is not None:
            self.reached = reached


def story(*chapters, seed=0):
    return Story(list(chapters), rng=random.Random(seed))


def test_there_are_three_endings_from_best_to_worst():
    assert ENDINGS == (BIG, MODERATE, POOR) == ("big", "moderate", "poor")


@pytest.mark.parametrize(
    "hints, ending",
    [(0, BIG), (1, MODERATE), (2, MODERATE), (3, POOR), (4, POOR), (7, POOR)],
)
def test_hints_revealed_set_the_reward_level(hints, ending):
    assert reward_level(hints) == ending


@pytest.mark.parametrize("ending", ENDINGS)
def test_the_reward_level_picks_the_ending(ending):
    reward = story(chapter(1, "wizard")).pick("ex-1", ending, StoryRecord())
    assert reward.scene.name == "wizard"
    assert reward.ending == ending
    assert reward.frames == [reward.scene.render(f) for f in reward.scene.opening + reward.scene.endings[ending]]


def test_first_completions_play_the_chapters_in_order_whichever_exercises_they_are():
    record = StoryRecord()
    s = story(chapter(1), chapter(2), chapter(3))
    assert [s.pick(ex, BIG, record).scene.chapter for ex in ("cka-9", "ckad-1", "cka-2")] == [1, 2, 3]
    assert record.chapters == {"cka-9": 1, "ckad-1": 2, "cka-2": 3}
    assert record.reached == 3


def test_chapters_play_in_number_order_whatever_order_they_were_given_in():
    record = StoryRecord()
    s = story(chapter(3), chapter(1), chapter(2))
    assert [s.pick(ex, BIG, record).scene.chapter for ex in ("a", "b", "c")] == [1, 2, 3]


def test_tossed_chapters_are_skipped():
    record = StoryRecord()
    s = story(chapter(1), chapter(2, status="tossed"), chapter(3, status="approved"))
    assert [s.pick(ex, BIG, record).scene.chapter for ex in ("a", "b")] == [1, 3]


def test_an_exercise_asking_again_gets_its_own_chapter_and_the_story_stays_put():
    record = StoryRecord()
    s = story(chapter(1), chapter(2), chapter(3))
    s.pick("a", BIG, record)
    s.pick("b", BIG, record)
    # A Reattempt of "a" replays Chapter 1, with the Ending the new Attempt earned.
    replay = s.pick("a", POOR, record)
    assert (replay.scene.chapter, replay.ending) == (1, POOR)
    assert record.reached == 2
    # ...and the next first completion carries on where the Story was.
    assert s.pick("c", BIG, record).scene.chapter == 3


def test_a_recorded_chapter_that_has_since_been_tossed_falls_back_to_one_that_plays():
    record = StoryRecord({"a": 1, "b": 2}, reached=2)
    s = story(chapter(1, status="tossed"), chapter(2), chapter(3))
    replay = s.pick("a", BIG, record)
    assert replay.scene.chapter == 2  # the only non-tossed Chapter the Story has reached
    assert record.chapters["a"] == 2  # recorded, so the next Reattempt replays it too
    assert record.reached == 2  # a Reattempt doesn't move the Story forward


def test_a_recorded_chapter_whose_file_is_gone_falls_back_too():
    record = StoryRecord({"a": 7}, reached=7)
    assert story(chapter(1), chapter(2)).pick("a", BIG, record).scene.chapter in {1, 2}


def test_past_the_last_chapter_a_random_earlier_one_plays_and_is_recorded():
    chapters = [chapter(1), chapter(2, status="tossed"), chapter(3)]
    for seed in range(10):
        record = StoryRecord({"a": 1, "b": 3}, reached=3)
        s = story(*chapters, seed=seed)
        extra = s.pick("c", BIG, record).scene.chapter
        assert extra in {1, 3}
        assert record.chapters["c"] == extra
        assert record.reached == 3
        assert s.pick("c", MODERATE, record).scene.chapter == extra  # a Reattempt replays it
    picked = {story(*chapters, seed=seed).pick("c", BIG, StoryRecord(reached=3)).scene.chapter for seed in range(20)}
    assert picked == {1, 3}


def test_a_new_chapter_drawn_after_the_story_ran_out_plays_next():
    record = StoryRecord({"a": 1, "b": 1}, reached=1)
    assert story(chapter(1), chapter(2)).pick("c", BIG, record).scene.chapter == 2
    assert record.reached == 2


def test_no_reward_when_every_chapter_is_tossed_or_there_are_none():
    record = StoryRecord()
    assert story(chapter(1, status="tossed")).pick("a", BIG, record) is None
    assert story().pick("a", BIG, record) is None
    assert record.chapters == {} and record.reached == 0


def test_counts_the_chapters_still_needed_to_cover_every_exercise():
    chapters = [chapter(1), chapter(2, status="tossed"), chapter(3, status="approved")]
    assert chapters_needed(chapters, exercises=58) == (2, 56)
    assert chapters_needed(chapters, exercises=1) == (2, 0)
    assert chapters_needed([], exercises=3) == (0, 3)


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
  big:
    - red@0,0 blue@0,1
  moderate:
    - blue@0,1 red@0,0
    - red@2,2
  poor:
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
    assert s.sprites == {"red": [[R, R], [R, O]], "blue": [[B, B]]}  # resolved to colours
    assert s.colours == {R, B}
    assert s.opening == [(Placement("red", 0, 0),), (Placement("red", 1, 0),)]
    assert list(s.endings) == list(ENDINGS)
    assert s.endings[MODERATE] == [(Placement("blue", 0, 1), Placement("red", 0, 0)), (Placement("red", 2, 2),)]
    assert s.endings[POOR] == [(), (Placement("blue", 0, 0),)]


def test_a_frame_draws_its_sprites_at_their_coordinates():
    s = parse_scene(TINY, name="dots")
    expected = blank()
    expected[2][2:4] = [R, R]
    expected[3][2] = R
    assert s.render(s.endings[MODERATE][1]) == expected
    assert s.render(()) == blank()


def test_later_placements_draw_over_earlier_ones_and_transparent_pixels_dont():
    s = parse_scene(TINY, name="dots")
    # blue over red: blue covers red's second row, including its transparent pixel
    over = s.render(s.endings[BIG][0])
    assert over[0][:3] == [R, R, O] and over[1][:3] == [B, B, O]
    # red over blue: red's transparent pixel leaves blue showing through
    under = s.render(s.endings[MODERATE][0])
    assert under[0][:3] == [R, R, O] and under[1][:3] == [R, B, O]


def test_duration_is_the_opening_plus_the_ending():
    s = parse_scene(TINY, name="dots")
    assert s.duration(BIG) == pytest.approx(0.25 * 3)
    assert s.duration(MODERATE) == pytest.approx(0.25 * 4)
    assert s.ending_duration(POOR) == pytest.approx(0.25 * 2)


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
        ("  big:\n    - red@0,0 blue@0,1\n", ""),  # an Ending missing
        ("  big:\n    - red@0,0 blue@0,1", "  big: []"),  # an Ending with no frames
        ("  poor:\n", "  awful:\n"),  # an Ending with an unknown name
        ("  poor:\n", "  Poor:\n"),  # names are lower case
        ("  moderate:\n", "  2:\n"),  # an old Reward-level key
        ("  big:\n", "  big:\n    - red@0,0\n  tiny:\n"),  # a fourth Ending
    ],
)
def test_rejects_malformed_scene_files(old, new):
    assert old in TINY
    with pytest.raises(ValueError):
        parse_scene(TINY.replace(old, new), name="bad")


OLD_FIVE_ENDINGS = TINY.split("endings:")[0] + """endings:
  0:
    - red@0,0
  1:
    - red@0,0
  2:
    - red@0,0
  3:
    - red@0,0
  4:
    - red@0,0
"""


def test_rejects_the_old_five_endings_naming_its_file_and_the_three(tmp_path):
    (tmp_path / "001_old.yaml").write_text(OLD_FIVE_ENDINGS)
    with pytest.raises(ValueError, match="001_old.yaml") as e:
        load_scenes(str(tmp_path))
    assert "big, moderate and poor" in str(e.value)


def test_rejects_a_scene_file_that_isnt_a_mapping():
    with pytest.raises(ValueError):
        parse_scene("- just\n- a list\n", name="bad")


def test_loads_every_scene_file_in_chapter_order(tmp_path):
    for filename in ("002_away_team.yaml", "010_dragon_nap.yaml", "1_wizard.yaml"):
        (tmp_path / filename).write_text(TINY)
    (tmp_path / "README.md").write_text("not a Scene")
    scenes = load_scenes(str(tmp_path))
    assert [(s.chapter, s.name) for s in scenes] == [(1, "wizard"), (2, "away_team"), (10, "dragon_nap")]


@pytest.mark.parametrize("filenames", [["wizard.yaml"], ["001_wizard.yaml", "1_away_team.yaml"], ["000_wizard.yaml"]])
def test_every_scene_file_needs_a_chapter_number_of_its_own(tmp_path, filenames):
    for filename in filenames:
        (tmp_path / filename).write_text(TINY)
    with pytest.raises(ValueError, match="Chapter"):
        load_scenes(str(tmp_path))


def test_a_bad_scene_file_names_itself(tmp_path):
    (tmp_path / "001_broken.yaml").write_text(TINY.replace("theme: quest", "theme: western"))
    with pytest.raises(ValueError, match="001_broken.yaml"):
        load_scenes(str(tmp_path))


# --- The Cast library ------------------------------------------------------

# A Cast member's palette and poses, defined once. Its `B` is green: palette
# letters are local to each file, so it never clashes with a Scene's own `B`.
ROBOT = """\
# A robot.
palette: { B: "#00ff00", K: "#111111" }
poses:
  standing: |
    BB
    BK
  wave: |
    K
"""

G, K = "#00ff00", "#111111"

MEETS_ROBOT = """\
theme: starship
palette: { B: "#0000ff" }
sprites:
  blue: |
    BB
opening:
  - robot.standing@0,0 blue@0,2
endings:
  big:
    - robot.standing@0,0 robot.wave@1,1
  moderate:
    - robot.standing@1,1
  poor:
    - blue@0,0
"""


def write_cast(tmp_path, **members):
    cast_dir = tmp_path / "cast"
    cast_dir.mkdir()
    for name, text in members.items():
        (cast_dir / f"{name}.yaml").write_text(text)
    return cast_dir


def test_parses_a_cast_file():
    robot = parse_cast(ROBOT, name="robot", path="robot.yaml")
    assert (robot.name, robot.path) == ("robot", "robot.yaml")
    assert robot.poses == {"standing": [[G, G], [G, K]], "wave": [[K]]}


def test_loads_every_cast_file_by_name(tmp_path):
    cast_dir = write_cast(tmp_path, robot=ROBOT, droid=ROBOT)
    (cast_dir / "README.md").write_text("not a Cast member")
    assert sorted(load_cast(str(cast_dir))) == ["droid", "robot"]
    assert load_cast(str(tmp_path / "nowhere")) == {}


def test_a_scene_draws_cast_poses_with_the_cast_files_own_colours(tmp_path):
    write_cast(tmp_path, robot=ROBOT)
    (tmp_path / "001_meets_robot.yaml").write_text(MEETS_ROBOT)
    (s,) = load_scenes(str(tmp_path))  # finds the Cast library in rewards/cast/
    opening = s.render(s.opening[0])
    assert opening[0][:3] == [G, G, O] and opening[1][:3] == [G, K, O]  # the robot's B is green
    assert opening[2][:3] == [B, B, O]  # the Scene's B is blue
    waving = s.render(s.endings[BIG][0])
    assert waving[1][:3] == [G, K, O]
    assert s.colours == {G, K, B}


def test_the_cast_library_folder_holds_no_scenes(tmp_path):
    write_cast(tmp_path, robot=ROBOT)
    (tmp_path / "001_dots.yaml").write_text(TINY)
    assert [s.name for s in load_scenes(str(tmp_path))] == ["dots"]


@pytest.mark.parametrize(
    "old, new, message",
    [
        ("robot.standing@1,1", "droid.standing@1,1", "no Cast member named 'droid'"),
        ("robot.standing@1,1", "robot.dance@1,1", "robot has no pose 'dance'"),
        ("robot.standing@1,1", "robot.standing@39,1", "doesn't fit"),
    ],
)
def test_a_scene_with_an_unknown_cast_member_or_pose_names_its_file(tmp_path, old, new, message):
    write_cast(tmp_path, robot=ROBOT)
    (tmp_path / "001_meets_robot.yaml").write_text(MEETS_ROBOT.replace(old, new))
    with pytest.raises(ValueError, match="001_meets_robot.yaml") as e:
        load_scenes(str(tmp_path))
    assert message in str(e.value)


@pytest.mark.parametrize(
    "old, new",
    [
        ("poses:", "sprites:"),  # unknown key (and no poses)
        ('B: "#00ff00"', 'B: "green"'),  # palette colour not #rrggbb
        ("    BK", "    BX"),  # a pose letter not in the palette
        ("  wave: |\n    K\n", "  wave: 3\n"),  # a pose that isn't a letter grid
    ],
)
def test_rejects_malformed_cast_files(old, new):
    assert old in ROBOT
    with pytest.raises(ValueError):
        parse_cast(ROBOT.replace(old, new), name="bad")


def test_a_bad_cast_file_names_itself(tmp_path):
    write_cast(tmp_path, robot=ROBOT.replace("    BK", "    BX"))
    (tmp_path / "001_dots.yaml").write_text(TINY)
    with pytest.raises(ValueError, match=r"robot\.yaml"):
        load_scenes(str(tmp_path))


def rainbow_palette(n):
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"[:n]
    return letters, "{ " + ", ".join(f'{c}: "#0000{i:02x}"' for i, c in enumerate(letters)) + " }"


def test_a_scene_may_resolve_to_about_two_dozen_colours_but_no_more():
    assert MAX_SCENE_COLOURS == 24
    for n in (MAX_SCENE_COLOURS, MAX_SCENE_COLOURS + 1):
        letters, palette = rainbow_palette(n)
        text = TINY.replace('{ R: "#ff0000", B: "#0000ff" }', palette).replace("  blue: |\n    BB\n", f"  blue: |\n    {letters}\n")
        text = text.replace("    RR\n    R.\n", "    AA\n    A.\n")
        if n <= MAX_SCENE_COLOURS:
            assert len(parse_scene(text, name="rainbow").colours) == n
        else:
            with pytest.raises(ValueError, match="colours"):
                parse_scene(text, name="rainbow")


def test_colours_count_the_cast_poses_a_scene_uses_not_the_whole_cast(tmp_path):
    letters, palette = rainbow_palette(MAX_SCENE_COLOURS)
    robot = ROBOT.replace('{ B: "#00ff00", K: "#111111" }', palette) + f"  rainbow: |\n    {letters}\n"
    write_cast(tmp_path, robot=robot)
    (tmp_path / "001_meets_robot.yaml").write_text(MEETS_ROBOT)
    (s,) = load_scenes(str(tmp_path))  # robot.rainbow is never placed, so it doesn't count
    assert len(s.colours) == 3


# --- The bundled Scenes ----------------------------------------------------

MAX_POOR_OUTCOME_SECONDS = 2.0
BUNDLED = load_scenes(REWARDS_DIR)  # parses every bundled Scene, or fails naming the file


def test_there_is_a_scene_that_can_play():
    assert [s for s in BUNDLED if s.status != "tossed"]


def test_the_wizard_scene_is_chapter_one():
    assert (BUNDLED[0].chapter, BUNDLED[0].name) == (1, "wizard_spell")


@pytest.mark.parametrize("s", BUNDLED, ids=lambda s: s.name)
def test_bundled_scene_fits_the_art_guideline(s):
    assert list(s.endings) == list(ENDINGS)
    assert len(s.colours) <= MAX_SCENE_COLOURS
    for frame in s.opening + [f for ending in ENDINGS for f in s.endings[ending]]:
        for p in frame:
            rows = s.sprites[p.sprite]
            assert 0 <= p.x and p.x + max(map(len, rows)) <= CANVAS_WIDTH, f"{p.sprite} at {p.x},{p.y}"
            assert 0 <= p.y and p.y + len(rows) <= CANVAS_HEIGHT, f"{p.sprite} at {p.x},{p.y}"
    for ending in ENDINGS:
        assert s.duration(ending) <= MAX_REWARD_SECONDS, f"opening + the {ending} Ending runs {s.duration(ending):.1f}s"
    assert s.ending_duration(POOR) <= MAX_POOR_OUTCOME_SECONDS, "the Poor outcome is short"


BUNDLED_CAST = load_cast(CAST_DIR)  # parses every Cast file, or fails naming the file


def test_the_wizard_is_in_the_cast_library():
    assert {"standing", "blink", "staff_low", "staff_high", "cough", "scroll", "shrug_left"} <= set(
        BUNDLED_CAST["wizard"].poses
    )


@pytest.mark.parametrize("member", BUNDLED_CAST.values(), ids=lambda m: m.name)
def test_bundled_cast_poses_fit_the_canvas(member):
    for pose, rows in member.poses.items():
        width, height = max(map(len, rows)), len(rows)
        assert width <= CANVAS_WIDTH and height <= CANVAS_HEIGHT, f"{member.name}.{pose} is {width}x{height}"
        assert any(colour for row in rows for colour in row), f"{member.name}.{pose} is blank"


# Chapter 1 as it was before the Wizard joined the Cast library, in the old
# format: five Endings, one per hint count 0-4.
BEFORE_CAST = Path(__file__).parent / "fixtures" / "001_wizard_spell_before_cast.yaml"
CONVERTED_FROM = {BIG: 0, MODERATE: 2, POOR: 4}  # the old Ending each of the three was converted from


def three_endings_from_five(text):
    """An old five-Ending Scene file's YAML, keeping its Endings 0, 2 and 4
    as the three Endings and dropping Endings 1 and 3."""
    data = yaml.safe_load(text)
    data["endings"] = {ending: data["endings"][old] for ending, old in CONVERTED_FROM.items()}
    return yaml.safe_dump(data)


@pytest.mark.parametrize("ending", ENDINGS)
def test_chapter_one_renders_exactly_as_before_the_wizard_joined_the_cast(ending):
    before = parse_scene(three_endings_from_five(BEFORE_CAST.read_text(encoding="utf-8")), name="wizard_spell")
    after = next(s for s in BUNDLED if s.chapter == 1)
    assert any("." in name for name in after.sprites), "Chapter 1 places the wizard from the Cast library"
    assert after.delay == before.delay
    assert Reward(after, ending).frames == Reward(before, ending).frames  # the opening, then this Ending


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


def test_recording_a_review_of_a_bundled_chapter_changes_only_the_status_and_note(tmp_path):
    original = BUNDLED[0]
    path = tmp_path / "001_wizard_spell.yaml"
    shutil.copy(original.path, path)
    record_review(str(path), "tossed", note="needs a bigger finish")
    reviewed = parse_scene(path.read_text(encoding="utf-8"), name="wizard_spell", cast=BUNDLED_CAST)
    assert (reviewed.status, reviewed.note) == ("tossed", "needs a bigger finish")
    assert (reviewed.opening, reviewed.endings, reviewed.sprites) == (original.opening, original.endings, original.sprites)
    unchanged = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith(("status:", "note:"))]
    before = Path(original.path).read_text(encoding="utf-8").splitlines()
    assert unchanged == [line for line in before if not line.startswith(("status:", "note:"))]


def test_rejects_an_unknown_review_decision(tmp_path):
    path = tmp_path / "dots.yaml"
    path.write_text(TINY)
    with pytest.raises(ValueError, match="status"):
        record_review(str(path), "maybe")
    assert path.read_text() == TINY
