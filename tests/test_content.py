"""Content checks: every Track and Exercise in content/ must be well-formed."""
import io
import os

import pytest
import yaml
from rich.console import Console

from game import ui
from game.content_loader import find_content_problems, load_all_tracks, shared_resource_names
from game.models import DocLink, Exercise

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


def exercise(exercise_id, prompt="Do the thing.", hints=tuple(GOOD_HINTS), checks=(GOOD_CHECK,), cleanup=tuple(GOOD_CLEANUP),
             variants=None):
    data = {"id": exercise_id, "prompt": prompt, "hints": list(hints), "checks": list(checks)}
    if cleanup is not None:
        data["cleanup"] = cleanup if isinstance(cleanup, str) else list(cleanup)
    if variants is not None:
        data["variants"] = list(variants)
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


DEPLOY_DOCS = "https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#creating-a-deployment"
K0S_DOCS = "https://docs.k0sproject.io/stable/backup/#restore"


def test_loads_docs_links_with_and_without_a_title(tmp_path):
    docs = [{"title": "Creating a Deployment", "url": DEPLOY_DOCS}, {"url": K0S_DOCS}]
    tracks = load_fixture(tmp_path, {**exercise("linked"), "docs": docs}, exercise("plain"))
    linked, plain = tracks[0].all_exercises()
    assert linked.docs == [DocLink(url=DEPLOY_DOCS, title="Creating a Deployment"), DocLink(url=K0S_DOCS)]
    assert plain.docs == []
    assert find_content_problems(tracks) == []


def test_exercise_screen_shows_each_docs_link_under_its_title_with_the_url_alongside(monkeypatch):
    linked = Exercise(id="linked", prompt="Do it.", docs=[DocLink(url=DEPLOY_DOCS, title="Creating a Deployment"),
                                                          DocLink(url=K0S_DOCS)])
    with ui.console.capture() as captured:
        ui.exercise_screen(linked)
    out = captured.get()
    assert "Docs: Creating a Deployment" in out
    assert DEPLOY_DOCS in out
    assert K0S_DOCS in out
    assert out.index("Docs: Creating a Deployment") < out.index("Run your kubectl commands in another terminal")


def test_exercise_screen_makes_the_title_a_terminal_hyperlink(monkeypatch):
    # Rich only writes the OSC 8 hyperlink escape to a terminal, so render to one
    out = io.StringIO()
    monkeypatch.setattr(ui, "console", Console(file=out, force_terminal=True, width=200))
    ui.exercise_screen(Exercise(id="linked", prompt="Do it.", docs=[DocLink(url=DEPLOY_DOCS, title="Creating a Deployment")]))
    assert f"\x1b]8;id=" in out.getvalue() and DEPLOY_DOCS in out.getvalue()


def test_exercise_screen_uses_the_url_as_the_link_text_without_a_title(monkeypatch):
    out = io.StringIO()
    monkeypatch.setattr(ui, "console", Console(file=out, width=200))
    ui.exercise_screen(Exercise(id="untitled", prompt="Do it.", docs=[DocLink(url=K0S_DOCS)]))
    assert out.getvalue().count(K0S_DOCS) == 1


def test_exercise_screen_shows_no_docs_line_without_links(monkeypatch):
    out = io.StringIO()
    monkeypatch.setattr(ui, "console", Console(file=out, width=200))
    ui.exercise_screen(Exercise(id="bare", prompt="Do it."))
    assert "Docs:" not in out.getvalue()


# Docs links: the exam allows kubernetes.io/docs, so an Exercise links the
# section it practises, not the portal. Checked against the raw YAML, since
# the loader drops keys it doesn't know and a typo in one would go unnoticed.
def bundled_docs_links():
    """(exercise id, link as written in the YAML) for every docs link in content/."""
    found = []
    for track in sorted(os.listdir(CONTENT_DIR)):
        track_dir = os.path.join(CONTENT_DIR, track)
        if not os.path.isdir(track_dir):
            continue
        for fname in sorted(os.listdir(track_dir)):
            if fname == "track.yaml" or not fname.endswith((".yaml", ".yml")):
                continue
            with open(os.path.join(track_dir, fname)) as f:
                data = yaml.safe_load(f) or {}
            for comp in data.get("competencies", []):
                for ex in comp.get("exercises", []):
                    for link in ex.get("docs") or []:
                        found.append((ex["id"], link))
    return found


