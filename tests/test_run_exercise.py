"""The Exercise loop: setup runs only when an Exercise starts from its starting
state."""
import os

import pytest

from game import cli
from game import ui
from game.cluster import ClusterClient
from game.content_loader import load_all_tracks
from game.models import Exercise
from game.validator import CheckResult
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
    cli.run_exercise(exercise, cluster, validator=None, progress=progress)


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


def test_reattempt_starts_straight_away_and_sets_up_a_fresh_attempt(tmp_path, monkeypatch):
    # No y/n question and no Enter: a, then the next prompt is the Exercise's.
    exercise = Exercise(id="ex-1", prompt="Fix it.", setup=["apply broken"], cleanup=["delete broken"])
    cluster = FakeCluster()
    progress = passed_with_hints(tmp_path, monkeypatch, exercise, cluster)
    monkeypatch.setattr(ui.console, "input", lambda *_a, **_k: pytest.fail("asked a question"))

    open_exercise(monkeypatch, exercise, cluster, progress, "a", "b")

    assert cluster.ran == ["apply broken", "delete broken", "apply broken"]
    assert progress.attempt_hints("ex-1") == 0
    assert not progress.attempt_passed("ex-1")
    # The best Completion level so far is kept.
    assert progress.completion_level("ex-1") == "assisted"
    assert progress.best_hint_level("ex-1") == 2


def test_nothing_to_reattempt_before_the_attempt_passes(tmp_path, monkeypatch):
    exercise = Exercise(id="ex-1", prompt="Fix it.", setup=["apply broken"], cleanup=["delete broken"])
    cluster = FakeCluster()
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    open_exercise(monkeypatch, exercise, cluster, progress, "b")
    progress.record_hint("ex-1", 1)

    open_exercise(monkeypatch, exercise, cluster, progress, "a", "b")

    assert cluster.ran == ["apply broken"]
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
    monkeypatch.setattr(cli, "rewards", Story([chapter(1), chapter(2), chapter(3)]))
    monkeypatch.setattr(ui, "play_reward", lambda reward: played.append((reward.scene.chapter, reward.ending)))
    monkeypatch.setattr(ui, "show_check_results", lambda results: True)
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    first = Exercise(id="ex-1", prompt="Fix it.", hints=["a", "b", "c", "d"])
    second = Exercise(id="ex-2", prompt="Fix that.")

    def play(exercise, *keys):
        answers = iter(keys)
        monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(answers))
        monkeypatch.setattr(ui, "prompt_next_exercise", lambda has_next: next(answers))
        monkeypatch.setattr(ui, "clear", lambda: None)
        cli.run_exercise(exercise, cluster, validator=PassingValidator(), progress=progress)

    play(first, "c", "b")  # first completion: Chapter 1, Mastered: the Big success
    play(second, "c", "b")  # Chapter 2
    play(first, "c", "b")  # re-checking a finished Attempt plays nothing
    play(first, "a", "h", "", "h", "", "c", "b")  # Reattempt with 2 hints: Chapter 1 again, the Moderate success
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
        cli.set_up(Exercise(id="ex-1", prompt="Fix it.", setup=["apply"]), cluster)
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
    exercise = next(e for t in load_all_tracks(cli.CONTENT_DIR) for e in t.all_exercises() if e.id == "ckad-03-top-t1")

    with ui.console.capture() as captured:
        cli.set_up(exercise, ClusterClient())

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
    monkeypatch.setattr(cli, "rewards", None)
    cli.run_exercise(exercise, cluster, validator=PassingValidator(), progress=progress)
    return list(answers)


def test_the_exercise_screen_says_to_run_commands_in_another_terminal_then_check():
    with ui.console.capture() as captured:
        ui.exercise_screen(Exercise(id="web", prompt="Create a Deployment."))

    assert "Run your kubectl commands in another terminal, then press c to check." in captured.get()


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


