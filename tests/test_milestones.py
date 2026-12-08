"""Milestone celebrations: mastering the last Exercise of a Competency plays a
Competency celebration, of a Track the Track finale, and of a Domain shows a
one-line message. Both celebrations are Pools of Scenes, drawn, reviewed and
played like the Launch teasers."""
import os
import subprocess
import sys

import pytest

import main
from game import ui
from game.milestones import Milestones, milestones_reached
from game.models import Competency, Domain, Exercise, Track
from game.progress import ProgressTracker
from game.rewards import (
    CELEBRATIONS,
    FINALES,
    MAX_CELEBRATION_SECONDS,
    MAX_FINALE_SECONDS,
    MAX_REWARD_SECONDS,
    MAX_SCENE_COLOURS,
    MAX_TEASER_SECONDS,
    POOLS,
    TEASERS,
    TEASERS_DIR,
    Pool,
    PoolKind,
    load_pool,
)
from tests.test_teasers import WAVE, Keys, pool_scene

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def curriculum():
    """One Track: Domain d1 with Competencies c1 (e1, e2) and c2 (e3), and
    Domain d2 with Competency c3 (e4)."""
    ex = {n: Exercise(id=n, prompt=f"Do {n}.") for n in ("e1", "e2", "e3", "e4")}
    c1 = Competency(id="c1", title="Pods", exercises=[ex["e1"], ex["e2"]])
    c2 = Competency(id="c2", title="Services", exercises=[ex["e3"]])
    c3 = Competency(id="c3", title="Volumes", exercises=[ex["e4"]])
    d1 = Domain(id="d1", title="Workloads", competencies=[c1, c2])
    d2 = Domain(id="d2", title="Storage", competencies=[c3])
    return [Track(id="cka", name="CKA", domains=[d1, d2])]


def master(progress, *ids):
    for i in ids:
        progress.record_pass(i)  # no hints revealed: Mastered


def assist(progress, *ids):
    for i in ids:
        progress.record_hint(i, 1)
        progress.record_pass(i)


@pytest.fixture
def progress(tmp_path):
    return ProgressTracker(str(tmp_path / "progress.json"))


# --- Spotting a Milestone --------------------------------------------------


def test_mastering_an_exercise_that_leaves_its_competency_unfinished_is_no_milestone(progress):
    master(progress, "e1")
    assert milestones_reached("e1", curriculum(), progress) == Milestones()
    assert not milestones_reached("e1", curriculum(), progress)


def test_mastering_the_last_exercise_of_a_competency_masters_it(progress):
    master(progress, "e1", "e2")
    reached = milestones_reached("e2", curriculum(), progress)
    assert reached.competency.id == "c1"
    assert reached.domain is None and reached.track is None
    assert reached


def test_an_assisted_exercise_keeps_its_competency_from_being_mastered(progress):
    assist(progress, "e1")
    master(progress, "e2")
    assert milestones_reached("e2", curriculum(), progress) == Milestones()


def test_mastering_the_last_exercise_of_a_domain_masters_it_and_its_competency(progress):
    master(progress, "e1", "e2", "e3")
    reached = milestones_reached("e3", curriculum(), progress)
    assert (reached.competency.id, reached.domain.id, reached.track) == ("c2", "d1", None)


def test_mastering_the_last_exercise_of_a_track_masters_everything_it_is_in(progress):
    master(progress, "e1", "e2", "e3", "e4")
    reached = milestones_reached("e4", curriculum(), progress)
    assert (reached.competency.id, reached.domain.id, reached.track.id) == ("c3", "d2", "cka")


def test_an_exercise_that_isnt_mastered_reaches_nothing(progress):
    master(progress, "e1")
    assist(progress, "e2")
    assert milestones_reached("e2", curriculum(), progress) == Milestones()
    assert milestones_reached("not-an-exercise", curriculum(), progress) == Milestones()


# --- The Pools -------------------------------------------------------------


def test_the_celebrations_are_pools_with_longer_time_limits_than_a_teaser():
    assert POOLS[TEASERS].folder == TEASERS_DIR
    assert POOLS[TEASERS].max_seconds == MAX_TEASER_SECONDS
    assert POOLS[CELEBRATIONS].max_seconds == MAX_CELEBRATION_SECONDS
    assert POOLS[FINALES].max_seconds == MAX_FINALE_SECONDS
    # "Bigger" is a few more frames, not cinematic: a teaser < a celebration < the finale.
    assert (MAX_TEASER_SECONDS, MAX_CELEBRATION_SECONDS, MAX_FINALE_SECONDS) == (2.5, 5.0, 8.0)
    assert (POOLS[CELEBRATIONS].min_seconds, POOLS[FINALES].min_seconds) == (3.0, 5.0)


CELEBRATION_SCENES = load_pool(POOLS[CELEBRATIONS].folder)
FINALE_SCENES = load_pool(POOLS[FINALES].folder)


def test_there_are_at_least_two_competency_celebrations_and_a_track_finale():
    assert len([s for s in CELEBRATION_SCENES if s.status != "tossed"]) >= 2
    assert len([s for s in FINALE_SCENES if s.status != "tossed"]) >= 1