DOCS_SITES = ("https://kubernetes.io/docs/", "https://docs.k0sproject.io/")
PORTAL_PAGES = ("https://kubernetes.io/docs", "https://kubernetes.io/docs/home", "https://docs.k0sproject.io")
DOCS_LINK_KEYS = {"url", "title"}


def docs_link_problems(link):
    """Problems with one docs link as written in the YAML, phrased to follow
    'docs link' (empty if the link is fine)."""
    if not isinstance(link, dict):
        return ["must be a mapping with a 'url' and an optional 'title'"]
    problems = [f"has unknown field {key!r}" for key in link if key not in DOCS_LINK_KEYS]
    url = link.get("url")
    if not isinstance(url, str) or not url:
        return problems + ["has no 'url'"]
    if "title" in link and not (isinstance(link["title"], str) and link["title"].strip()):
        problems.append("has a 'title' that isn't a non-empty string")
    return problems + _docs_url_problems(url)


def _docs_url_problems(url):
    if not url.startswith("https://"):
        return ["must be an https:// URL"]
    page, _, anchor = url.partition("#")
    if not page.startswith(DOCS_SITES):
        return [f"must be on an allowed docs site: {' or '.join(DOCS_SITES)}"]
    if page.rstrip("/") in PORTAL_PAGES:
        return ["must link a section of the docs, not the portal's home page"]
    if page.startswith("https://kubernetes.io/") and not anchor:
        return ["must include a #anchor for the section on kubernetes.io"]
    return []


GOOD_DOCS_LINKS = [
    {"title": "Creating a Deployment", "url": DEPLOY_DOCS},
    {"url": "https://kubernetes.io/docs/reference/kubectl/quick-reference/#creating-objects"},
    {"title": "Restoring etcd", "url": K0S_DOCS},
    {"title": "k0s documentation", "url": "https://docs.k0sproject.io/stable/"},
]
BAD_DOCS_LINKS = [
    ({"url": "http://kubernetes.io/docs/concepts/workloads/controllers/deployment/#creating-a-deployment"}, "https://"),
    ({"url": "https://example.com/docs/#creating-a-deployment"}, "allowed docs site"),
    ({"url": "https://kubernetes.io.example.com/docs/concepts/#x"}, "allowed docs site"),
    ({"url": "https://kubernetes.io/docs/"}, "portal"),
    ({"url": "https://kubernetes.io/docs/home/"}, "portal"),
    ({"url": "https://kubernetes.io/docs/home/#creating-a-deployment"}, "portal"),
    ({"url": "https://kubernetes.io/docs/concepts/workloads/controllers/deployment/"}, "#anchor"),
    ({"url": "https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#"}, "#anchor"),
    ({"url": "https://docs.k0sproject.io/"}, "portal"),
    ({"url": "https://docs.k0sproject.io/#restore"}, "portal"),
    ({"title": "No URL"}, "no 'url'"),
    ({"url": ""}, "no 'url'"),
    ({"url": K0S_DOCS, "tittle": "Typo"}, "unknown field 'tittle'"),
    ({"url": K0S_DOCS, "title": ""}, "non-empty string"),
    ({"url": K0S_DOCS, "title": "   "}, "non-empty string"),
    ({"url": K0S_DOCS, "title": None}, "non-empty string"),
    ("https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#x", "mapping"),
]


@pytest.mark.parametrize("link", GOOD_DOCS_LINKS)
def test_accepts_docs_links_to_a_section(link):
    assert docs_link_problems(link) == []


@pytest.mark.parametrize("link, problem", BAD_DOCS_LINKS)
def test_rejects_docs_links_that_break_the_rules(link, problem):
    assert any(problem in p for p in docs_link_problems(link)), docs_link_problems(link)


