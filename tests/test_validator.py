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


def test_there_is_no_self_attested_manual_check():
    # every check inspects the cluster; none asks the learner whether they did the work
    assert "manual" not in known_check_types()
    result = grade({"type": "manual", "prompt": "Did you take the snapshot?"})
    assert not result.passed
    assert "Unknown check type" in result.message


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
