"""The Exercise loop: setup runs only when an Exercise starts from its starting
state."""
import os

import main
from game import ui
from game.cluster import ClusterClient
from game.content_loader import load_all_tracks
from game.models import Exercise
from game.progress import ProgressTracker


class FakeCluster:
    """Records the commands run against it instead of touching a cluster, and
    reports the given setup problems."""

    def __init__(self, problems=()):
        self.ran = []
        self.problems = list(problems)

    def run_commands(self, commands):
        self.ran.extend(commands)
        return self.problems


def open_exercise(monkeypatch, exercise, cluster, progress, *keys):
    """Opens the Exercise and types the given keys, one per prompt."""
    answers = iter(keys)
    monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(answers))
    monkeypatch.setattr(ui, "clear", lambda: None)
    main.run_exercise(exercise, cluster, validator=None, progress=progress)


def test_setup_runs_on_first_open_not_on_reopen_and_again_after_reset(tmp_path, monkeypatch):
    exercise = Exercise(id="ex-1", prompt="Fix it.", setup=["apply broken"], cleanup=["delete broken"])
    cluster = FakeCluster()
    progress = ProgressTracker(str(tmp_path / "progress.json"))

    open_exercise(monkeypatch, exercise, cluster, progress, "b")
    assert cluster.ran == ["apply broken"]

    # Re-opening mid-Attempt keeps the learner's work.
    open_exercise(monkeypatch, exercise, cluster, progress, "b")
    assert cluster.ran == ["apply broken"]

    # Re-opening after a pass keeps it too.
    progress.record_pass("ex-1")
    open_exercise(monkeypatch, exercise, cluster, progress, "b")
    assert cluster.ran == ["apply broken"]

    # An Exercise reset cleans up, then sets the Exercise up again.
    open_exercise(monkeypatch, exercise, cluster, progress, "r", "", "b")
    assert cluster.ran == ["apply broken", "delete broken", "apply broken"]

    # ...and the new Attempt it started isn't set up a second time on re-open.
    open_exercise(monkeypatch, exercise, cluster, progress, "b")
    assert cluster.ran == ["apply broken", "delete broken", "apply broken"]


def passed_with_hints(tmp_path, monkeypatch, exercise, cluster):
    """Opens the Exercise, reveals hint 2 and passes the Attempt."""
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    open_exercise(monkeypatch, exercise, cluster, progress, "b")
    progress.record_hint(exercise.id, 2)
    progress.record_pass(exercise.id)
    return progress


def test_reattempt_resets_and_sets_up_again_with_a_fresh_attempt(tmp_path, monkeypatch):
    exercise = Exercise(id="ex-1", prompt="Fix it.", setup=["apply broken"], cleanup=["delete broken"])
    cluster = FakeCluster()
    progress = passed_with_hints(tmp_path, monkeypatch, exercise, cluster)
    monkeypatch.setattr(ui, "confirm_reattempt", lambda: True)

    open_exercise(monkeypatch, exercise, cluster, progress, "a", "", "b")

    assert cluster.ran == ["apply broken", "delete broken", "apply broken"]
    assert progress.attempt_hints("ex-1") == 0
    assert not progress.attempt_passed("ex-1")
    # The best Completion level so far is kept.
    assert progress.completion_level("ex-1") == "assisted"
    assert progress.best_hint_level("ex-1") == 2


def test_declining_the_reattempt_changes_nothing(tmp_path, monkeypatch):
    exercise = Exercise(id="ex-1", prompt="Fix it.", setup=["apply broken"], cleanup=["delete broken"])
    cluster = FakeCluster()
    progress = passed_with_hints(tmp_path, monkeypatch, exercise, cluster)
    monkeypatch.setattr(ui, "confirm_reattempt", lambda: False)

    open_exercise(monkeypatch, exercise, cluster, progress, "a", "b")

    assert cluster.ran == ["apply broken"]
    assert progress.attempt_passed("ex-1")
    assert progress.attempt_hints("ex-1") == 2