def test_docs_links_in_content_point_at_allowed_sections():
    problems = [
        f"{exercise_id}: docs link {problem}"
        for exercise_id, link in bundled_docs_links()
        for problem in docs_link_problems(link)
    ]
    assert problems == []


def test_every_exercise_links_to_the_docs():
    missing = [e.id for track in load_all_tracks(CONTENT_DIR) for e in track.all_exercises() if not e.docs]
    assert missing == []


# ---- Exercises that pass without the learner acting (#62) --------------------
#
# The game can't reach a cluster in tests, so it can't run each Exercise's checks
# right after setup and expect a fail. And no rule over the content alone tells
# a look-up that's already true from a command that reads state the learner is
# meant to change (both are `kubectl get ...`). So the test narrows to the shape
# that can hide the problem, an Exercise whose every check is a
# command_output_contains/_not_contains, and makes each one a decision on
# record. A new such Exercise fails here until someone reads its checks and
# lists it, with the reason, in REVIEWED_COMMAND_CHECKS, or gives it a check of
# real state (resource_exists, jsonpath_equals, ...) the learner has to change.

# Reviewed: setup breaks the state, or the learner creates or changes what the
# command reads, so the checks fail from the starting state.
REVIEWED_COMMAND_CHECKS = {
    "cka-01-node-t1": "the learner labels the node the command lists",
    "cka-01-node-t2": "setup cordons the node; the learner uncordons it",
    "cka-01-node-t3": "the learner taints the node the command lists",
    "cka-01-etcd-t1": "the learner takes the snapshot the command inspects",
    "cka-01-etcd-t2": "the learner restores the snapshot the command inspects",
    "cka-05-comp-t2": "setup starts a crash-looping Pod the learner must delete",
    "ckad-03-logs-t1": "the learner creates the Pod whose logs the command reads",
    "ckad-03-top-t1": "the learner labels the highest-usage Pod the command lists",
}

# Known to pass from the starting state with no work done: a look-up the check
# runs itself, or a state that's true on any healthy cluster. #62 reworked the
# last of them; remove an Exercise from here when it's fixed (the test below
# fails if one is left behind). Never add to it: that is the test above failing.
KNOWN_SELF_PASSING: set = set()


def exercises_graded_only_by_command_output():
    return {
        e.id
        for track in load_all_tracks(CONTENT_DIR)
        for e in track.all_exercises()
        if all(c.get("type") in ("command_output_contains", "command_output_not_contains") for c in e.checks)
    }


def test_no_new_exercise_is_graded_only_by_a_command_that_may_already_pass():
    unreviewed = exercises_graded_only_by_command_output() - set(REVIEWED_COMMAND_CHECKS) - KNOWN_SELF_PASSING
    assert sorted(unreviewed) == [], (
        "These Exercises are graded only by command output, which can pass before the learner "
        "does anything (#62). Give them a check of real state, or, if the command reads state "
        "that setup breaks or the learner changes, list them in REVIEWED_COMMAND_CHECKS."
    )


def test_the_self_passing_list_only_shrinks():
    graded_by_command = exercises_graded_only_by_command_output()
    assert sorted(KNOWN_SELF_PASSING - graded_by_command) == [], (
        "These Exercises are no longer graded only by command output (reworked?): "
        "remove them from KNOWN_SELF_PASSING."
    )
    assert sorted(set(REVIEWED_COMMAND_CHECKS) - graded_by_command) == [], (
        "remove Exercises that gained a check of real state from REVIEWED_COMMAND_CHECKS"
    )
    assert sorted(KNOWN_SELF_PASSING & set(REVIEWED_COMMAND_CHECKS)) == []


# ---- Variants (docs/adr/0003) ------------------------------------------------

VARIED_CHECK = {"type": "resource_exists", "kind": "pod", "name": "{{name}}", "namespace": "game-lab"}
VARIED_CLEANUP = ["kubectl delete pod {{name}} -n game-lab --ignore-not-found"]


