"""Launch teasers: a Pool of Scenes without Endings, one played at random when
the game starts. They're drawn, reviewed and played with the same Scene
format, Cast library, review tool and renderer as the Story's Chapters."""
import os
import random
import subprocess
import sys

import pytest

from game import cli
from game import ui
from game.rewards import (
    MAX_SCENE_COLOURS,
    MAX_TEASER_SECONDS,
    POOLS,
    TEASERS_DIR,
    Pool,
    PoolKind,
    PoolScene,
    load_pool,
    parse_pool_scene,
    parse_scene,
    record_review,
)
from tests.test_rewards import ROBOT, R, B, blank, write_cast

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WAVE = """\
# A red dot waves at a blue one.
theme: quest
delay: 0.5
palette: { R: "#ff0000", B: "#0000ff" }
sprites:
  red: |
    RR
  blue: |
    B
frames:
  - red@0,0
  - red@1,0 blue@0,1
  - ""
"""


def pool_scene(name, status="pending"):
    return parse_pool_scene(WAVE.replace("theme: quest", f"theme: quest\nstatus: {status}"), name=name)


# --- Pool Scene files ------------------------------------------------------


def test_a_pool_scene_has_just_frames():
    s = parse_pool_scene(WAVE, name="wave", path="wave.yaml")
    assert isinstance(s, PoolScene)
    assert (s.name, s.theme, s.delay, s.path, s.status, s.note) == ("wave", "quest", 0.5, "wave.yaml", "pending", "")
    assert not hasattr(s, "endings") and not hasattr(s, "chapter")
    assert len(s.frames) == 3  # all a Pool Scene has: it plays them in order
    assert s.duration == pytest.approx(1.5)
    assert s.colours == {R, B}
    expected = blank()
    expected[0][1:3] = [R, R]
    expected[1][0] = B
    assert s.rendered()[1] == expected
    assert s.rendered() == [s.render(f) for f in s.frames]


@pytest.mark.parametrize(
    "old, new",
    [
        ("frames:", "opening:"),  # a Pool Scene's frames are `frames`
        ("frames:\n", "endings: {}\nframes:\n"),  # and it has no Endings
        ("  - red@0,0", "  - red@39,0"),  # off the canvas
        ("theme: quest", "theme: western"),  # the Story's rules still hold
    ],
)
def test_rejects_malformed_pool_scenes(old, new):
    assert old in WAVE
    with pytest.raises(ValueError):
        parse_pool_scene(WAVE.replace(old, new), name="bad")


def test_a_pool_scene_needs_a_frame():
    with pytest.raises(ValueError, match="A Pool Scene needs at least one frame"):
        parse_pool_scene(WAVE.replace('  - red@0,0\n  - red@1,0 blue@0,1\n  - ""\n', " []\n"), name="bad")


def test_a_story_scene_still_needs_its_three_endings_not_frames():
    with pytest.raises(ValueError, match="frames"):
        parse_scene(WAVE, name="bad")


def test_loads_every_scene_in_a_pool_folder_by_name_with_the_cast(tmp_path):
    write_cast(tmp_path, robot=ROBOT)
    pool_dir = tmp_path / "teasers"
    pool_dir.mkdir()
    (pool_dir / "wave.yaml").write_text(WAVE)
    (pool_dir / "robot_waves.yaml").write_text(WAVE.replace("  - red@0,0", "  - robot.standing@0,0"))
    (pool_dir / "README.md").write_text("not a Scene")
    scenes = load_pool(str(pool_dir), cast_dir=str(tmp_path / "cast"))
    assert [s.name for s in scenes] == ["robot_waves", "wave"]
    assert scenes[0].render(scenes[0].frames[0])[1][:2] == ["#00ff00", "#111111"]  # the robot's own colours
    assert load_pool(str(tmp_path / "nowhere")) == []


@pytest.mark.parametrize("filename, text", [("wave.yaml", WAVE.replace("theme: quest", "theme: western")), ("a-b.yaml", WAVE)])
def test_a_bad_pool_scene_file_names_itself(tmp_path, filename, text):
    (tmp_path / filename).write_text(text)
    with pytest.raises(ValueError, match=filename):
        load_pool(str(tmp_path))


def test_a_review_decision_is_recorded_in_a_pool_scene_file(tmp_path):
    path = tmp_path / "wave.yaml"
    path.write_text(WAVE)
    record_review(str(path), "tossed", note="too slow")
    (s,) = load_pool(str(tmp_path))
    assert (s.status, s.note) == ("tossed", "too slow")


# --- Picking from a Pool ---------------------------------------------------


def test_a_pool_picks_any_scene_that_isnt_tossed_at_random():
    scenes = [pool_scene("a"), pool_scene("b", "approved"), pool_scene("c", "tossed")]
    picked = {Pool(scenes, rng=random.Random(seed)).pick().name for seed in range(30)}
    assert picked == {"a", "b"}


def test_a_pool_with_nothing_that_plays_picks_nothing():
    assert Pool([pool_scene("a", "tossed")]).pick() is None
    assert Pool([]).pick() is None