class Screens:
    """Plays an Exercise with the terminal recorded: the keys are typed one
    per prompt, and `at_prompt` holds what was on screen (since the last
    clear) each time the loop asked for a key."""

    def __init__(self, monkeypatch, tmp_path, exercise, passes=True):
        import io
        from rich.console import Console

        self.out = io.StringIO()
        monkeypatch.setattr(ui, "console", Console(file=self.out, width=100, force_terminal=False))
        self.at_prompt = []
        self.prompts = 0
        self.exercise = exercise
        self.progress = ProgressTracker(str(tmp_path / "progress.json"))
        self.cluster = FakeCluster()
        self.cluster.check_connection = lambda: True
        self.monkeypatch = monkeypatch
        result = CheckResult(passed=passes, message="the pod is missing")
        self.validator = type("V", (), {"run_checks": lambda _self, checks: [result]})()
        monkeypatch.setattr(cli, "rewards", None)
        monkeypatch.setattr(ui, "clear", lambda: self.out.write("\0CLEAR\0"))

    def play(self, *keys):
        answers = iter(keys)

        def prompt(*_args, **_kwargs):
            self.prompts += 1
            self.at_prompt.append(self.out.getvalue().split("\0CLEAR\0")[-1])
            return next(answers)

        self.monkeypatch.setattr(ui, "prompt", prompt)
        self.monkeypatch.setattr(ui, "prompt_next_exercise", lambda has_next: next(answers))
        cli.run_exercise(self.exercise, self.cluster, self.validator, self.progress)
        return list(answers)


HINTS = ["first hint", "second hint", "third hint", "fourth hint"]


def hinted(monkeypatch, tmp_path):
    exercise = Exercise(id="ex-1", prompt="Fix it.", hints=HINTS, setup=["apply"], cleanup=["delete"])
    return Screens(monkeypatch, tmp_path, exercise)


def test_a_hint_goes_straight_back_to_the_prompt_without_enter(tmp_path, monkeypatch):
    screens = hinted(monkeypatch, tmp_path)
    leftover = screens.play("h", "b")
    # Two prompts: the first screen, and the screen after h. No Enter between.
    assert screens.prompts == 2
    assert leftover == []
    assert screens.progress.attempt_hints("ex-1") == 1


def test_the_screen_keeps_every_revealed_hint_in_order(tmp_path, monkeypatch):
    screens = hinted(monkeypatch, tmp_path)
    screens.play("h", "h", "b")
    first, after_one, after_two = screens.at_prompt
    assert "Hint 1/4" not in first
    assert "Hint 1/4: first hint" in after_one and "Hint 2/4" not in after_one
    assert after_two.index("Hint 1/4: first hint") < after_two.index("Hint 2/4: second hint")
    assert "third hint" not in after_two


def test_hints_stay_on_screen_after_leaving_and_reopening(tmp_path, monkeypatch):
    screens = hinted(monkeypatch, tmp_path)
    screens.play("h", "b")
    screens.play("b")
    assert "Hint 1/4: first hint" in screens.at_prompt[-1]


def test_multi_line_hints_keep_their_line_breaks(tmp_path, monkeypatch):
    exercise = Exercise(id="ex-1", prompt="Fix it.", hints=["a", "kind: Pod\nmetadata:\n  name: x", "c", "d"])
    screens = Screens(monkeypatch, tmp_path, exercise)
    screens.play("h", "h", "b")
    assert "Hint 2/4: kind: Pod\nmetadata:\n  name: x" in screens.at_prompt[-1]


def test_the_legend_offers_the_next_hint_then_says_all_are_shown(tmp_path, monkeypatch):
    screens = hinted(monkeypatch, tmp_path)
    screens.play("h", "h", "h", "h", "h", "b")
    legends = screens.at_prompt
    assert "h next hint (1/4)" in legends[0]
    assert "h next hint (2/4)" in legends[1]
    assert "h next hint (4/4)" in legends[3]
    assert "h hints: all 4 shown" in legends[4]
    # A further h just redraws the screen, with the same four hints.
    assert "h hints: all 4 shown" in legends[5]
    assert screens.progress.attempt_hints("ex-1") == 4
    assert legends[5].count("Hint 4/4") == 1


def test_hints_come_below_the_docs_and_above_the_key_legend(tmp_path, monkeypatch):
    from game.models import DocLink

    exercise = Exercise(
        id="ex-1", prompt="Fix it.", hints=HINTS, docs=[DocLink(url="https://example.test/docs", title="The docs")]
    )
    screens = Screens(monkeypatch, tmp_path, exercise)
    screens.play("h", "b")
    screen = screens.at_prompt[1]
    assert screen.index("Fix it.") < screen.index("example.test/docs") < screen.index("Hint 1/4") < screen.index("check")


def test_a_reset_starts_a_new_attempt_with_no_hints_on_screen(tmp_path, monkeypatch):
    screens = hinted(monkeypatch, tmp_path)
    screens.play("h", "h", "r", "", "b")
    assert "Hint 2/4" in screens.at_prompt[2]
    assert "Hint 1/4" not in screens.at_prompt[-1]
    assert "h next hint (1/4)" in screens.at_prompt[-1]