def varied(exercise_id, variants, prompt="Create a Pod named `{{name}}`."):
    return exercise(exercise_id, prompt=prompt, checks=[VARIED_CHECK], cleanup=VARIED_CLEANUP, variants=variants)


def test_loads_an_exercises_variants(tmp_path):
    tracks = load_fixture(tmp_path, varied("pod", [{"name": "web"}, {"name": "shop"}]))

    loaded = tracks[0].all_exercises()[0]
    assert loaded.variants == [{"name": "web"}, {"name": "shop"}]
    assert loaded.for_variant(1).checks[0]["name"] == "shop"


def test_accepts_exercises_with_well_formed_variants(tmp_path):
    tracks = load_fixture(tmp_path, varied("pod", [{"name": "web"}, {"name": "shop"}]))
    assert find_content_problems(tracks) == []


def test_reports_a_placeholder_in_an_exercise_without_variants(tmp_path):
    tracks = load_fixture(tmp_path, varied("pod", None))
    assert find_content_problems(tracks) == ["pod: uses {{name}}, but has no Variants to fill it in"]


def test_reports_a_variant_missing_a_value_the_exercise_uses(tmp_path):
    tracks = load_fixture(tmp_path, varied("pod", [{"name": "web"}, {"nmae": "shop"}]))
    assert find_content_problems(tracks) == [
        "pod: Variant 2 has no value for {{name}}",
        "pod: Variant 2 sets 'nmae', which the Exercise never uses",
    ]


def test_reports_a_single_variant(tmp_path):
    tracks = load_fixture(tmp_path, varied("pod", [{"name": "web"}]))
    assert find_content_problems(tracks) == ["pod: has only one Variant; a Reattempt needs at least two"]


def test_reports_a_variant_whose_name_kubernetes_would_reject(tmp_path):
    tracks = load_fixture(tmp_path, varied("pod", [{"name": "web"}, {"name": "Shop_1"}]))
    assert find_content_problems(tracks) == [
        "pod: Variant 2's check name 'Shop_1' isn't a valid Kubernetes name (lowercase letters, digits, '-' and '.')"
    ]


def test_reports_a_stray_go_template_word_as_an_undefined_placeholder(tmp_path):
    prompt = "Create a Pod named `{{name}}`. Then: kubectl get pods -o go-template='{{range .items}}{{end}}'"
    tracks = load_fixture(tmp_path, varied("pod", [{"name": "web"}, {"name": "shop"}], prompt=prompt))
    assert find_content_problems(tracks) == [
        "pod: Variant 1 has no value for {{end}}",
        "pod: Variant 2 has no value for {{end}}",
    ]


@pytest.mark.parametrize("fields", [{}, {"expected": "x", "command": "c"}])
def test_reports_an_answer_check_without_exactly_one_of_expected_and_command(tmp_path, fields):
    check = dict({"type": "answer", "question": "Which?"}, **fields)
    tracks = load_fixture(tmp_path, exercise("ask", checks=[check]))
    assert find_content_problems(tracks) == ["ask: answer check needs exactly one of 'expected' and 'command'"]


def test_accepts_an_answer_check_with_expected_or_command_and_accept(tmp_path):
    checks = [{"type": "answer", "question": "Which?", "expected": "a", "accept": ["b"]},
              {"type": "answer", "question": "How many?", "command": "echo 1"}]
    tracks = load_fixture(tmp_path, exercise("ask", checks=checks))
    assert find_content_problems(tracks) == []


# ---- Resource names shared between Exercises (#66) ---------------------------


def test_reports_two_exercises_that_check_the_same_object(tmp_path):
    tracks = load_fixture(tmp_path, exercise("a"), exercise("b"), exercise("c", checks=[dict(GOOD_CHECK, name="shop")]))
    assert shared_resource_names(tracks) == {("pod", "game-lab", "web"): ["a", "b"]}


