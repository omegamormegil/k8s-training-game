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
