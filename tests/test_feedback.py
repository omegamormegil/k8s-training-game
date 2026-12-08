"""Feedback: an optional note on an Exercise, appended to a local Markdown
file, left from the Exercise screen or the prompt after a pass."""
from datetime import datetime, timezone

import main
from game import __version__, ui
from game.feedback import FeedbackLog
from game.models import Competency, Domain, Exercise, Track
from game.progress import ProgressTracker

NOW = datetime(2026, 12, 8, 14, 3, tzinfo=timezone.utc)

EXERCISE = Exercise(id="ex-1", prompt="Fix it.", hints=["a", "b", "c", "d"], needs_no_cleanup=True)
TRACK = Track(id="cka", name="CKA", domains=[
    Domain(id="d", title="Storage", competencies=[Competency(id="c", title="Back up etcd", exercises=[EXERCISE])]),
])


def log(tmp_path):
    return FeedbackLog(str(tmp_path / "feedback.md"), tracks=[TRACK])


def test_an_entry_names_the_exercise_its_attempt_and_the_game_version(tmp_path):
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    progress.start_attempt("ex-1")
    progress.record_hint("ex-1", 2)
    progress.record_pass("ex-1")
    feedback = log(tmp_path)

    path = feedback.record(EXERCISE, progress, rating=2, comment="The check is flaky.", now=NOW)

    assert path == str(tmp_path / "feedback.md")
    assert (tmp_path / "feedback.md").read_text() == (
        "## Feedback on ex-1\n"
        "\n"
        "- **When:** 2026-12-08 14:03 UTC\n"
        "- **Track:** CKA\n"
        "- **Competency:** Back up etcd\n"
        "- **Exercise:** ex-1\n"
        "- **Attempt:** passed, Assisted\n"
        "- **Hint level:** 2 (Discovery nudge)\n"
        f"- **Version:** {__version__}\n"
        "- **Rating:** 2/5\n"
        "\n"
        "> The check is flaky.\n"
        "\n"
    )


def test_an_attempt_not_yet_passed_without_hints_or_a_rating(tmp_path):
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    progress.start_attempt("ex-1")

    log(tmp_path).record(EXERCISE, progress, rating=None, comment="Unclear prompt.", now=NOW)

    text = (tmp_path / "feedback.md").read_text()
    assert "- **Attempt:** not passed, Not completed\n" in text
    assert "- **Hint level:** none\n" in text
    assert "- **Rating:** none\n" in text


def test_a_mastered_attempt(tmp_path):
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    progress.start_attempt("ex-1")
    progress.record_pass("ex-1")

    log(tmp_path).record(EXERCISE, progress, rating=5, comment="Great.", now=NOW)

    assert "- **Attempt:** passed, Mastered\n" in (tmp_path / "feedback.md").read_text()


def test_entries_are_appended_and_the_folder_is_made(tmp_path):
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    feedback = FeedbackLog(str(tmp_path / "new" / "feedback.md"), tracks=[TRACK])

    feedback.record(EXERCISE, progress, rating=None, comment="First.", now=NOW)
    feedback.record(EXERCISE, progress, rating=None, comment="Second.", now=NOW)

    text = (tmp_path / "new" / "feedback.md").read_text()
    assert text.count("## Feedback on ex-1") == 2
    assert text.index("> First.") < text.index("> Second.")


def test_an_exercise_outside_the_tracks_is_still_recorded(tmp_path):
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    FeedbackLog(str(tmp_path / "feedback.md")).record(
        Exercise(id="ex-9", prompt="?"), progress, rating=None, comment="Hm.", now=NOW
    )
    text = (tmp_path / "feedback.md").read_text()
    assert "- **Track:** unknown\n" in text
    assert "- **Competency:** unknown\n" in text


def test_the_feedback_file_sits_next_to_progress():
    from game import feedback, progress
    import os

    assert feedback.DEFAULT_PATH == os.path.join(os.path.dirname(progress.DEFAULT_PATH), "feedback.md")


def test_a_full_reset_leaves_feedback_alone(tmp_path):
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    log(tmp_path).record(EXERCISE, progress, rating=None, comment="Keep me.", now=NOW)

    progress.reset_all()

    assert "> Keep me." in (tmp_path / "feedback.md").read_text()