def test_a_reattempt_starts_a_new_attempt_with_no_hints_on_screen(tmp_path, monkeypatch):
    screens = hinted(monkeypatch, tmp_path)
    screens.progress.start_attempt("ex-1")
    screens.progress.record_hint("ex-1", 2)
    screens.progress.record_pass("ex-1")
    assert screens.play("a", "b") == []
    assert "Hint 1/4" not in screens.at_prompt[-1]
    assert "h next hint (1/4)" in screens.at_prompt[-1]
    # The notice stays on the Exercise screen; no Enter was needed.
    assert "Reattempt started" in screens.at_prompt[-1]
    assert screens.prompts == 2


def test_a_at_the_completion_prompt_reopens_the_exercise_with_the_notice(tmp_path, monkeypatch):
    screens = Screens(monkeypatch, tmp_path, Exercise(id="ex-1", prompt="Fix it.", hints=HINTS))
    monkeypatch.setattr(ui.console, "input", lambda *_a, **_k: pytest.fail("asked a question"))

    # c passes, a at "Exercise complete!", then b on the reopened Exercise.
    assert screens.play("c", "a", "b") == []

    assert "Reattempt started" in screens.at_prompt[-1]
    assert not screens.progress.attempt_passed("ex-1")


def test_a_reattempt_whose_setup_has_problems_waits_for_enter_to_show_them(tmp_path, monkeypatch):
    exercise = Exercise(id="ex-1", prompt="Fix it.", setup=["apply broken"], cleanup=["delete broken"])
    cluster = FakeCluster()
    progress = passed_with_hints(tmp_path, monkeypatch, exercise, cluster)
    cluster.problems = ["warning: image not found"]

    open_exercise(monkeypatch, exercise, cluster, progress, "a", "", "b")

    assert cluster.ran == ["apply broken", "delete broken", "apply broken"]


def test_a_failed_check_stays_on_screen_with_the_hints_until_the_next_action(tmp_path, monkeypatch):
    screens = Screens(monkeypatch, tmp_path, Exercise(id="ex-1", prompt="Fix it.", hints=HINTS), passes=False)
    screens.play("h", "c", "h", "b")
    after_check, after_next_hint = screens.at_prompt[2], screens.at_prompt[3]
    assert "Hint 1/4: first hint" in after_check
    assert "the pod is missing" in after_check and "Not quite yet" in after_check
    # No Enter was needed: the prompt right after the check is the next action.
    assert screens.prompts == 4
    # The next action starts a fresh screen without the old results.
    assert "the pod is missing" not in after_next_hint
    assert "Hint 2/4: second hint" in after_next_hint


def test_lost_contact_still_stops_on_enter_so_diagnostics_can_be_read(tmp_path, monkeypatch):
    screens = hinted(monkeypatch, tmp_path)
    screens.cluster.check_connection = lambda: False
    monkeypatch.setattr(cli, "run_diagnostics", lambda cluster: [])
    monkeypatch.setattr(ui, "diagnostics_report", lambda report: None)
    leftover = screens.play("c", "", "b")
    assert leftover == []
    assert screens.prompts == 3


def test_a_warning_for_a_mistyped_key_does_not_wait_for_enter(tmp_path, monkeypatch):
    screens = hinted(monkeypatch, tmp_path)
    leftover = screens.play("zzz", "b")
    assert leftover == []
    assert screens.prompts == 2
    assert "Unrecognized command: zzz" in screens.at_prompt[1]


# ---- Variants (docs/adr/0003) ------------------------------------------------

class RecordingValidator:
    """Passes every check, remembering which checks it was asked to run."""

    def __init__(self):
        self.graded = []

    def run_checks(self, checks):
        self.graded.append([check["name"] for check in checks])
        return []


def varied_exercise():
    return Exercise(
        id="ex-v", prompt="Create a Pod named `{{name}}`.",
        setup=["setup {{name}}"], cleanup=["delete {{name}}"],
        checks=[{"type": "resource_exists", "kind": "pod", "name": "{{name}}"}],
        variants=[{"name": "web"}, {"name": "shop"}, {"name": "blog"}],
    )


def play_variant(monkeypatch, exercise, cluster, progress, validator, *keys):
    """Plays the Exercise, typing the given keys; a check passes and returns
    to the exercise list."""
    cluster.check_connection = lambda: True
    answers = iter(keys)
    monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(answers))
    monkeypatch.setattr(ui, "prompt_next_exercise", lambda has_next: next(answers))
    monkeypatch.setattr(ui, "clear", lambda: None)
    monkeypatch.setattr(ui, "show_check_results", lambda results: True)
    monkeypatch.setattr(cli, "rewards", None)
    cli.run_exercise(exercise, cluster, validator=validator, progress=progress)