def test_counts_a_kind_by_any_of_its_names(tmp_path):
    tracks = load_fixture(tmp_path, exercise("a", checks=[dict(GOOD_CHECK, kind="deploy")]),
                          exercise("b", checks=[dict(GOOD_CHECK, kind="Deployments")]))
    assert shared_resource_names(tracks) == {("deployment", "game-lab", "web"): ["a", "b"]}


def test_counts_objects_setup_creates_with_kubectl_create_or_run(tmp_path):
    setup = [
        "kubectl create role pod-reader --verb=get --resource=pods -n game-lab 2>/dev/null || true",
        "kubectl create service clusterip api --tcp=80:80 --namespace=game-lab",
        "kubectl create secret generic creds --from-literal=k=v --namespace game-lab",
        "kubectl run web --image=nginx -n game-lab --restart=Never",
    ]
    checks = [dict(GOOD_CHECK, kind=kind, name=name) for kind, name in
              [("role", "pod-reader"), ("svc", "api"), ("secret", "creds"), ("pod", "web")]]
    tracks = load_fixture(tmp_path, dict(exercise("a"), setup=setup), exercise("b", checks=checks))
    assert shared_resource_names(tracks) == {
        ("pod", "game-lab", "web"): ["a", "b"],
        ("role", "game-lab", "pod-reader"): ["a", "b"],
        ("secret", "game-lab", "creds"): ["a", "b"],
        ("service", "game-lab", "api"): ["a", "b"],
    }


def test_counts_objects_in_manifests_setup_applies(tmp_path):
    setup = ["""kubectl apply -n game-lab -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: web
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data
  namespace: other
EOF
"""]
    checks = [GOOD_CHECK, {"type": "resource_exists", "kind": "pvc", "name": "data", "namespace": "other"}]
    tracks = load_fixture(tmp_path, dict(exercise("a"), setup=setup), exercise("b", checks=checks))
    assert shared_resource_names(tracks) == {
        ("pod", "game-lab", "web"): ["a", "b"],
        ("persistentvolumeclaim", "other", "data"): ["a", "b"],
    }


def test_counts_the_names_of_every_variant_once_per_exercise(tmp_path):
    tracks = load_fixture(tmp_path, varied("a", [{"name": "shop"}, {"name": "web"}, {"name": "web"}]), exercise("b"))
    assert shared_resource_names(tracks) == {("pod", "game-lab", "web"): ["a", "b"]}



def test_counts_objects_a_check_command_reads_by_name(tmp_path):
    checks = [{"type": "command_output_contains", "command": command, "expected": "x"} for command in (
        "kubectl logs web -n game-lab",
        "kubectl exec -n game-lab etcd -- etcdctl version",
        "kubectl get secret creds -n game-lab -o name",
        "kubectl get pods -n game-lab -l app=web -o name",   # no name: reads no one object
    )]
    setup = ["kubectl run etcd --image=etcd -n game-lab", "kubectl create secret generic creds -n game-lab"]
    tracks = load_fixture(tmp_path, dict(exercise("a"), setup=setup), exercise("b", checks=checks))
    assert shared_resource_names(tracks) == {
        ("pod", "game-lab", "etcd"): ["a", "b"],
        ("pod", "game-lab", "web"): ["a", "b"],
        ("secret", "game-lab", "creds"): ["a", "b"],
    }

# Objects two or more Exercises check for or create on purpose, each with why
# that's safe: (kind, namespace, name) -> reason. Anything else shared is a
# collision: rename it in one of the Exercises (prompt, hints, setup, cleanup
# and checks together) rather than add it here.
SHARED_NAMES = {}


def test_no_two_exercises_share_a_resource_name_unless_allowed():
    shared = shared_resource_names(load_all_tracks(CONTENT_DIR))
    unexpected = {key: ids for key, ids in shared.items() if key not in SHARED_NAMES}
    assert unexpected == {}, (
        "These Exercises check for or create the same object, so one's leftovers can give another "
        "its answer (#66). Give each its own names, or list the object in SHARED_NAMES with the reason."
    )
    assert sorted(set(SHARED_NAMES) - set(shared)) == [], "remove objects no longer shared from SHARED_NAMES"
