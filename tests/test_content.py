"""Content checks: every Exercise in content/ must be well-formed."""
import os

import yaml

from game.content_loader import find_content_problems, load_all_modules

CONTENT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content")


def test_bundled_content_has_no_problems():
    modules = load_all_modules(CONTENT_DIR)
    assert {m.exam for m in modules} == {"CKA", "CKAD"}, "a Track's content failed to load"
    assert find_content_problems(modules) == []


GOOD_HINTS = ["concept", "discovery nudge", "partial answer", "full answer"]
GOOD_CHECK = {"type": "resource_exists", "kind": "pod", "name": "web", "namespace": "game-lab"}


def exercise(exercise_id, prompt="Do the thing.", hints=tuple(GOOD_HINTS), checks=(GOOD_CHECK,)):
    return {"id": exercise_id, "prompt": prompt, "hints": list(hints), "checks": list(checks)}


def load_fixture(tmp_path, *exercises):
    """Write one Domain file containing the given Exercises and load it."""
    domain = {
        "id": "fixture-domain",
        "title": "Fixture",
        "exam": "CKA",
        "weight": 10,
        "objectives": [{"id": "fixture-competency", "title": "Fixture", "tasks": list(exercises)}],
    }
    (tmp_path / "fixture.yaml").write_text(yaml.safe_dump(domain))
    return load_all_modules(str(tmp_path))


def test_reports_duplicate_exercise_ids(tmp_path):
    modules = load_fixture(tmp_path, exercise("dup"), exercise("dup"))
    assert find_content_problems(modules) == ["dup: id is used by more than one Exercise"]


def test_reports_exercise_without_exactly_four_hints(tmp_path):
    modules = load_fixture(tmp_path, exercise("too-few", hints=GOOD_HINTS[:3]), exercise("too-many", hints=GOOD_HINTS + ["extra"]))
    assert find_content_problems(modules) == [
        "too-few: has 3 hints, expected 4 (the Hint ladder)",
        "too-many: has 5 hints, expected 4 (the Hint ladder)",
    ]


def test_reports_unknown_check_type(tmp_path):
    modules = load_fixture(tmp_path, exercise("typo", checks=[{"type": "resource_exsts", "kind": "pod", "name": "web"}]))
    assert find_content_problems(modules) == ["typo: unknown check type 'resource_exsts'"]


def test_reports_exercise_with_no_checks(tmp_path):
    modules = load_fixture(tmp_path, exercise("ungraded", checks=[]))
    assert find_content_problems(modules) == ["ungraded: has no checks, so it can never be graded"]


def test_reports_exercise_with_empty_prompt(tmp_path):
    modules = load_fixture(tmp_path, exercise("silent", prompt="   "))
    assert find_content_problems(modules) == ["silent: has an empty prompt"]