def test_the_first_attempt_plays_the_first_variant(tmp_path, monkeypatch):
    cluster, validator = FakeCluster(), RecordingValidator()
    progress = ProgressTracker(str(tmp_path / "progress.json"))

    play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "c", "b")

    assert cluster.ran == ["setup web"]
    assert validator.graded == [["web"]]


def test_a_reattempt_cleans_up_the_old_variant_and_plays_the_next(tmp_path, monkeypatch):
    cluster, validator = FakeCluster(), RecordingValidator()
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "c", "b")

    play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "a", "c", "b")

    assert cluster.ran == ["setup web", "delete web", "setup shop"]
    assert validator.graded[-1] == ["shop"]


def test_reattempts_go_through_the_variants_in_order_and_wrap_round(tmp_path, monkeypatch):
    cluster, validator = FakeCluster(), RecordingValidator()
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "c", "b")

    for _ in range(3):
        play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "a", "c", "b")

    assert [names[0] for names in validator.graded] == ["web", "shop", "blog", "web"]


def test_an_exercise_reset_keeps_the_variant(tmp_path, monkeypatch):
    cluster, validator = FakeCluster(), RecordingValidator()
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "c", "b")
    play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "a", "b")  # now on shop

    play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "r", "", "c", "b")

    assert cluster.ran[-2:] == ["delete shop", "setup shop"]
    assert validator.graded[-1] == ["shop"]


def test_the_variant_is_kept_across_leaving_and_reopening(tmp_path, monkeypatch):
    cluster, validator = FakeCluster(), RecordingValidator()
    path = str(tmp_path / "progress.json")
    play_variant(monkeypatch, varied_exercise(), cluster, ProgressTracker(path), validator, "c", "b")
    play_variant(monkeypatch, varied_exercise(), cluster, ProgressTracker(path), validator, "a", "b")

    play_variant(monkeypatch, varied_exercise(), cluster, ProgressTracker(path), validator, "c", "b")

    assert validator.graded[-1] == ["shop"]


def test_the_screen_shows_the_current_variant(tmp_path, monkeypatch):
    cluster, validator = FakeCluster(), RecordingValidator()
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    shown = []
    monkeypatch.setattr(ui, "exercise_screen", lambda exercise, **_kwargs: shown.append(exercise.prompt))
    play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "c", "b")

    play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "a", "b")

    assert shown[-1] == "Create a Pod named `shop`."


def test_a_track_reset_cleans_up_each_exercises_current_variant_and_starts_over(tmp_path, monkeypatch):
    from game.models import Competency, Domain, Track

    cluster, validator = FakeCluster(), RecordingValidator()
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    exercise = varied_exercise()
    track = Track(id="t", name="T", domains=[Domain(id="d", title="D", competencies=[
        Competency(id="c", title="C", exercises=[exercise])])])
    play_variant(monkeypatch, exercise, cluster, progress, validator, "c", "b")
    play_variant(monkeypatch, exercise, cluster, progress, validator, "a", "b")  # now on shop

    assert cli.reset_track(track, cluster, progress)

    assert cluster.ran[-1] == "delete shop"
    play_variant(monkeypatch, exercise, cluster, progress, validator, "c", "b")
    assert cluster.ran[-1] == "setup web"


def test_a_at_the_completion_prompt_reattempts_on_the_next_variant(tmp_path, monkeypatch):
    cluster, validator = FakeCluster(), RecordingValidator()
    progress = ProgressTracker(str(tmp_path / "progress.json"))

    # Pass, choose a at "Exercise complete!", pass the Reattempt, then go back.
    play_variant(monkeypatch, varied_exercise(), cluster, progress, validator, "c", "a", "c", "b")

    assert cluster.ran == ["setup web", "delete web", "setup shop"]
    assert validator.graded == [["web"], ["shop"]]
    assert progress.attempt_passed("ex-v")


@pytest.mark.parametrize("has_next", [True, False, None])
def test_every_completion_prompt_offers_a_to_try_again(monkeypatch, has_next):
    from rich.text import Text

    asked = []
    monkeypatch.setattr(ui.console, "input", lambda text, **_kwargs: asked.append(Text.from_markup(text).plain) or "")

    ui.prompt_next_exercise(has_next)

    assert "a to try it again" in asked[0]
