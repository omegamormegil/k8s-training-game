"""Review: every Exercise's Completion level and Hint level, Track by Track,
shown in-game (where choosing an Exercise starts a Reattempt) and by the
`status` command, which share one rendering."""
import io
import json
import os
import subprocess
import sys

from rich.console import Console

from game import cli
from game import ui
from game.models import Competency, Domain, Exercise, Track
from game.progress import ProgressTracker
from game.review import review_entries

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FakeCluster:
    """Records the commands run against it instead of touching a cluster."""

    def __init__(self):
        self.ran = []

    def run_commands(self, commands):
        self.ran.extend(commands)


def make_track(track_id, *competencies):
    return Track(
        id=track_id,
        name=track_id.upper(),
        domains=[Domain(id="d1", title="Domain", competencies=list(competencies))],
    )


def tracks():
    cka = make_track(
        "cka",
        Competency(id="rbac", title="Manage RBAC", exercises=[
            Exercise(id="cka-1", prompt="Create a ServiceAccount.", setup=["apply one"], cleanup=["delete one"]),
            Exercise(id="cka-2", prompt="Create a Role."),
        ]),
        Competency(id="etcd", title="Back up etcd", exercises=[
            Exercise(id="cka-3", prompt="Snapshot etcd."),
        ]),
    )
    ckad = make_track("ckad", Competency(id="pods", title="Run Pods", exercises=[
        Exercise(id="ckad-1", prompt="Run a Pod."),
    ]))
    return [cka, ckad]


def played(progress):
    """cka-1 Assisted with hint 2, cka-2 Mastered, cka-3 not completed,
    ckad-1 Mastered."""
    for exercise_id in ("cka-1", "cka-2", "ckad-1"):
        progress.start_attempt(exercise_id)
        if exercise_id == "cka-1":
            progress.record_hint(exercise_id, 2)
        progress.record_pass(exercise_id)
    return progress


def rendered(monkeypatch, show):
    """What `show()` prints to the terminal, as plain text."""
    out = io.StringIO()
    monkeypatch.setattr(ui, "console", Console(file=out, width=200, color_system=None))
    show()
    return out.getvalue()


def test_review_lists_every_exercise_track_by_track(tmp_path):
    entries = review_entries(tracks(), ProgressTracker(str(tmp_path / "progress.json")))

    assert [(e.track.id, e.competency.id, e.exercise.id) for e in entries] == [
        ("cka", "rbac", "cka-1"),
        ("cka", "rbac", "cka-2"),
        ("cka", "etcd", "cka-3"),
        ("ckad", "pods", "ckad-1"),
    ]


def test_the_filter_keeps_only_exercises_not_mastered(tmp_path):
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    entries = review_entries(tracks(), progress, not_mastered=True)

    assert [e.exercise.id for e in entries] == ["cka-1", "cka-3"]


def test_the_table_shows_each_exercises_completion_level_and_hint_level(tmp_path, monkeypatch):
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    text = rendered(monkeypatch, lambda: ui.show_review(review_entries(tracks(), progress), progress))
    lines = text.splitlines()

    def row(name):
        return next(line for line in lines if f" {name} " in line)

    assert "Assisted" in row("cka-1") and "2 (Discovery nudge)" in row("cka-1")
    assert "Mastered" in row("cka-2") and "none" in row("cka-2")
    assert "Not completed" in row("cka-3")
    assert "ckad-1" in row("ckad-1")
    # Track -> Competency -> Exercise, each heading once above its rows.
    order = ["CKA", "Manage RBAC", "cka-1", "cka-2", "Back up etcd", "cka-3", "CKAD", "Run Pods", "ckad-1"]
    assert [lines.index(row(name)) for name in order] == sorted(lines.index(row(name)) for name in order)
    assert sum(" Manage RBAC " in line for line in lines) == 1


def test_the_table_says_so_when_every_exercise_is_mastered(tmp_path, monkeypatch):
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    progress.start_attempt("ckad-1")
    progress.record_pass("ckad-1")

    text = rendered(monkeypatch, lambda: ui.show_review(
        review_entries(tracks()[1:], progress, not_mastered=True), progress, not_mastered=True,
    ))

    assert "Every exercise is Mastered" in text


