"""Grading: each check type passes and fails correctly, against a fake cluster."""
import os
import re

from game.cluster import ClusterClient
import pytest

from game.validator import Validator, check_fields, known_check_types


class FakeCluster(ClusterClient):
    """Stands in for kubectl: resources live in a dict, and shell commands
    return canned output. Everything else (e.g. jsonpath) is the real thing."""

    def __init__(self, resources=None, command_output=None):
        super().__init__(kubeconfig=None)
        self.resources = resources or {}
        self.command_output = command_output or {}

    def get_resource(self, kind, name, namespace=None):
        return self.resources.get((kind, name, namespace))

    def run_raw(self, command, timeout=None):
        return self.command_output.get(command, "")


def grade(check, resources=None, command_output=None):
    validator = Validator(FakeCluster(resources, command_output))
    [result] = validator.run_checks([check])
    return result


POD = ("pod", "web", "game-lab")


def test_resource_exists():
    check = {"type": "resource_exists", "kind": "pod", "name": "web", "namespace": "game-lab"}
    assert grade(check, {POD: {"kind": "Pod"}}).passed
    assert not grade(check, {}).passed


def test_resource_not_exists():
    check = {"type": "resource_not_exists", "kind": "pod", "name": "web", "namespace": "game-lab"}
    assert grade(check, {}).passed
    assert not grade(check, {POD: {"kind": "Pod"}}).passed


def test_jsonpath_equals():
    check = {"type": "jsonpath_equals", "kind": "pod", "name": "web", "namespace": "game-lab",
             "jsonpath": "{.spec.containers[0].name}", "expected": "nginx"}
    assert grade(check, {POD: {"spec": {"containers": [{"name": "nginx"}]}}}).passed
    assert not grade(check, {POD: {"spec": {"containers": [{"name": "redis"}]}}}).passed


def test_jsonpath_equals_compares_numbers_as_text():
    check = {"type": "jsonpath_equals", "kind": "pod", "name": "web", "namespace": "game-lab",
             "jsonpath": "{.spec.containers[0].ports[0].containerPort}", "expected": "80"}
    assert grade(check, {POD: {"spec": {"containers": [{"ports": [{"containerPort": 80}]}]}}}).passed


def test_jsonpath_check_fails_when_resource_missing():
    check = {"type": "jsonpath_equals", "kind": "pod", "name": "web", "namespace": "game-lab",
             "jsonpath": "{.metadata.name}", "expected": "web"}
    result = grade(check, {})
    assert not result.passed
    assert "not found" in result.message


def test_jsonpath_contains():
    check = {"type": "jsonpath_contains", "kind": "role", "name": "reader", "namespace": "game-lab",
             "jsonpath": "{.rules[0].verbs}", "expected": "get"}
    role = ("role", "reader", "game-lab")
    assert grade(check, {role: {"rules": [{"verbs": ["get", "list"]}]}}).passed
    assert not grade(check, {role: {"rules": [{"verbs": ["list"]}]}}).passed


def test_jsonpath_gte():
    check = {"type": "jsonpath_gte", "kind": "deployment", "name": "web", "namespace": "game-lab",
             "jsonpath": "{.spec.replicas}", "expected": 3}
    deploy = ("deployment", "web", "game-lab")
    assert grade(check, {deploy: {"spec": {"replicas": 3}}}).passed
    assert not grade(check, {deploy: {"spec": {"replicas": 2}}}).passed


def test_field_absent():
    check = {"type": "field_absent", "kind": "pod", "name": "web", "namespace": "game-lab",
             "jsonpath": "{.spec.nodeName}"}
    assert grade(check, {POD: {"spec": {}}}).passed
    assert not grade(check, {POD: {"spec": {"nodeName": "node-1"}}}).passed


def test_pod_running():
    check = {"type": "pod_running", "name": "web", "namespace": "game-lab"}
    assert grade(check, {POD: {"status": {"phase": "Running"}}}).passed
    assert not grade(check, {POD: {"status": {"phase": "Pending"}}}).passed


def test_replica_count():
    check = {"type": "replica_count", "kind": "deployment", "name": "web", "namespace": "game-lab", "expected": 3}
    deploy = ("deployment", "web", "game-lab")
    assert grade(check, {deploy: {"status": {"readyReplicas": 3}}}).passed
    assert not grade(check, {deploy: {"status": {"readyReplicas": 1}}}).passed


def test_label_exists():
    check = {"type": "label_exists", "kind": "pod", "name": "web", "namespace": "game-lab", "key": "tier"}
    assert grade(check, {POD: {"metadata": {"labels": {"tier": "frontend"}}}}).passed
    assert not grade(check, {POD: {"metadata": {"labels": {}}}}).passed


def test_label_exists_with_value():
    check = {"type": "label_exists", "kind": "pod", "name": "web", "namespace": "game-lab",
             "key": "tier", "value": "frontend"}
    assert grade(check, {POD: {"metadata": {"labels": {"tier": "frontend"}}}}).passed
    assert not grade(check, {POD: {"metadata": {"labels": {"tier": "backend"}}}}).passed