# --- In play ---------------------------------------------------------------

class FakeCluster:
    def run_commands(self, commands):
        pass

    def check_connection(self):
        return True


class PassingValidator:
    def run_checks(self, checks):
        return []


def play(monkeypatch, tmp_path, keys, feedback_answers, next_answers=()):
    """Opens the Exercise and types keys at its prompts; feedback_answers are
    what ui.ask_feedback returns each time it's asked, and next_answers the
    keys typed at the prompt after a pass. Returns run_exercise's result, the
    feedback file's path and what was shown with ui.info."""
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    keys, feedback_answers, next_answers = iter(keys), iter(feedback_answers), iter(next_answers)
    shown = []
    monkeypatch.setattr(main, "feedback", log(tmp_path))
    monkeypatch.setattr(main, "rewards", None)
    monkeypatch.setattr(ui, "prompt", lambda *_args, **_kwargs: next(keys))
    monkeypatch.setattr(ui, "prompt_next_exercise", lambda has_next: next(next_answers))
    monkeypatch.setattr(ui, "ask_feedback", lambda: next(feedback_answers))
    monkeypatch.setattr(ui, "show_check_results", lambda results: True)
    monkeypatch.setattr(ui, "clear", lambda: None)
    monkeypatch.setattr(ui, "info", shown.append)
    result = main.run_exercise(EXERCISE, FakeCluster(), PassingValidator(), progress, has_next=True)
    return result, tmp_path / "feedback.md", shown


def test_feedback_from_the_exercise_screen_without_passing(tmp_path, monkeypatch):
    result, path, shown = play(monkeypatch, tmp_path, ["f", "", "b"], [(3, "Too hard.")])

    assert result is None
    assert "> Too hard." in path.read_text()
    assert "- **Attempt:** not passed, Not completed\n" in path.read_text()
    assert shown == [f"Thanks — saved to {path}"]


def test_feedback_after_a_pass_returns_to_the_same_prompt(tmp_path, monkeypatch):
    result, path, shown = play(monkeypatch, tmp_path, ["c"], [(None, "Nice one.")], ["f", "n"])

    # The learner still chooses Next (or Back) after leaving feedback.
    assert result == "next"
    assert "- **Attempt:** passed, Mastered\n" in path.read_text()
    assert shown == [f"Thanks — saved to {path}"]


def test_an_empty_comment_cancels_and_writes_nothing(tmp_path, monkeypatch):
    result, path, _ = play(monkeypatch, tmp_path, ["c"], [None], ["f", "b"])

    assert result is None
    assert not path.exists()


def test_players_who_ignore_feedback_see_no_change(tmp_path, monkeypatch):
    result, path, _ = play(monkeypatch, tmp_path, ["c"], [], ["n"])

    assert result == "next"
    assert not path.exists()


# --- Asking ----------------------------------------------------------------

def test_ask_feedback_takes_a_one_key_rating_then_a_comment(monkeypatch):
    monkeypatch.setattr(ui, "read_key", lambda text: "4")
    monkeypatch.setattr(ui.console, "input", lambda *_args, **_kwargs: "  Hint 3 gives it away.  ")
    assert ui.ask_feedback() == (4, "Hint 3 gives it away.")


def test_any_other_key_skips_the_rating(monkeypatch):
    monkeypatch.setattr(ui, "read_key", lambda text: "\n")
    monkeypatch.setattr(ui.console, "input", lambda *_args, **_kwargs: "Fine.")
    assert ui.ask_feedback() == (None, "Fine.")


def test_an_empty_comment_cancels(monkeypatch):
    monkeypatch.setattr(ui, "read_key", lambda text: "5")
    monkeypatch.setattr(ui.console, "input", lambda *_args, **_kwargs: "   ")
    assert ui.ask_feedback() is None


def test_the_prompt_after_a_pass_and_the_exercise_screen_offer_f(monkeypatch):
    asked = []
    monkeypatch.setattr(ui.console, "input", lambda text: asked.append(text) or "")
    for has_next in (None, True, False):
        ui.prompt_next_exercise(has_next)
    assert all("[bold]f[/bold] to leave feedback on this exercise" in text for text in asked)

    with ui.console.capture() as captured:
        ui.exercise_screen(EXERCISE)
    assert "feedback" in captured.get()
