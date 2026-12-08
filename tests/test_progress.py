"""Progress: Completion levels, Attempts and hints, persisted to a JSON file."""
import json

from game.progress import ASSISTED, MASTERED, NOT_COMPLETED, ProgressTracker


def tracker(tmp_path):
    return ProgressTracker(str(tmp_path / "progress.json"))


def test_untouched_exercise_is_not_completed(tmp_path):
    p = tracker(tmp_path)
    assert p.completion_level("ex-1") == NOT_COMPLETED
    assert not p.is_complete("ex-1")


def test_pass_without_hints_is_mastered(tmp_path):
    p = tracker(tmp_path)
    p.start_attempt("ex-1")
    assert p.record_pass("ex-1") == MASTERED
    assert p.completion_level("ex-1") == MASTERED
    assert p.best_hint_level("ex-1") is None
    assert p.is_complete("ex-1")


def test_pass_with_hints_is_assisted_with_highest_hint_level(tmp_path):
    p = tracker(tmp_path)
    p.start_attempt("ex-1")
    p.record_hint("ex-1", 1)
    p.record_hint("ex-1", 2)
    assert p.record_pass("ex-1") == ASSISTED
    assert p.completion_level("ex-1") == ASSISTED
    assert p.best_hint_level("ex-1") == 2
    assert p.is_complete("ex-1")


def test_worse_pass_never_lowers_the_level(tmp_path):
    p = tracker(tmp_path)
    p.start_attempt("ex-1")
    p.record_hint("ex-1", 1)
    p.record_pass("ex-1")
    p.reset_exercise("ex-1")
    p.record_hint("ex-1", 4)
    assert p.record_pass("ex-1") == ASSISTED
    assert p.best_hint_level("ex-1") == 1

    p.reset_exercise("ex-1")
    assert p.record_pass("ex-1") == MASTERED
    p.reset_exercise("ex-1")
    p.record_hint("ex-1", 2)
    assert p.record_pass("ex-1") == ASSISTED
    assert p.completion_level("ex-1") == MASTERED
    assert p.best_hint_level("ex-1") is None


def test_first_open_starts_an_attempt_and_says_so(tmp_path):
    p = tracker(tmp_path)
    assert p.start_attempt("ex-1") is True
    assert p.attempt_hints("ex-1") == 0
    assert not p.attempt_passed("ex-1")


def test_reopening_mid_attempt_does_not_start_a_new_one(tmp_path):
    p = tracker(tmp_path)
    p.start_attempt("ex-1")
    p.record_hint("ex-1", 1)

    reloaded = tracker(tmp_path)
    assert reloaded.start_attempt("ex-1") is False
    assert reloaded.attempt_hints("ex-1") == 1


def test_reopening_after_a_pass_does_not_start_a_new_attempt(tmp_path):
    p = tracker(tmp_path)
    p.start_attempt("ex-1")
    p.record_pass("ex-1")

    reloaded = tracker(tmp_path)
    assert reloaded.start_attempt("ex-1") is False
    assert reloaded.attempt_passed("ex-1")


def test_reset_starts_a_new_attempt_that_reopening_keeps(tmp_path):
    p = tracker(tmp_path)
    p.start_attempt("ex-1")
    p.record_hint("ex-1", 2)
    p.record_pass("ex-1")

    p.reset_exercise("ex-1")
    assert p.attempt_hints("ex-1") == 0
    assert not p.attempt_passed("ex-1")
    # The reset already started the new Attempt; re-opening continues it.
    assert tracker(tmp_path).start_attempt("ex-1") is False


def test_attempt_hints_survive_leaving_and_reloading(tmp_path):
    p = tracker(tmp_path)
    p.start_attempt("ex-1")
    p.record_hint("ex-1", 2)

    reloaded = tracker(tmp_path)
    reloaded.start_attempt("ex-1")  # re-opening the Exercise
    assert reloaded.attempt_hints("ex-1") == 2
    assert reloaded.record_pass("ex-1") == ASSISTED
    assert reloaded.best_hint_level("ex-1") == 2


def test_rechecking_a_finished_attempt_does_not_upgrade_it(tmp_path):
    p = tracker(tmp_path)
    p.start_attempt("ex-1")
    p.record_hint("ex-1", 3)
    p.record_pass("ex-1")
    assert p.attempt_passed("ex-1")

    reloaded = tracker(tmp_path)
    reloaded.start_attempt("ex-1")
    assert reloaded.record_pass("ex-1") == ASSISTED
    assert reloaded.completion_level("ex-1") == ASSISTED
    assert reloaded.best_hint_level("ex-1") == 3


def test_reset_starts_a_new_attempt_and_keeps_the_level(tmp_path):
    p = tracker(tmp_path)
    p.start_attempt("ex-1")
    p.record_hint("ex-1", 2)
    p.record_pass("ex-1")

    p.reset_exercise("ex-1")
    reloaded = tracker(tmp_path)
    assert reloaded.completion_level("ex-1") == ASSISTED
    assert reloaded.best_hint_level("ex-1") == 2
    assert reloaded.attempt_hints("ex-1") == 0
    assert not reloaded.attempt_passed("ex-1")
    assert reloaded.record_pass("ex-1") == MASTERED
    assert reloaded.completion_level("ex-1") == MASTERED