def open_review(monkeypatch, cluster, progress, *keys):
    """Opens the Review screen and types the given keys, one per prompt.
    Records the Exercises it opens instead of running them."""
    answers = iter(keys)
    opened = []
    monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(answers))
    monkeypatch.setattr(ui, "clear", lambda: None)
    monkeypatch.setattr(ui, "review_screen", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(cli, "run_exercise", lambda exercise, *_a, **_k: opened.append(exercise.id))
    cli.run_review(tracks(), cluster, validator=None, progress=progress)
    return opened


def test_choosing_a_passed_exercise_opens_it_as_passed(tmp_path, monkeypatch):
    # Nothing is asked and nothing reset: a on the Exercise screen reattempts it.
    cluster = FakeCluster()
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    opened = open_review(monkeypatch, cluster, progress, "1", "b")

    assert cluster.ran == []
    assert progress.attempt_passed("cka-1")
    assert progress.attempt_hints("cka-1") > 0
    assert opened == ["cka-1"]


def test_a_passed_exercise_opened_from_review_shows_as_passed_and_runs_nothing(tmp_path, monkeypatch):
    cluster = FakeCluster()
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))
    answers = iter(["1", "b", "b"])
    screens = []
    monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(answers))
    monkeypatch.setattr(ui, "clear", lambda: None)
    monkeypatch.setattr(ui, "review_screen", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(ui, "exercise_screen", lambda exercise, **kwargs: screens.append((exercise.id, kwargs["passed"])))
    monkeypatch.setattr(ui, "show_passed_attempt", lambda *_args: screens.append("passed"))

    cli.run_review(tracks(), cluster, validator=None, progress=progress)

    assert screens == [("cka-1", True), "passed"]
    assert cluster.ran == []


def test_choosing_an_exercise_not_yet_passed_just_opens_it(tmp_path, monkeypatch):
    # There's nothing to Reattempt, and an Attempt under way keeps its work.
    cluster = FakeCluster()
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    opened = open_review(monkeypatch, cluster, progress, "3", "b")

    assert cluster.ran == []
    assert opened == ["cka-3"]


def test_numbers_follow_the_filter(tmp_path, monkeypatch):
    cluster = FakeCluster()
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    # With the filter on, cka-1 and cka-3 are left: 2 is cka-3.
    opened = open_review(monkeypatch, cluster, progress, "f", "2", "b")

    assert opened == ["cka-3"]


def test_review_and_status_share_one_rendering(tmp_path, monkeypatch):
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))
    shown = []
    monkeypatch.setattr(ui, "show_review", lambda entries, *_a, **_k: shown.append([e.exercise.id for e in entries]))

    monkeypatch.setattr(ui, "console", Console(file=io.StringIO()))
    ui.review_screen(review_entries(tracks(), progress), progress)
    cli.show_status(tracks(), progress)

    assert shown == [["cka-1", "cka-2", "cka-3", "ckad-1"]] * 2


def test_status_filters_by_track_and_by_mastery(tmp_path, monkeypatch):
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))
    shown = []
    monkeypatch.setattr(ui, "show_review", lambda entries, *_a, **_k: shown.append([e.exercise.id for e in entries]))

    assert cli.show_status(tracks(), progress, track="ckad") == 0
    assert cli.show_status(tracks(), progress, track="CKA", not_mastered=True) == 0

    assert shown == [["ckad-1"], ["cka-1", "cka-3"]]


def test_status_rejects_an_unknown_track(tmp_path, monkeypatch):
    progress = ProgressTracker(str(tmp_path / "progress.json"))

    text = rendered(monkeypatch, lambda: cli.show_status(tracks(), progress, track="nope"))

    assert cli.show_status(tracks(), progress, track="nope") != 0
    assert "nope" in text and "cka" in text and "ckad" in text


