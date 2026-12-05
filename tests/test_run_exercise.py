"""The Exercise loop: setup runs only when an Exercise starts from its starting
state."""
import main
from game import ui
from game.models import Exercise
from game.progress import ProgressTracker


class FakeCluster:
    """Records the commands run against it instead of touching a cluster."""

    def __init__(self):
        self.ran = []

    def run_commands(self, commands):
        self.ran.extend(commands)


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