def test_annotation_exists():
    check = {"type": "annotation_exists", "kind": "pod", "name": "web", "namespace": "game-lab", "key": "owner"}
    assert grade(check, {POD: {"metadata": {"annotations": {"owner": "team-a"}}}}).passed
    assert not grade(check, {POD: {"metadata": {}}}).passed


def test_container_image():
    check = {"type": "container_image", "kind": "pod", "name": "web", "namespace": "game-lab", "expected": "nginx:1.25"}
    assert grade(check, {POD: {"spec": {"containers": [{"name": "web", "image": "nginx:1.25"}]}}}).passed
    assert not grade(check, {POD: {"spec": {"containers": [{"name": "web", "image": "redis:7"}]}}}).passed


def test_container_image_matches_the_full_reference_exactly():
    check = {"type": "container_image", "kind": "pod", "name": "web", "namespace": "game-lab", "expected": "busybox:1.36"}
    assert not grade(check, {POD: {"spec": {"containers": [{"name": "web", "image": "busybox:1.36-does-not-exist"}]}}}).passed


def test_container_image_contains_mode_matches_a_substring():
    check = {"type": "container_image", "kind": "pod", "name": "web", "namespace": "game-lab",
             "expected": "nginx", "match": "contains"}
    assert grade(check, {POD: {"spec": {"containers": [{"name": "web", "image": "docker.io/library/nginx:1.25"}]}}}).passed
    assert not grade(check, {POD: {"spec": {"containers": [{"name": "web", "image": "redis:7"}]}}}).passed


def test_container_image_reads_workload_pod_template():
    check = {"type": "container_image", "kind": "deployment", "name": "web", "namespace": "game-lab", "expected": "nginx:1.25"}
    deploy = ("deployment", "web", "game-lab")
    spec = {"template": {"spec": {"containers": [{"name": "web", "image": "nginx:1.25"}]}}}
    assert grade(check, {deploy: {"spec": spec}}).passed


def test_container_resources():
    check = {"type": "container_resources", "kind": "pod", "name": "web", "namespace": "game-lab",
             "resource_type": "limits", "resource_name": "memory", "expected": "256Mi"}
    def pod(memory):
        return {POD: {"spec": {"containers": [{"name": "web", "resources": {"limits": {"memory": memory}}}]}}}
    assert grade(check, pod("256Mi")).passed
    assert not grade(check, pod("128Mi")).passed


def test_command_output_contains():
    check = {"type": "command_output_contains", "command": "kubectl auth can-i list pods", "expected": "yes"}
    assert grade(check, command_output={"kubectl auth can-i list pods": "yes\n"}).passed
    assert not grade(check, command_output={"kubectl auth can-i list pods": "no\n"}).passed


def test_command_output_not_contains():
    check = {"type": "command_output_not_contains", "command": "kubectl get pods", "expected": "CrashLoopBackOff"}
    assert grade(check, command_output={"kubectl get pods": "web   1/1   Running"}).passed
    assert not grade(check, command_output={"kubectl get pods": "web   0/1   CrashLoopBackOff"}).passed


# ---- answer -----------------------------------------------------------------