def run_status(tmp_path, *args):
    """Runs `k8s-quest.py status` as a learner would, against their saved Progress
    in a home directory of its own and with no cluster to talk to."""
    env = dict(os.environ, HOME=str(tmp_path), KUBECONFIG=str(tmp_path / "missing"), PATH="")
    return subprocess.run(
        [sys.executable, "k8s-quest.py", "status", *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=30,
    )


def test_status_prints_the_table_and_exits_without_starting_the_game(tmp_path):
    saved = tmp_path / ".k8s_learning_game" / "progress.json"
    saved.parent.mkdir()
    saved.write_text(json.dumps({
        "cka-01-rbac-t1": {"level": "mastered", "hint_level": None},
        "cka-01-rbac-t2": {"level": "assisted", "hint_level": 3},
    }))

    result = run_status(tmp_path)

    assert result.returncode == 0, result.stderr
    assert "cka-01-rbac-t1" in result.stdout and "ckad-" in result.stdout
    assert "Partial answer" in result.stdout
    # No main menu: the game didn't start.
    assert "Quit" not in result.stdout

    result = run_status(tmp_path, "--track", "cka", "--not-mastered")

    assert result.returncode == 0, result.stderr
    assert "cka-01-rbac-t2" in result.stdout
    assert "cka-01-rbac-t1" not in result.stdout
    assert "ckad-" not in result.stdout


def test_passing_an_exercise_opened_from_review_doesnt_talk_about_its_competency(tmp_path, monkeypatch):
    # Review isn't walking through a Competency, so there's no "next" or "last" exercise.
    cluster = FakeCluster()
    cluster.check_connection = lambda: True
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))
    answers = iter(["3", "c", "b"])
    asked = []
    monkeypatch.setattr(cli, "rewards", None)
    monkeypatch.setattr(ui, "console", Console(file=io.StringIO()))
    monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(answers))
    monkeypatch.setattr(ui.console, "input", lambda text, **_kwargs: asked.append(text) or "")
    monkeypatch.setattr(ui, "clear", lambda: None)
    monkeypatch.setattr(ui, "show_check_results", lambda results: True)

    class PassingValidator:
        def run_checks(self, checks):
            return []

    cli.run_review(tracks(), cluster, validator=PassingValidator(), progress=progress)

    assert progress.completion_level("cka-3") == "mastered"
    assert len(asked) == 1
    assert "competency" not in asked[0] and "next exercise" not in asked[0]


def test_the_exercise_list_shows_an_assisted_hint_level_the_way_review_does(tmp_path, monkeypatch):
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))
    rbac = tracks()[0].domains[0].competencies[0]

    text = rendered(monkeypatch, lambda: ui.exercise_menu(rbac, progress))

    assert "2 (Discovery nudge)" in text


def run_main_menu(monkeypatch, *keys, progress):
    """Runs the game's main menu with the fake Tracks and this Progress and
    types the given keys; records which screens they open."""
    answers = iter(keys)
    opened = []

    class Cluster:
        kubeconfig = None

        def __init__(self, **_kwargs):
            pass

        def current_context(self):
            return "test"

        def ensure_namespace(self, _namespace):
            pass

        def get_nodes_summary(self):
            return ""

    args = cli.argparse.Namespace(
        kubeconfig=None, reset_progress=False, content_dir="unused", no_animations=True, command=None,
    )
    monkeypatch.setattr(cli, "parse_args", lambda: args)
    monkeypatch.setattr(cli, "ProgressTracker", lambda: progress)
    monkeypatch.setattr(cli, "load_all_tracks", lambda _dir: tracks())
    monkeypatch.setattr(cli, "ClusterClient", Cluster)
    monkeypatch.setattr(cli, "start_stopped_vm", lambda *_a: False)
    monkeypatch.setattr(cli, "run_diagnostics", lambda _cluster: [])
    monkeypatch.setattr(cli, "is_connected", lambda _diag: True)
    monkeypatch.setattr(cli, "run_track", lambda track, *_a: opened.append(track.id))
    monkeypatch.setattr(cli, "run_review", lambda *_a: opened.append("review"))
    monkeypatch.setattr(ui, "diagnostics_report", lambda _diag: opened.append("cluster status"))
    monkeypatch.setattr(ui, "how_to_play", lambda _export_line: opened.append("how to play"))
    monkeypatch.setattr(ui, "console", Console(file=io.StringIO()))
    monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(answers))
    for screen in ("clear", "banner", "connection_status", "main_menu"):
        monkeypatch.setattr(ui, screen, lambda *_a, **_k: None)
    try:
        cli.main()
    except SystemExit:
        pass
    return opened


def test_review_comes_after_the_existing_main_menu_options(tmp_path, monkeypatch):
    # Tracks 1-2, then Cluster status (3) and Reset all progress (4) keep
    # their keys; Review is 5.
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    opened = run_main_menu(monkeypatch, "1", "3", "", "5", "q", progress=progress)

    assert opened == ["cka", "cluster status", "review"]


def test_the_main_menu_lists_review_after_reset_and_before_how_to_play(tmp_path, monkeypatch):
    progress = ProgressTracker(str(tmp_path / "progress.json"))

    text = rendered(monkeypatch, lambda: ui.main_menu(tracks(), progress))
    options = [line.split()[:2] for line in text.splitlines() if line.strip()]

    assert options[2:] == [["3", "Cluster"], ["4", "Reset"], ["5", "Review"], ["?", "How"], ["q", "Quit"]]