def test_nothing_to_reattempt_before_the_attempt_passes(tmp_path, monkeypatch):
    exercise = Exercise(id="ex-1", prompt="Fix it.", setup=["apply broken"], cleanup=["delete broken"])
    cluster = FakeCluster()
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    asked = []
    monkeypatch.setattr(ui, "confirm_reattempt", lambda: asked.append(True) or True)
    open_exercise(monkeypatch, exercise, cluster, progress, "b")
    progress.record_hint("ex-1", 1)

    open_exercise(monkeypatch, exercise, cluster, progress, "a", "", "b")

    assert cluster.ran == ["apply broken"]
    assert asked == []
    assert progress.attempt_hints("ex-1") == 1


class PassingValidator:
    def run_checks(self, checks):
        return []


def test_a_reattempts_pass_replays_the_exercises_chapter_with_its_new_ending(tmp_path, monkeypatch):
    from game.rewards import BIG, ENDINGS, MODERATE, Placement, Scene, Story

    def chapter(n):
        dot = (Placement("dot", 0, 0),)
        return Scene(
            name=f"ch{n}", theme="quest", sprites={"dot": [["#ffd43b"]]},
            opening=[dot], endings={ending: [dot] for ending in ENDINGS}, chapter=n,
        )

    played = []
    cluster = FakeCluster()
    cluster.check_connection = lambda: True
    monkeypatch.setattr(main, "rewards", Story([chapter(1), chapter(2), chapter(3)]))
    monkeypatch.setattr(ui, "play_reward", lambda reward: played.append((reward.scene.chapter, reward.ending)))
    monkeypatch.setattr(ui, "show_check_results", lambda results: True)
    monkeypatch.setattr(ui, "confirm_reattempt", lambda: True)
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    first = Exercise(id="ex-1", prompt="Fix it.", hints=["a", "b", "c", "d"])
    second = Exercise(id="ex-2", prompt="Fix that.")

    def play(exercise, *keys):
        answers = iter(keys)
        monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(answers))
        monkeypatch.setattr(ui, "prompt_next_exercise", lambda has_next: next(answers))
        monkeypatch.setattr(ui, "clear", lambda: None)
        main.run_exercise(exercise, cluster, validator=PassingValidator(), progress=progress)

    play(first, "c", "b")  # first completion: Chapter 1, Mastered: the Big success
    play(second, "c", "b")  # Chapter 2
    play(first, "c", "b")  # re-checking a finished Attempt plays nothing
    play(first, "a", "", "h", "", "h", "", "c", "b")  # Reattempt with 2 hints: Chapter 1 again, the Moderate success
    play(Exercise(id="ex-3", prompt="And this."), "c", "b")  # the Story carries on

    assert played == [(1, BIG), (2, BIG), (1, MODERATE), (3, BIG)]


def test_the_learner_is_told_while_setup_runs(tmp_path, monkeypatch):
    # Setup may wait minutes for an image to pull, so it shouldn't look frozen.
    exercise = Exercise(id="ex-1", prompt="Fix it.", setup=["apply broken"], cleanup=["delete broken"])
    monkeypatch.setattr(ui, "exercise_screen", lambda *_args, **_kwargs: None)
    # Setup that succeeds quietly shows nothing more, and doesn't wait for a key.
    with ui.console.capture() as captured:
        open_exercise(monkeypatch, exercise, FakeCluster(), ProgressTracker(str(tmp_path / "progress.json")), "b")
    assert captured.get().strip() == "Setting up the lab…"


