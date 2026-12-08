"""Content checks: every Track and Exercise in content/ must be well-formed."""
import os

import pytest
import yaml

from game.content_loader import find_content_problems, load_all_tracks

CONTENT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content")


def test_bundled_content_has_no_problems():
    tracks = load_all_tracks(CONTENT_DIR)
    assert {t.name for t in tracks} == {"CKA", "CKAD"}, "a Track's content failed to load"
    assert all(t.follows_exam and t.domains for t in tracks)
    assert find_content_problems(tracks) == []


GOOD_HINTS = ["concept", "discovery nudge", "partial answer", "full answer"]
GOOD_CHECK = {"type": "resource_exists", "kind": "pod", "name": "web", "namespace": "game-lab"}
GOOD_CLEANUP = ["kubectl delete pod web -n game-lab --ignore-not-found"]
EXAM_TRACK = {"name": "Fixture", "description": "A fixture Track", "follows_exam": True}


def exercise(exercise_id, prompt="Do the thing.", hints=tuple(GOOD_HINTS), checks=(GOOD_CHECK,), cleanup=tuple(GOOD_CLEANUP)):
    data = {"id": exercise_id, "prompt": prompt, "hints": list(hints), "checks": list(checks)}
    if cleanup is not None:
        data["cleanup"] = cleanup if isinstance(cleanup, str) else list(cleanup)
    return data


def domain(domain_id="fixture-domain", exercises=(), **fields):
    data = {
        "id": domain_id,
        "title": "Fixture",
        "competencies": [{"id": f"{domain_id}-competency", "title": "Fixture", "exercises": list(exercises)}],
    }
    data.update(fields)
    return data


def write_track(content_dir, folder, metadata=EXAM_TRACK, domains=()):
    """Write one Track folder: its track.yaml (unless metadata is None) and one file per Domain."""
    track_dir = content_dir / folder
    track_dir.mkdir()
    if metadata is not None:
        (track_dir / "track.yaml").write_text(yaml.safe_dump(metadata))
    for d in domains:
        (track_dir / f"{d['id']}.yaml").write_text(yaml.safe_dump(d))


def load_fixture(tmp_path, *exercises):
    """Write one Track with one Domain containing the given Exercises and load it."""
    write_track(tmp_path, "fixture", domains=[domain(exercises=exercises, exam_weight=10)])
    return load_all_tracks(str(tmp_path))


def test_discovers_a_new_track_folder(tmp_path):
    write_track(tmp_path, "cka", domains=[domain("cka-01", [exercise("cka-e")], exam_weight=100)])
    write_track(
        tmp_path,
        "troubleshooting",
        {"name": "Troubleshooting", "description": "Fix broken clusters", "follows_exam": False},
        [domain("ts-02", [exercise("ts-e2")]), domain("ts-01", [exercise("ts-e1")])],
    )
    tracks = load_all_tracks(str(tmp_path))
    assert [t.id for t in tracks] == ["cka", "troubleshooting"]
    dummy = tracks[1]
    assert (dummy.name, dummy.description, dummy.follows_exam) == ("Troubleshooting", "Fix broken clusters", False)
    assert [d.id for d in dummy.domains] == ["ts-01", "ts-02"]
    assert [e.id for e in dummy.all_exercises()] == ["ts-e1", "ts-e2"]
    assert dummy.domains[0].exam_weight is None
    assert find_content_problems(tracks) == []


def test_track_folder_without_metadata_fails_to_load(tmp_path):
    write_track(tmp_path, "nameless", metadata=None, domains=[domain(exercises=[exercise("e")])])
    with pytest.raises(RuntimeError, match="track.yaml"):
        load_all_tracks(str(tmp_path))


def test_reports_track_with_no_domains(tmp_path):
    write_track(tmp_path, "empty")
    assert find_content_problems(load_all_tracks(str(tmp_path))) == ["empty: Track has no Domains"]


def test_reports_missing_exam_weight_in_a_track_that_follows_an_exam(tmp_path):
    write_track(tmp_path, "exam", domains=[domain("unweighted", [exercise("e")])])
    assert find_content_problems(load_all_tracks(str(tmp_path))) == [
        "unweighted: has no exam_weight, but its Track follows an exam"
    ]


def test_reports_exam_weight_in_a_track_without_an_exam(tmp_path):
    write_track(tmp_path, "skills", {"name": "Skills", "follows_exam": False},
                [domain("weighted", [exercise("e")], exam_weight=10)])
    assert find_content_problems(load_all_tracks(str(tmp_path))) == [
        "weighted: has an exam_weight, but its Track doesn't follow an exam"
    ]


def test_reports_exercise_ids_duplicated_across_tracks(tmp_path):
    # Progress is keyed by Exercise id, so ids must be unique across every Track
    write_track(tmp_path, "a", domains=[domain("a-01", [exercise("dup")], exam_weight=100)])
    write_track(tmp_path, "b", domains=[domain("b-01", [exercise("dup")], exam_weight=100)])
    assert find_content_problems(load_all_tracks(str(tmp_path))) == ["dup: id is used by more than one Exercise"]


