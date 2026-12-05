"""Content checks: every Exercise in content/ must be well-formed."""
import os

import yaml

from game.content_loader import find_content_problems, load_all_domains

CONTENT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content")


def test_bundled_content_has_no_problems():
    domains = load_all_domains(CONTENT_DIR)
    assert {d.exam for d in domains} == {"CKA", "CKAD"}, "a Track's content failed to load"
    assert find_content_problems(domains) == []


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
        "competencies": [{"id": "fixture-competency", "title": "Fixture", "exercises": list(exercises)}],
    }
    (tmp_path / "fixture.yaml").write_text(yaml.safe_dump(domain))
    return load_all_domains(str(tmp_path))


def test_reports_duplicate_exercise_ids(tmp_path):
    domains = load_fixture(tmp_path, exercise("dup"), exercise("dup"))
    assert find_content_problems(domains) == ["dup: id is used by more than one Exercise"]


def test_reports_exercise_without_exactly_four_hints(tmp_path):
    domains = load_fixture(tmp_path, exercise("too-few", hints=GOOD_HINTS[:3]), exercise("too-many", hints=GOOD_HINTS + ["extra"]))
    assert find_content_problems(domains) == [
        "too-few: has 3 hints, expected 4 (the Hint ladder)",
        "too-many: has 5 hints, expected 4 (the Hint ladder)",
    ]


def test_reports_unknown_check_type(tmp_path):
    domains = load_fixture(tmp_path, exercise("typo", checks=[{"type": "resource_exsts", "kind": "pod", "name": "web"}]))
    assert find_content_problems(domains) == ["typo: unknown check type 'resource_exsts'"]


def test_reports_exercise_with_no_checks(tmp_path):
    domains = load_fixture(tmp_path, exercise("ungraded", checks=[]))
    assert find_content_problems(domains) == ["ungraded: has no checks, so it can never be graded"]


def test_reports_exercise_with_empty_prompt(tmp_path):
    domains = load_fixture(tmp_path, exercise("silent", prompt="   "))
    assert find_content_problems(domains) == ["silent: has an empty prompt"]


def test_reports_domain_with_no_competencies(tmp_path):
    # e.g. a file still using the old 'objectives:' / 'tasks:' keys
    old_format = {"id": "old-domain", "title": "Old", "exam": "CKA", "weight": 10,
                  "objectives": [{"id": "o", "title": "O", "tasks": [exercise("lost")]}]}
    (tmp_path / "old.yaml").write_text(yaml.safe_dump(old_format))
    domains = load_all_domains(str(tmp_path))
    assert find_content_problems(domains) == ["old-domain: has no Competencies (check it uses 'competencies:' and 'exercises:')"]