def test_old_complete_entries_load_as_assisted_with_a_finished_attempt(tmp_path):
    path = tmp_path / "progress.json"
    path.write_text(json.dumps({"ex-1": {"complete": True, "completed_at": "2025-01-01T00:00:00+00:00"}}))
    p = ProgressTracker(str(path))
    assert p.completion_level("ex-1") == ASSISTED
    assert p.best_hint_level("ex-1") is None
    assert p.is_complete("ex-1")

    # Re-opening and re-checking (the resources still exist) must not promote it.
    p.start_attempt("ex-1")
    assert p.attempt_passed("ex-1")
    p.record_pass("ex-1")
    assert p.completion_level("ex-1") == ASSISTED


def test_level_counts_for_menus(tmp_path):
    p = tracker(tmp_path)
    p.record_pass("mastered")
    p.record_hint("assisted", 1)
    p.record_pass("assisted")
    p.start_attempt("opened")
    ids = ["mastered", "assisted", "opened", "untouched"]
    counts = p.level_counts(ids)
    assert (counts.completed, counts.mastered, counts.total) == (2, 1, 4)
    assert p.stats(ids) == (2, 4)


# --- The Story --------------------------------------------------------------


def test_the_story_starts_at_the_beginning_with_no_chapters_recorded(tmp_path):
    p = tracker(tmp_path)
    assert p.story_reached() == 0
    assert p.chapter("ex-1") is None


def test_chapters_and_the_storys_place_persist_across_sessions(tmp_path):
    p = tracker(tmp_path)
    p.record_chapter("ex-1", 1, reached=1)
    p.record_chapter("ex-2", 2, reached=2)
    p.record_chapter("ex-3", 1)  # past the last Chapter: an earlier one, the Story stays put

    reloaded = tracker(tmp_path)
    assert [reloaded.chapter(e) for e in ("ex-1", "ex-2", "ex-3")] == [1, 2, 1]
    assert reloaded.story_reached() == 2
    stored = json.loads((tmp_path / "progress.json").read_text())["_story"]
    assert stored == {"reached": 2, "chapters": {"ex-1": 1, "ex-2": 2, "ex-3": 1}}


def test_the_story_is_not_an_exercise(tmp_path):
    p = tracker(tmp_path)
    p.record_pass("ex-1")
    p.record_chapter("ex-1", 1, reached=1)
    reloaded = tracker(tmp_path)
    assert reloaded.completion_level("_story") == NOT_COMPLETED
    assert reloaded.completion_level("ex-1") == MASTERED


def test_an_exercise_reset_keeps_its_chapter(tmp_path):
    p = tracker(tmp_path)
    p.record_pass("ex-1")
    p.record_chapter("ex-1", 1, reached=1)
    p.reset_exercise("ex-1")
    assert p.chapter("ex-1") == 1
    assert p.story_reached() == 1


def test_clearing_exercises_progress_keeps_the_story_and_their_chapters(tmp_path):
    # The Progress half of a Track reset.
    p = tracker(tmp_path)
    for n, ex in enumerate(("ex-1", "ex-2"), start=1):
        p.record_pass(ex)
        p.record_chapter(ex, n, reached=n)
    p.clear_exercises(["ex-1", "ex-2"])

    reloaded = tracker(tmp_path)
    assert reloaded.completion_level("ex-1") == NOT_COMPLETED
    assert reloaded.start_attempt("ex-1") is True  # starts over from the starting state
    assert (reloaded.chapter("ex-1"), reloaded.chapter("ex-2")) == (1, 2)
    assert reloaded.story_reached() == 2


def test_a_full_reset_clears_the_story(tmp_path):
    p = tracker(tmp_path)
    p.record_pass("ex-1")
    p.record_chapter("ex-1", 1, reached=1)
    p.reset_all()

    reloaded = tracker(tmp_path)
    assert reloaded.chapter("ex-1") is None
    assert reloaded.story_reached() == 0


def test_progress_keeps_the_storys_record(tmp_path):
    from game.rewards import BIG, ENDINGS, POOR, Placement, Scene, Story

    def chapter(n):
        dot = (Placement("dot", 0, 0),)
        return Scene(
            name=f"ch{n}", theme="quest", sprites={"dot": [["#ffd43b"]]},
            opening=[dot], endings={ending: [dot] for ending in ENDINGS}, chapter=n,
        )

    story = Story([chapter(1), chapter(2)])
    p = tracker(tmp_path)
    assert story.pick("ex-1", BIG, p).scene.chapter == 1
    assert story.pick("ex-2", BIG, p).scene.chapter == 2
    assert story.pick("ex-1", POOR, tracker(tmp_path)).scene.chapter == 1


def test_the_current_attempts_completion_level(tmp_path):
    p = tracker(tmp_path)
    p.start_attempt("ex-1")
    assert p.attempt_level("ex-1") == NOT_COMPLETED
    p.record_hint("ex-1", 1)
    p.record_pass("ex-1")
    assert p.attempt_level("ex-1") == ASSISTED
    p.reset_exercise("ex-1")
    p.record_pass("ex-1")
    assert p.attempt_level("ex-1") == MASTERED
    # The Attempt's own level, not the best so far.
    p.reset_exercise("ex-1")
    assert p.attempt_level("ex-1") == NOT_COMPLETED
    assert p.completion_level("ex-1") == MASTERED


def test_a_migrated_attempt_keeps_its_assisted_level(tmp_path):
    path = tmp_path / "progress.json"
    path.write_text(json.dumps({"ex-1": {"complete": True}}))
    assert ProgressTracker(str(path)).attempt_level("ex-1") == ASSISTED