def test_reports_duplicate_exercise_ids(tmp_path):
    tracks = load_fixture(tmp_path, exercise("dup"), exercise("dup"))
    assert find_content_problems(tracks) == ["dup: id is used by more than one Exercise"]


def test_reports_exercise_id_starting_with_underscore(tmp_path):
    # ids starting with "_" are reserved for the progress file's own keys (e.g. "_story")
    tracks = load_fixture(tmp_path, exercise("_story"))
    assert find_content_problems(tracks) == ["_story: ids starting with '_' are reserved"]


def test_reports_exercise_without_exactly_four_hints(tmp_path):
    tracks = load_fixture(tmp_path, exercise("too-few", hints=GOOD_HINTS[:3]), exercise("too-many", hints=GOOD_HINTS + ["extra"]))
    assert find_content_problems(tracks) == [
        "too-few: has 3 hints, expected 4 (the Hint ladder)",
        "too-many: has 5 hints, expected 4 (the Hint ladder)",
    ]


def test_reports_unknown_check_type(tmp_path):
    tracks = load_fixture(tmp_path, exercise("typo", checks=[{"type": "resource_exsts", "kind": "pod", "name": "web"}]))
    assert find_content_problems(tracks) == ["typo: unknown check type 'resource_exsts'"]


def test_reports_check_missing_a_required_field(tmp_path):
    tracks = load_fixture(tmp_path, exercise("nameless", checks=[{"type": "resource_exists", "kind": "pod"}]),
                          exercise("pathless", checks=[{"type": "jsonpath_equals", "kind": "pod", "name": "web"}]))
    assert find_content_problems(tracks) == [
        "nameless: resource_exists check is missing required field 'name'",
        "pathless: jsonpath_equals check is missing required field 'jsonpath'",
        "pathless: jsonpath_equals check is missing required field 'expected'",
    ]


def test_accepts_checks_that_omit_optional_fields(tmp_path):
    tracks = load_fixture(tmp_path, exercise("cluster-scoped", checks=[{"type": "resource_exists", "kind": "node", "name": "n1"}]))
    assert find_content_problems(tracks) == []


def test_reports_a_self_attested_manual_check(tmp_path):
    # every Exercise is graded from real cluster state, never by the learner's say-so
    tracks = load_fixture(tmp_path, exercise("self-attested", checks=[{"type": "manual", "prompt": "Done?"}]))
    assert find_content_problems(tracks) == ["self-attested: unknown check type 'manual'"]


def test_reports_check_with_an_unknown_field(tmp_path):
    # most likely a typo, e.g. 'expect:' for 'expected:'
    typo = {"type": "replica_count", "kind": "deployment", "name": "web", "expected": 3, "namspace": "game-lab"}
    tracks = load_fixture(tmp_path, exercise("typo", checks=[typo]))
    assert find_content_problems(tracks) == ["typo: replica_count check has unknown field 'namspace'"]


def test_reports_exercise_with_no_checks(tmp_path):
    tracks = load_fixture(tmp_path, exercise("ungraded", checks=[]))
    assert find_content_problems(tracks) == ["ungraded: has no checks, so it can never be graded"]


def test_reports_exercise_with_empty_prompt(tmp_path):
    tracks = load_fixture(tmp_path, exercise("silent", prompt="   "))
    assert find_content_problems(tracks) == ["silent: has an empty prompt"]


def test_reports_domain_with_no_competencies(tmp_path):
    # e.g. a file still using the old 'objectives:' / 'tasks:' keys
    old_format = {"id": "old-domain", "title": "Old", "exam_weight": 10,
                  "objectives": [{"id": "o", "title": "O", "tasks": [exercise("lost")]}]}
    write_track(tmp_path, "fixture", domains=[old_format])
    tracks = load_all_tracks(str(tmp_path))
    assert find_content_problems(tracks) == ["old-domain: has no Competencies (check it uses 'competencies:' and 'exercises:')"]


def test_reports_exercise_that_declares_no_cleanup(tmp_path):
    # Reattempt and Track reset rely on every Exercise saying how to undo itself
    tracks = load_fixture(tmp_path, exercise("messy", cleanup=None), exercise("empty", cleanup=[]))
    assert find_content_problems(tracks) == [
        "messy: declares no cleanup (list cleanup commands, or 'cleanup: none' if it only reads cluster state)",
        "empty: declares no cleanup (list cleanup commands, or 'cleanup: none' if it only reads cluster state)",
    ]


def test_accepts_cleanup_none_for_an_exercise_that_only_reads_cluster_state(tmp_path):
    tracks = load_fixture(tmp_path, exercise("reader", cleanup="none"))
    assert find_content_problems(tracks) == []
    reader = tracks[0].all_exercises()[0]
    assert reader.cleanup == []
    assert reader.needs_no_cleanup