@pytest.mark.parametrize(
    "name, s",
    [(CELEBRATIONS, s) for s in CELEBRATION_SCENES] + [(FINALES, s) for s in FINALE_SCENES],
    ids=lambda v: getattr(v, "name", v),
)
def test_bundled_celebration_fits_its_pools_length_and_the_guideline(name, s):
    pool = POOLS[name]
    assert pool.min_seconds <= s.duration <= pool.max_seconds, f"runs {s.duration:.2f}s"
    assert len(s.colours) <= MAX_SCENE_COLOURS
    assert any("." in sprite for sprite in s.sprites), "a celebration places the Cast"
    assert len(set(s.frames)) > 8, "characters move"


def test_the_track_finale_is_the_biggest_piece():
    longest_celebration = max(len(s.frames) for s in CELEBRATION_SCENES)
    assert all(len(s.frames) > longest_celebration for s in FINALE_SCENES)


# --- After a pass ----------------------------------------------------------


class PassingValidator:
    def run_checks(self, checks):
        return []


class FakeCluster:
    def check_connection(self):
        return True

    def run_commands(self, commands):
        pass


@pytest.fixture
def played(monkeypatch):
    """Passes Exercises with no hints, recording what plays and what's said."""
    events = []
    monkeypatch.setattr(main, "all_tracks", curriculum())
    monkeypatch.setattr(main, "rewards", None)
    monkeypatch.setattr(
        main, "milestone_pools", {CELEBRATIONS: Pool([pool_scene("hooray")]), FINALES: Pool([pool_scene("finale")])}
    )
    monkeypatch.setattr(ui, "show_check_results", lambda results: True)
    monkeypatch.setattr(ui, "clear", lambda: None)
    monkeypatch.setattr(ui, "play_reward", lambda reward: events.append("reward"))
    monkeypatch.setattr(ui, "play_pool_scene", lambda scene, max_seconds: events.append((scene.name, max_seconds)))
    monkeypatch.setattr(ui, "show_mastered", lambda kind, title: events.append(f"{kind} mastered: {title}"))
    return events


def pass_exercise(monkeypatch, exercise_id, progress):
    exercise = next(e for t in main.all_tracks for e in t.all_exercises() if e.id == exercise_id)
    answers = iter(["c", "b"])
    monkeypatch.setattr(ui, "prompt", lambda *_a, **_k: next(answers))
    monkeypatch.setattr(ui, "prompt_next_exercise", lambda has_next: next(answers))
    main.run_exercise(exercise, FakeCluster(), validator=PassingValidator(), progress=progress)


def test_mastering_a_competency_plays_a_competency_celebration(monkeypatch, progress, played):
    pass_exercise(monkeypatch, "e1", progress)
    assert played == []
    pass_exercise(monkeypatch, "e2", progress)
    assert played == [("hooray", MAX_CELEBRATION_SECONDS), "Competency mastered: Pods"]


def test_mastering_a_domain_shows_a_one_line_message(monkeypatch, progress, played):
    master(progress, "e1", "e2")
    pass_exercise(monkeypatch, "e3", progress)
    assert played == [("hooray", MAX_CELEBRATION_SECONDS), "Competency mastered: Services", "Domain mastered: Workloads"]


def test_mastering_a_track_plays_only_the_track_finale(monkeypatch, progress, played):
    master(progress, "e1", "e2", "e3")
    pass_exercise(monkeypatch, "e4", progress)
    assert played == [
        ("finale", MAX_FINALE_SECONDS),
        "Competency mastered: Volumes",
        "Domain mastered: Storage",
        "Track mastered: CKA",
    ]


def test_the_celebration_plays_after_the_exercises_reward(monkeypatch, progress, played):
    monkeypatch.setattr(main, "rewards", type("Story", (), {"pick": lambda self, *a: None})())
    master(progress, "e1")
    pass_exercise(monkeypatch, "e2", progress)
    assert played[:2] == ["reward", ("hooray", MAX_CELEBRATION_SECONDS)]


def test_an_assisted_pass_or_a_recheck_celebrates_nothing(monkeypatch, progress, played):
    master(progress, "e1")
    progress.record_hint("e2", 1)
    pass_exercise(monkeypatch, "e2", progress)  # Assisted: the Competency isn't mastered
    pass_exercise(monkeypatch, "e2", progress)  # re-checking a finished Attempt
    assert played == []


def test_a_reattempt_that_masters_the_last_exercise_celebrates(monkeypatch, progress, played):
    master(progress, "e1")
    assist(progress, "e2")
    progress.reset_exercise("e2")  # a Reattempt
    pass_exercise(monkeypatch, "e2", progress)
    assert played == [("hooray", MAX_CELEBRATION_SECONDS), "Competency mastered: Pods"]


def test_no_animations_plays_no_celebration_but_still_says_so(monkeypatch, progress, played):
    monkeypatch.setattr(main, "milestone_pools", None)
    master(progress, "e1", "e2", "e3")
    pass_exercise(monkeypatch, "e4", progress)
    assert played == ["Competency mastered: Volumes", "Domain mastered: Storage", "Track mastered: CKA"]


