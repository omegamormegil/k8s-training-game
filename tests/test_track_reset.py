"""Track reset: every Exercise in the Track is reset and the Track's Progress is
cleared; other Tracks and the Story are untouched."""
from game import cli
from game import ui
from game.models import Competency, Domain, Exercise, Track
from game.progress import ProgressTracker


class FakeCluster:
    """Records the commands run against it instead of touching a cluster."""

    def __init__(self, connected=True):
        self.ran = []
        self.connected = connected

    def check_connection(self):
        return self.connected

    def run_commands(self, commands):
        self.ran.extend(commands)


def make_track(track_id, *exercises):
    return Track(
        id=track_id,
        name=track_id.upper(),
        domains=[Domain(id="d1", title="Domain", competencies=[Competency(id="c1", title="Comp", exercises=list(exercises))])],
    )


def tracks():
    cka = make_track(
        "cka",
        Exercise(id="cka-1", prompt="One.", setup=["apply one"], cleanup=["delete one"]),
        Exercise(id="cka-2", prompt="Two.", needs_no_cleanup=True),
        Exercise(id="cka-3", prompt="Three.", setup=["apply three"], cleanup=["delete three a", "delete three b"]),
    )
    ckad = make_track("ckad", Exercise(id="ckad-1", prompt="Other.", cleanup=["delete other"]))
    return cka, ckad


def played(progress):
    """Passes every Exercise (cka-1 with hints) and gives each a Chapter."""
    for n, exercise_id in enumerate(["cka-1", "cka-2", "cka-3", "ckad-1"], start=1):
        progress.start_attempt(exercise_id)
        if exercise_id == "cka-1":
            progress.record_hint(exercise_id, 2)
        progress.record_pass(exercise_id)
        progress.record_chapter(exercise_id, n, reached=n)
    return progress


def test_track_reset_cleans_up_every_exercise_and_clears_only_that_tracks_progress(tmp_path):
    cka, _ = tracks()
    cluster = FakeCluster()
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    cli.reset_track(cka, cluster, progress)

    # Every Exercise's cleanup runs; setup doesn't (it runs when each is next opened).
    assert cluster.ran == ["delete one", "delete three a", "delete three b"]
    for exercise_id in ("cka-1", "cka-2", "cka-3"):
        assert progress.completion_level(exercise_id) == "not_completed"
        assert progress.attempt_hints(exercise_id) == 0
        assert not progress.attempt_passed(exercise_id)
        # The Attempt is gone, so opening the Exercise sets it up again.
        assert progress.start_attempt(exercise_id)
    # Other Tracks are untouched.
    assert progress.completion_level("ckad-1") == "mastered"
    assert progress.attempt_passed("ckad-1")
    # The Story isn't rewound and each Exercise keeps its Chapter.
    assert progress.story_reached() == 4
    assert [progress.chapter(e) for e in ("cka-1", "cka-2", "cka-3", "ckad-1")] == [1, 2, 3, 4]


def test_track_reset_is_saved(tmp_path):
    cka, _ = tracks()
    path = str(tmp_path / "progress.json")
    cli.reset_track(cka, FakeCluster(), played(ProgressTracker(path)))

    reloaded = ProgressTracker(path)
    assert reloaded.completion_level("cka-1") == "not_completed"
    assert reloaded.completion_level("ckad-1") == "mastered"
    assert reloaded.chapter("cka-1") == 1


def open_track(monkeypatch, track, cluster, progress, confirmed, *keys):
    """Opens the Track's menu and types the given keys, one per prompt; the
    Track reset confirmation answers `confirmed`."""
    answers = iter(keys)
    asked = []
    monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(answers))
    monkeypatch.setattr(ui, "clear", lambda: None)
    monkeypatch.setattr(ui, "domain_menu", lambda *_args: None)
    monkeypatch.setattr(ui, "confirm_track_reset", lambda t: asked.append(t.name) or confirmed)
    cli.run_track(track, cluster, validator=None, progress=progress)
    return asked


def test_track_menu_resets_the_track_after_confirmation(tmp_path, monkeypatch):
    cka, _ = tracks()
    cluster = FakeCluster()
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    asked = open_track(monkeypatch, cka, cluster, progress, True, "r", "", "b")

    assert asked == ["CKA"]
    assert cluster.ran == ["delete one", "delete three a", "delete three b"]
    assert progress.completion_level("cka-1") == "not_completed"
    assert progress.completion_level("ckad-1") == "mastered"


def test_declining_the_track_reset_changes_nothing(tmp_path, monkeypatch):
    cka, _ = tracks()
    cluster = FakeCluster()
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    asked = open_track(monkeypatch, cka, cluster, progress, False, "r", "b")

    assert asked == ["CKA"]
    assert cluster.ran == []
    assert progress.completion_level("cka-1") == "assisted"
    assert progress.attempt_passed("cka-3")


def test_full_reset_still_clears_every_track_and_the_story(tmp_path):
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    progress.reset_all()

    for exercise_id in ("cka-1", "cka-2", "cka-3", "ckad-1"):
        assert progress.completion_level(exercise_id) == "not_completed"
        assert progress.chapter(exercise_id) is None
    assert progress.story_reached() == 0


def test_track_reset_does_nothing_when_the_cluster_is_unreachable(tmp_path):
    # Cleanup failures are ignored, so resetting while disconnected would clear
    # Progress but leave the resources behind; refuse instead.
    cka, _ = tracks()
    cluster = FakeCluster(connected=False)
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    assert cli.reset_track(cka, cluster, progress) is False

    assert cluster.ran == []
    assert progress.completion_level("cka-1") == "assisted"


def test_track_reset_confirmation_needs_yes_typed_in_full(monkeypatch):
    cka, _ = tracks()
    for answer, confirmed in (("yes", True), (" YES ", True), ("y", False), ("", False), ("no", False)):
        monkeypatch.setattr(ui.console, "input", lambda *_a, answer=answer, **_k: answer)
        assert ui.confirm_track_reset(cka) is confirmed, answer