class Asker:
    """Stands in for the game's prompt: replies with canned answers, and
    remembers the questions it was asked."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.questions = []

    def __call__(self, question):
        self.questions.append(question)
        return self.replies.pop(0)


def grade_answer(check, reply=None, command_output=None, ask="asker"):
    asker = Asker(reply) if ask == "asker" else None
    validator = Validator(FakeCluster(command_output=command_output), ask=asker)
    [result] = validator.run_checks([dict({"type": "answer", "question": "Which field?"}, **check)])
    return result


def test_answer():
    assert grade_answer({"expected": "maxSurge"}, "maxSurge").passed
    assert not grade_answer({"expected": "maxSurge"}, "maxUnavailable").passed


def test_answer_ignores_case_and_whitespace():
    assert grade_answer({"expected": "max surge"}, "  MAX \t  Surge  ").passed
    assert grade_answer({"expected": "  Max   Surge "}, "max surge").passed


def test_answer_accepts_the_listed_alternatives():
    check = {"expected": "maxSurge", "accept": ["max surge", "surge"]}
    assert grade_answer(check, "Surge").passed
    assert grade_answer(check, "max surge").passed
    assert not grade_answer(check, "unavailable").passed


def test_a_wrong_answer_does_not_reveal_the_right_one():
    result = grade_answer({"expected": "maxSurge", "accept": ["surge-field"]}, "nope")
    assert not result.passed
    assert result.message.startswith("That's not it.")
    assert "maxSurge" not in result.message and "surge-field" not in result.message


def test_a_wrong_answer_does_not_reveal_a_command_computed_answer():
    result = grade_answer({"command": "get-count"}, "7", {"get-count": "2\n"})
    assert not result.passed
    assert "2" not in result.message


def test_answer_computed_from_a_command():
    output = {"get-count": "  2\n"}
    assert grade_answer({"command": "get-count"}, "2", output).passed
    assert not grade_answer({"command": "get-count"}, "3", output).passed


def test_answer_whose_command_prints_nothing_blames_the_cluster_not_the_learner():
    result = grade_answer({"command": "get-count"}, "2", {"get-count": "  \n"})
    assert not result.passed
    assert "cluster" in result.message and "not it" not in result.message


def test_answer_whose_command_fails_blames_the_cluster_not_the_learner():
    class Failing(FakeCluster):
        def run_raw(self, command, timeout=None):
            return "ERROR: command timed out"

    asker = Asker("2")
    [result] = Validator(Failing(), ask=asker).run_checks(
        [{"type": "answer", "question": "How many?", "command": "get-count"}])
    assert not result.passed
    assert "cluster" in result.message and "not it" not in result.message


def test_answer_without_a_way_to_ask_fails_with_a_clear_message():
    result = grade_answer({"expected": "x"}, ask=None)
    assert not result.passed
    assert "Error while checking" not in result.message
    assert "ask" in result.message.lower()


def test_answer_needs_exactly_one_of_expected_and_command():
    assert not grade_answer({}, "x").passed
    assert not grade_answer({"expected": "x", "command": "c"}, "x", {"c": "x"}).passed


def test_answer_asks_the_question_once_per_run_and_after_the_other_checks():
    asker = Asker("2", "2")
    validator = Validator(FakeCluster({POD: {"kind": "Pod"}}), ask=asker)
    checks = [
        {"type": "answer", "question": "How many?", "expected": "2"},
        {"type": "resource_exists", "kind": "pod", "name": "web", "namespace": "game-lab"},
    ]
    results = validator.run_checks(checks)
    assert asker.questions == ["How many?"]
    assert [r.check_type for r in results] == ["resource_exists", "answer"]
    validator.run_checks(checks)
    assert asker.questions == ["How many?", "How many?"]


def test_answer_is_not_asked_while_another_check_fails():
    asker = Asker("2")
    validator = Validator(FakeCluster(), ask=asker)
    results = validator.run_checks([
        {"type": "resource_exists", "kind": "pod", "name": "web", "namespace": "game-lab"},
        {"type": "answer", "question": "How many?", "expected": "2"},
    ])
    assert asker.questions == []
    assert not any(r.passed for r in results)
    assert "other checks" in results[1].message


def test_there_is_no_self_attested_manual_check():
    # every check inspects the cluster; none asks the learner whether they did the work
    assert "manual" not in known_check_types()


def test_unknown_check_type_fails_instead_of_crashing():
    result = grade({"type": "no_such_check"})
    assert not result.passed
    assert "Unknown check type" in result.message


def test_every_known_check_type_has_a_test():
    tested = {name[len("test_"):] for name in globals() if name.startswith("test_")}
    assert known_check_types() <= tested


# ---- declared fields --------------------------------------------------------

class AnythingCluster(FakeCluster):
    """Every lookup finds a resource, so a check reads all of its fields."""

    def get_resource(self, kind, name, namespace=None):
        return {"metadata": {"labels": {"x": "x"}}, "spec": {"containers": [{"name": "x", "image": "x"}]}}


def only_required(check_type):
    required, _optional = check_fields(check_type)
    return dict({"type": check_type}, **{field: "x" for field in required})


def grade_anywhere(check):
    [result] = Validator(AnythingCluster()).run_checks([check])
    return result


def test_every_known_check_type_declares_its_fields():
    for check_type in known_check_types():
        required, optional = check_fields(check_type)
        assert not set(required) & set(optional), check_type
        assert "type" not in set(required) | set(optional), check_type


def test_unknown_check_type_declares_no_fields():
    with pytest.raises(KeyError):
        check_fields("no_such_check")


@pytest.mark.parametrize("check_type", sorted(known_check_types()))
def test_a_check_with_only_its_required_fields_can_be_graded(check_type):
    result = grade_anywhere(only_required(check_type))
    assert "Error while checking" not in result.message


@pytest.mark.parametrize("check_type", sorted(known_check_types()))
def test_each_required_field_is_really_required(check_type):
    required, _optional = check_fields(check_type)
    for field in required:
        check = only_required(check_type)
        del check[field]
        assert "Error while checking" in grade_anywhere(check).message, field


README = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "README.md")


def readme_check_type_rows():
    """Map each check type in the README's check-type table to its
    (required fields, optional fields) columns."""
    rows = {}
    with open(README) as f:
        for line in f:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 4 and re.fullmatch(r"`\w+`", cells[0]):
                rows[cells[0].strip("`")] = (backticked_fields(cells[1]), backticked_fields(cells[2]))
    return rows


def backticked_fields(cell):
    """Field names in a table cell, ignoring notes in parentheses like '(default `default`)'."""
    return set(re.findall(r"`(\w+)`", re.sub(r"\(.*?\)", "", cell)))


def test_readme_documents_every_check_types_fields():
    rows = readme_check_type_rows()
    for check_type in known_check_types():
        required, optional = check_fields(check_type)
        assert rows.get(check_type) == (set(required), set(optional)), check_type