def test_the_launch_teasers_are_a_pool():
    assert POOLS["teasers"].folder == TEASERS_DIR
    assert POOLS["teasers"].max_seconds == MAX_TEASER_SECONDS


# --- The bundled Launch teasers --------------------------------------------

TEASERS = load_pool(TEASERS_DIR)  # parses every bundled teaser, or fails naming the file


def test_at_least_two_teasers_can_play():
    assert len([s for s in TEASERS if s.status != "tossed"]) >= 2


@pytest.mark.parametrize("s", TEASERS, ids=lambda s: s.name)
def test_bundled_teaser_runs_about_two_seconds_within_the_guideline(s):
    assert 1.5 <= s.duration <= MAX_TEASER_SECONDS, f"runs {s.duration:.2f}s"
    assert len(s.colours) <= MAX_SCENE_COLOURS
    assert any("." in name for name in s.sprites), "a teaser places the Cast"
    assert len(set(s.frames)) > 3, "characters move"


# --- At startup ------------------------------------------------------------


def teasers_in(folder, monkeypatch):
    """Points the Launch teasers' Pool at folder, and records what plays."""
    monkeypatch.setitem(POOLS, "teasers", PoolKind(str(folder), 1.5, MAX_TEASER_SECONDS))
    monkeypatch.setattr(ui, "clear", lambda: None)
    played = []
    monkeypatch.setattr(ui, "play_pool_scene", lambda scene, max_seconds: played.append((scene.name, max_seconds)))
    return played


def test_a_random_teaser_plays_at_startup_with_its_pools_limit(tmp_path, monkeypatch):
    (tmp_path / "wave.yaml").write_text(WAVE)
    played = teasers_in(tmp_path, monkeypatch)
    cli.play_launch_teaser()
    assert played == [("wave", MAX_TEASER_SECONDS)]


def test_tossed_teasers_never_play_at_startup(tmp_path, monkeypatch):
    (tmp_path / "wave.yaml").write_text(WAVE.replace("theme: quest", "theme: quest\nstatus: tossed"))
    played = teasers_in(tmp_path, monkeypatch)
    cli.play_launch_teaser()
    assert played == []


def test_a_bad_teaser_file_is_reported_and_the_game_goes_on(tmp_path, monkeypatch):
    (tmp_path / "wave.yaml").write_text("theme: western\n")
    played = teasers_in(tmp_path, monkeypatch)
    warned = []
    monkeypatch.setattr(ui, "warn", warned.append)
    monkeypatch.setattr(ui, "prompt", lambda *_a, **_k: "")
    cli.play_launch_teaser()
    assert played == []
    assert "Launch teasers are off" in warned[0] and "wave.yaml" in warned[0]


def test_no_animations_turns_off_the_teaser(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["k8s-quest.py", "--no-animations"])
    assert cli.parse_args().no_animations
    calls = []
    monkeypatch.setattr(cli, "play_launch_teaser", lambda: calls.append(1))
    cli.start_animations(no_animations=True)
    assert calls == [] and cli.rewards is None
    cli.start_animations(no_animations=False)
    assert calls == [1] and cli.rewards is not None
    cli.rewards = cli.milestone_pools = None


class Keys:
    """Stands in for ui._KeyWatcher: a key is pressed while frame `key_at` shows."""

    def __init__(self, key_at=None):
        self.key_at, self.waits = key_at, []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def pressed(self, timeout):
        self.waits.append(timeout)
        return len(self.waits) == self.key_at


def test_any_key_skips_a_teaser(monkeypatch):
    keys = Keys(key_at=2)
    monkeypatch.setattr(ui, "_KeyWatcher", lambda: keys)
    ui.play_pool_scene(pool_scene("wave"), POOLS["teasers"].max_seconds)
    assert keys.waits == [0.5, 0.5]  # stopped on the key, with a frame still to go


def test_a_teaser_plays_every_frame_but_never_overruns(monkeypatch):
    keys = Keys()
    monkeypatch.setattr(ui, "_KeyWatcher", lambda: keys)
    ui.play_pool_scene(pool_scene("wave"), POOLS["teasers"].max_seconds)
    assert keys.waits == [0.5, 0.5, 0.5]
    long = parse_pool_scene(WAVE.replace("delay: 0.5", "delay: 2"), name="long")
    keys.waits = []
    clock = iter(range(0, 100, 2))  # each frame takes its 2 seconds
    monkeypatch.setattr(ui, "time", type("Clock", (), {"monotonic": staticmethod(lambda: next(clock))}))
    ui.play_pool_scene(long, POOLS["teasers"].max_seconds)
    assert sum(keys.waits) <= MAX_TEASER_SECONDS


# --- The review tool -------------------------------------------------------


def test_the_preview_tool_prints_and_lists_a_pools_scenes():
    frames = subprocess.run(
        [sys.executable, "scripts/preview_rewards.py", "--pool", "teasers", "--frames"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert frames.returncode == 0, frames.stderr
    for s in TEASERS:
        assert s.name in frames.stdout
    status = subprocess.run(
        [sys.executable, "scripts/preview_rewards.py", "--pool", "teasers", "--status"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert status.returncode == 0, status.stderr
    assert all(s.name in status.stdout for s in TEASERS)