def test_accepts_cleanup_commands(tmp_path):
    tracks = load_fixture(tmp_path, exercise("tidy", cleanup=GOOD_CLEANUP))
    assert find_content_problems(tracks) == []
    tidy = tracks[0].all_exercises()[0]
    assert tidy.cleanup == GOOD_CLEANUP
    assert not tidy.needs_no_cleanup


def test_cleanup_given_as_some_other_word_fails_to_load(tmp_path):
    write_track(tmp_path, "fixture", domains=[domain(exercises=[exercise("vague", cleanup="nothing")], exam_weight=10)])
    with pytest.raises(RuntimeError, match="cleanup must be a list of commands or 'none'"):
        load_all_tracks(str(tmp_path))


# A folded scalar ('>') joins lines with spaces, so a manifest or command
# sequence written with one is mangled onto a single line; a literal block
# ('|') keeps it exactly as written. Written as raw YAML so the scalar style
# is the one an author would actually type.
MULTI_LINE_DOMAIN = """\
id: fixture-domain
title: Fixture
exam_weight: 10
competencies:
  - id: fixture-competency
    title: Fixture
    exercises:
      - id: multi-line
        prompt: Create the Pod.
        setup:
          - {style}
            kubectl apply -n game-lab -f - <<'EOF'
            kind: ConfigMap
            metadata:
              name: settings
            EOF
        hints:
          - "concept"
          - "discovery nudge"
          - {style}
            apiVersion: v1
            kind: Pod
            metadata:
              name: ___
          - {style}
            apiVersion: v1
            kind: Pod
            metadata:
              name: web
        cleanup:
          - {style}
            kubectl delete pod web -n game-lab --ignore-not-found
            kubectl delete configmap settings -n game-lab --ignore-not-found
        checks:
          - type: resource_exists
            kind: pod
            name: web
            namespace: game-lab
"""
FOLDED = "looks like a manifest or command sequence folded onto one line (write it with '|', not '>')"
FOLDED_HINT = "is written with '>', which joins its lines into one; write it with '|' or as a single line"


def load_multi_line_fixture(tmp_path, style):
    """Load MULTI_LINE_DOMAIN with every multi-line value written in the given block scalar style."""
    write_track(tmp_path, "fixture")
    (tmp_path / "fixture" / "fixture-domain.yaml").write_text(MULTI_LINE_DOMAIN.format(style=style))
    return load_all_tracks(str(tmp_path))


def test_reports_folded_manifest_hints_heredoc_setup_and_command_sequence_cleanup(tmp_path):
    tracks = load_multi_line_fixture(tmp_path, ">")
    assert find_content_problems(tracks) == [
        f"multi-line: hint 3 {FOLDED_HINT}",
        f"multi-line: hint 4 {FOLDED_HINT}",
        f"multi-line: setup command 1 {FOLDED}",
        f"multi-line: cleanup command 1 {FOLDED}",
    ]


def test_accepts_the_same_multi_line_content_written_as_literal_blocks(tmp_path):
    tracks = load_multi_line_fixture(tmp_path, "|")
    assert find_content_problems(tracks) == []
    assert tracks[0].all_exercises()[0].hints[3] == "apiVersion: v1\nkind: Pod\nmetadata:\n  name: web\n"


def test_accepts_a_long_single_command_or_sentence_folded_for_readability(tmp_path):
    long_command = "kubectl run web --image=nginx:1.25 -n game-lab --restart=Never --command -- sleep 3600 2>/dev/null || true"
    sequence = ("kubectl describe pod web -n game-lab   # read the Events\n"
                "kubectl delete pod web -n game-lab && kubectl run web --image=nginx:1.25 -n game-lab")
    prose = "kubectl exec runs a command in a running container, using the same double-dash separator as kubectl run."
    hints = [prose, "Run `kubectl run --help`.", long_command, sequence]
    tracks = load_fixture(tmp_path, exercise("readable", hints=hints))
    assert find_content_problems(tracks) == []


def test_reports_any_hint_written_with_a_folded_scalar(tmp_path):
    # Read from the YAML itself, so it catches what text heuristics miss, such
    # as a command with a '# comment' on its first line run into the next one.
    hint = ("          - >\n"
            "            kubectl describe pod web -n game-lab   # read the Events\n"
            "            kubectl delete pod web -n game-lab\n")
    domain = MULTI_LINE_DOMAIN.format(style="|").replace('          - "discovery nudge"\n', hint)
    write_track(tmp_path, "fixture")
    (tmp_path / "fixture" / "fixture-domain.yaml").write_text(domain)
    assert find_content_problems(load_all_tracks(str(tmp_path))) == [f"multi-line: hint 2 {FOLDED_HINT}"]