def test_setup_problems_are_shown_and_the_exercise_still_opens(tmp_path, monkeypatch):
    exercise = Exercise(id="ex-1", prompt="Fix it.", setup=["apply broken", "wait"], cleanup=["delete broken"])
    cluster = FakeCluster(problems=["metrics-server may not be reporting yet", "'wait' exited with status 1"])
    with ui.console.capture() as captured:
        # The warning waits for a key, so the exercise screen doesn't clear it away.
        open_exercise(monkeypatch, exercise, cluster, ProgressTracker(str(tmp_path / "progress.json")), "", "b")
    out = captured.get()
    assert out.index("Setting up the lab…") < out.index("metrics-server may not be reporting yet")
    assert "'wait' exited with status 1" in out
    assert cluster.ran == ["apply broken", "wait"]
    assert "Exercise ex-1" in out


def test_setup_problems_are_shown_as_written(tmp_path, monkeypatch):
    # stderr is shown verbatim, not read as rich markup.
    cluster = FakeCluster(problems=["Warning: [bold]deprecated[/bold] flag"])
    with ui.console.capture() as captured:
        main.set_up(Exercise(id="ex-1", prompt="Fix it.", setup=["apply"]), cluster)
    assert "Warning: [bold]deprecated[/bold] flag" in captured.get()


def test_top_setup_warns_in_game_when_metrics_server_never_reports(tmp_path, monkeypatch):
    # ckad-03-top-t1's real setup, run against a stand-in cluster: kubectl
    # succeeds but 'kubectl top' lists nothing, and the clock jumps ahead each
    # time it's read, so the wait for metrics-server times out at once.
    shims = tmp_path / "bin"
    shims.mkdir()
    (shims / "kubectl").write_text("#!/bin/sh\nexit 0\n")
    (shims / "sleep").write_text("#!/bin/sh\nexit 0\n")
    (shims / "date").write_text(
        '#!/bin/sh\nclock="$(dirname "$0")/clock"\n'
        'now=$(( $(cat "$clock" 2>/dev/null || echo 0) + 3600 ))\necho "$now" > "$clock"\necho "$now"\n'
    )
    for shim in shims.iterdir():
        shim.chmod(0o755)
    monkeypatch.setenv("PATH", f"{shims}:{os.environ['PATH']}")
    exercise = next(e for t in load_all_tracks(main.CONTENT_DIR) for e in t.all_exercises() if e.id == "ckad-03-top-t1")

    with ui.console.capture() as captured:
        main.set_up(exercise, ClusterClient())

    assert "is metrics-server running?" in captured.get()


def test_nothing_is_shown_for_an_exercise_without_setup(tmp_path, monkeypatch):
    exercise = Exercise(id="ex-1", prompt="Look around.", needs_no_cleanup=True)
    shown = []
    monkeypatch.setattr(ui, "info", shown.append)
    open_exercise(monkeypatch, exercise, FakeCluster(), ProgressTracker(str(tmp_path / "progress.json")), "b")
    assert shown == []


def play_with_checks(monkeypatch, exercise, progress, *keys):
    """Plays the Exercise with a reachable cluster and checks that pass;
    returns the typed keys left unused."""
    cluster = FakeCluster()
    cluster.check_connection = lambda: True
    answers = iter(keys)
    monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(answers))
    monkeypatch.setattr(ui, "prompt_next_exercise", lambda has_next: next(answers))
    monkeypatch.setattr(ui, "clear", lambda: None)
    monkeypatch.setattr(main, "rewards", None)
    main.run_exercise(exercise, cluster, validator=PassingValidator(), progress=progress)
    return list(answers)


def test_the_first_hint_of_an_attempt_is_revealed_without_asking(tmp_path, monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("nothing should be asked before a hint")

    monkeypatch.setattr(ui.console, "input", refuse)
    monkeypatch.setattr(ui, "show_check_results", lambda results: True)
    exercise = Exercise(id="ex-1", prompt="Fix it.", hints=["a", "b", "c", "d"])
    progress = ProgressTracker(str(tmp_path / "progress.json"))

    play_with_checks(monkeypatch, exercise, progress, "h", "", "c", "b")

    assert progress.attempt_hints("ex-1") == 1
    # Passed with a hint: no longer eligible for Mastered.
    assert progress.completion_level("ex-1") == "assisted"