def test_tossed_celebrations_never_play(monkeypatch, progress, played):
    monkeypatch.setattr(main, "milestone_pools", {CELEBRATIONS: Pool([pool_scene("meh", "tossed")]), FINALES: Pool([])})
    master(progress, "e1")
    pass_exercise(monkeypatch, "e2", progress)
    assert played == ["Competency mastered: Pods"]


def test_with_every_finale_tossed_a_track_still_gets_a_competency_celebration(monkeypatch, progress, played):
    monkeypatch.setattr(
        main, "milestone_pools", {CELEBRATIONS: Pool([pool_scene("hooray")]), FINALES: Pool([pool_scene("x", "tossed")])}
    )
    master(progress, "e1", "e2", "e3")
    pass_exercise(monkeypatch, "e4", progress)
    assert played[0] == ("hooray", MAX_CELEBRATION_SECONDS)
    assert played[-1] == "Track mastered: CKA"


def test_milestones_name_what_was_mastered_biggest_last(progress):
    master(progress, "e1", "e2", "e3", "e4")
    reached = milestones_reached("e4", curriculum(), progress)
    assert reached.mastered() == [("Competency", "Volumes"), ("Domain", "Storage"), ("Track", "CKA")]
    assert Milestones().mastered() == []


def test_an_empty_competency_is_never_mastered(progress):
    tracks = curriculum()
    tracks[0].domains[1].competencies.append(Competency(id="c4", title="Empty"))
    master(progress, "e1", "e2", "e3", "e4")
    reached = milestones_reached("e4", tracks, progress)
    assert reached.competency.id == "c3" and reached.domain.id == "d2" and reached.track.id == "cka"


# --- Setting up and playing ------------------------------------------------


def test_start_animations_loads_the_celebrations_unless_animations_are_off(monkeypatch):
    monkeypatch.setattr(main, "play_launch_teaser", lambda: None)
    monkeypatch.setattr(main, "milestone_pools", None)
    main.start_animations(no_animations=True)
    assert main.milestone_pools is None
    main.start_animations(no_animations=False)
    assert set(main.milestone_pools) == {CELEBRATIONS, FINALES}
    assert main.milestone_pools[FINALES].pick() is not None
    main.rewards = main.milestone_pools = None


def test_a_bad_celebration_file_turns_celebrations_off_and_the_game_goes_on(tmp_path, monkeypatch):
    (tmp_path / "wave.yaml").write_text("theme: western\n")
    warned = []
    monkeypatch.setattr(ui, "warn", warned.append)
    monkeypatch.setattr(ui, "prompt", lambda *_a, **_k: "")
    monkeypatch.setattr(main, "play_launch_teaser", lambda: None)
    monkeypatch.setitem(POOLS, FINALES, PoolKind(str(tmp_path), 5.0, 8.0))
    main.start_animations(no_animations=False)
    assert main.milestone_pools is None and main.rewards is not None
    assert [w for w in warned if "Milestone celebrations are off" in w and "wave.yaml" in w]
    main.rewards = None


def test_any_key_skips_a_celebration(monkeypatch):
    keys = Keys(key_at=1)
    monkeypatch.setattr(ui, "_KeyWatcher", lambda: keys)
    ui.play_pool_scene(pool_scene("wave"), MAX_CELEBRATION_SECONDS)
    assert keys.waits == [0.5]


def test_a_celebration_is_cut_off_after_its_pools_limit(monkeypatch):
    from game.rewards import parse_pool_scene

    keys = Keys()
    monkeypatch.setattr(ui, "_KeyWatcher", lambda: keys)
    long = parse_pool_scene(WAVE.replace("delay: 0.5", "delay: 4"), name="long")
    clock = iter(range(0, 100, 4))
    monkeypatch.setattr(ui, "time", type("Clock", (), {"monotonic": staticmethod(lambda: next(clock))}))
    ui.play_pool_scene(long, MAX_CELEBRATION_SECONDS)
    assert sum(keys.waits) <= MAX_CELEBRATION_SECONDS


def test_mastered_is_one_line(monkeypatch):
    printed = []
    monkeypatch.setattr(ui.console, "print", lambda *a, **_k: printed.append(a))
    ui.show_mastered("Domain", "Workloads")
    assert len(printed) == 1 and "\n" not in str(printed[0][0])
    assert "Domain mastered: Workloads" in str(printed[0][0])


def test_the_domain_complete_panel_is_gone():
    assert not hasattr(ui, "show_domain_complete")


# --- The review tool -------------------------------------------------------


@pytest.mark.parametrize("pool, scenes", [(CELEBRATIONS, CELEBRATION_SCENES), (FINALES, FINALE_SCENES)])
def test_the_preview_tool_lists_and_prints_the_celebrations(pool, scenes):
    for option in ("--status", "--frames"):
        run = subprocess.run(
            [sys.executable, "scripts/preview_rewards.py", "--pool", pool, option],
            cwd=ROOT, capture_output=True, text=True,
        )
        assert run.returncode == 0, run.stderr
        assert all(s.name in run.stdout for s in scenes)
