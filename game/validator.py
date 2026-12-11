"""Runs the declarative checks defined in content YAML files against the
live cluster and returns pass/fail results with human-readable messages.

Each check is a small dict, e.g.:

    - type: resource_exists
      kind: pod
      name: nginx
      namespace: game-lab

Every check grades real cluster state; none asks the learner whether they
did the work. The one check that asks the learner something, `answer`, asks
a question only running a command can answer, and grades the reply against
the cluster (or a fixed answer in the content).

Add a new check type by adding a `_check_<type>` method below, declaring the
fields it reads with `@declares_fields(...)`, and using it in content YAML —
no other code changes needed.
"""
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from .cluster import ClusterClient


@dataclass
class CheckResult:
    passed: bool
    message: str
    check_type: str = ""


CHECK_METHOD_PREFIX = "_check_"
FIELDS_ATTRIBUTE = "declared_fields"


def declares_fields(required: Tuple[str, ...] = (), optional: Tuple[str, ...] = ()):
    """Declare the fields a `_check_<type>` method reads from its check (besides
    'type'): `required` ones it can't grade without, `optional` ones it reads
    with a default. The content test reports checks missing a required field."""
    def decorate(method):
        setattr(method, FIELDS_ATTRIBUTE, (tuple(required), tuple(optional)))
        return method
    return decorate


def known_check_types() -> Set[str]:
    """Every check type content may use: one per `_check_<type>` method."""
    return {name[len(CHECK_METHOD_PREFIX):] for name in dir(Validator) if name.startswith(CHECK_METHOD_PREFIX)}


def check_fields(check_type: str) -> Tuple[Tuple[str, ...], Tuple[str, ...]]:
    """The (required, optional) fields a check type declares. Raises KeyError
    for an unknown check type, or one whose method declares no fields."""
    method = getattr(Validator, f"{CHECK_METHOD_PREFIX}{check_type}", None)
    if method is None or not hasattr(method, FIELDS_ATTRIBUTE):
        raise KeyError(check_type)
    return getattr(method, FIELDS_ATTRIBUTE)


ANSWER_CHECK = "answer"


def normalize_answer(text: str) -> str:
    """An answer as compared: trimmed, lower-cased, runs of whitespace collapsed."""
    return " ".join(str(text).lower().split())


def _unreadable(output: str) -> bool:
    """Whether a command's output means the cluster couldn't be read (nothing
    printed, or an error) rather than being an answer."""
    text = output.strip()
    return not text or text.upper().startswith("ERROR")


class Validator:
    def __init__(self, cluster: ClusterClient, ask: Optional[Callable[[str], str]] = None):
        """`ask` poses a question to the learner and returns their reply; the
        `answer` check fails, with a clear message, when it isn't given."""
        self.cluster = cluster
        self.ask = ask

    def run_checks(self, checks: List[Dict[str, Any]]) -> List[CheckResult]:
        """Runs the checks, `answer` checks last (so the learner isn't quizzed
        about a cluster whose other checks already fail), each asking its
        question once. An `answer` check is skipped, and fails, while any
        other check fails. Results come back in the order the checks ran."""
        others = [c for c in checks if c.get("type") != ANSWER_CHECK]
        answers = [c for c in checks if c.get("type") == ANSWER_CHECK]
        results = [self._run_check(c) for c in others]
        everything_else_passed = all(r.passed for r in results)
        for check in answers:
            if everything_else_passed:
                results.append(self._run_check(check))
            else:
                results.append(CheckResult(
                    False, "Not asking yet: get the other checks passing first, then you'll be asked.", ANSWER_CHECK))
        return results

    def all_passed(self, results: List[CheckResult]) -> bool:
        return len(results) > 0 and all(r.passed for r in results)

    def _run_check(self, check: Dict[str, Any]) -> CheckResult:
        ctype = check.get("type", "")
        method = getattr(self, f"{CHECK_METHOD_PREFIX}{ctype}", None)
        if method is None:
            return CheckResult(False, f"Unknown check type '{ctype}' in content file.", ctype)
        try:
            return method(check)
        except Exception as e:  # noqa: BLE001
            return CheckResult(False, f"Error while checking: {e}", ctype)

    # ---- individual check implementations ---------------------------------

    def _get(self, check) -> Optional[dict]:
        return self.cluster.get_resource(check["kind"], check["name"], check.get("namespace"))

    def _label(self, check) -> str:
        ns = f" -n {check['namespace']}" if check.get("namespace") else ""
        return f"{check['kind']}/{check['name']}{ns}"

    @declares_fields(required=("kind", "name"), optional=("namespace",))
    def _check_resource_exists(self, check) -> CheckResult:
        obj = self._get(check)
        if obj:
            return CheckResult(True, f"{self._label(check)} exists.", "resource_exists")
        return CheckResult(False, f"{self._label(check)} was not found.", "resource_exists")

    @declares_fields(required=("kind", "name"), optional=("namespace",))
    def _check_resource_not_exists(self, check) -> CheckResult:
        obj = self._get(check)
        if not obj:
            return CheckResult(True, f"{self._label(check)} correctly absent.", "resource_not_exists")
        return CheckResult(False, f"{self._label(check)} still exists.", "resource_not_exists")

    @declares_fields(required=("kind", "name", "jsonpath", "expected"), optional=("namespace",))
    def _check_jsonpath_equals(self, check) -> CheckResult:
        obj = self._get(check)
        if not obj:
            return CheckResult(False, f"{self._label(check)} not found.", "jsonpath_equals")
        value = self.cluster.jsonpath(obj, check["jsonpath"])
        expected = check["expected"]
        if value == expected or str(value) == str(expected):
            return CheckResult(True, f"{check['jsonpath']} == {expected!r}.", "jsonpath_equals")
        return CheckResult(False, f"{check['jsonpath']} was {value!r}, expected {expected!r}.", "jsonpath_equals")

    @declares_fields(required=("kind", "name", "jsonpath", "expected"), optional=("namespace",))
    def _check_jsonpath_contains(self, check) -> CheckResult:
        obj = self._get(check)
        if not obj:
            return CheckResult(False, f"{self._label(check)} not found.", "jsonpath_contains")
        value = self.cluster.jsonpath(obj, check["jsonpath"])
        expected = check["expected"]
        if value is not None and expected in value:
            return CheckResult(True, f"{check['jsonpath']} contains {expected!r}.", "jsonpath_contains")
        return CheckResult(False, f"{check['jsonpath']} ({value!r}) does not contain {expected!r}.", "jsonpath_contains")

    @declares_fields(required=("kind", "name", "jsonpath", "expected"), optional=("namespace",))
    def _check_jsonpath_gte(self, check) -> CheckResult:
        obj = self._get(check)
        if not obj:
            return CheckResult(False, f"{self._label(check)} not found.", "jsonpath_gte")
        value = self.cluster.jsonpath(obj, check["jsonpath"])
        expected = check["expected"]
        try:
            ok = float(value) >= float(expected)
        except (TypeError, ValueError):
            ok = False
        if ok:
            return CheckResult(True, f"{check['jsonpath']} = {value} >= {expected}.", "jsonpath_gte")
        return CheckResult(False, f"{check['jsonpath']} = {value}, expected >= {expected}.", "jsonpath_gte")

    @declares_fields(required=("name",), optional=("namespace",))
    def _check_pod_running(self, check) -> CheckResult:
        ns = check.get("namespace", "default")
        obj = self.cluster.get_resource("pod", check["name"], ns)
        if not obj:
            return CheckResult(False, f"pod/{check['name']} not found.", "pod_running")
        phase = (obj.get("status") or {}).get("phase")
        if phase == "Running":
            return CheckResult(True, f"pod/{check['name']} is Running.", "pod_running")
        return CheckResult(False, f"pod/{check['name']} is {phase or 'unknown'}.", "pod_running")

    @declares_fields(required=("kind", "name", "expected"), optional=("namespace",))
    def _check_replica_count(self, check) -> CheckResult:
        ns = check.get("namespace", "default")
        obj = self.cluster.get_resource(check["kind"], check["name"], ns)
        if not obj:
            return CheckResult(False, f"{self._label(check)} not found.", "replica_count")
        ready = (obj.get("status") or {}).get("readyReplicas", 0) or 0
        expected = check["expected"]
        if ready == expected:
            return CheckResult(True, f"{self._label(check)} has {ready} ready replicas.", "replica_count")
        return CheckResult(False, f"{self._label(check)} has {ready} ready replicas, expected {expected}.", "replica_count")

    @declares_fields(required=("kind", "name", "key"), optional=("namespace", "value"))
    def _check_label_exists(self, check) -> CheckResult:
        obj = self._get(check)
        if not obj:
            return CheckResult(False, f"{self._label(check)} not found.", "label_exists")
        labels = (obj.get("metadata") or {}).get("labels") or {}
        key = check["key"]
        expected_value = check.get("value")
        if key not in labels:
            return CheckResult(False, f"label '{key}' not present on {self._label(check)}.", "label_exists")
        if expected_value is not None and labels[key] != expected_value:
            return CheckResult(False, f"label '{key}' = {labels[key]!r}, expected {expected_value!r}.", "label_exists")
        return CheckResult(True, f"label '{key}'{'=' + expected_value if expected_value else ''} present.", "label_exists")

    @declares_fields(required=("kind", "name", "key"), optional=("namespace",))
    def _check_annotation_exists(self, check) -> CheckResult:
        obj = self._get(check)
        if not obj:
            return CheckResult(False, f"{self._label(check)} not found.", "annotation_exists")
        annotations = (obj.get("metadata") or {}).get("annotations") or {}
        key = check["key"]
        if key in annotations:
            return CheckResult(True, f"annotation '{key}' present.", "annotation_exists")
        return CheckResult(False, f"annotation '{key}' not present on {self._label(check)}.", "annotation_exists")

    @declares_fields(required=("kind", "name", "expected"), optional=("namespace", "container", "match"))
    def _check_container_image(self, check) -> CheckResult:
        obj = self._get(check)
        if not obj:
            return CheckResult(False, f"{self._label(check)} not found.", "container_image")
        spec = obj.get("spec") or {}
        # Works for Pod (spec.containers) and Deployment/DaemonSet/StatefulSet
        # (spec.template.spec.containers)
        containers = (
            spec.get("containers")
            if "containers" in spec
            else ((spec.get("template") or {}).get("spec") or {}).get("containers")
        ) or []
        container_name = check.get("container")
        expected_image = check["expected"]
        # Exact by default, so a near-miss like 'busybox:1.36-does-not-exist'
        # doesn't satisfy 'busybox:1.36'; 'match: contains' opts in to substring.
        contains = check.get("match") == "contains"
        for c in containers:
            if container_name is None or c.get("name") == container_name:
                image = c.get("image") or ""
                if (expected_image in image) if contains else (image == expected_image):
                    return CheckResult(True, f"container image matches '{expected_image}'.", "container_image")
        wanted = "containing " if contains else ""
        return CheckResult(False, f"no matching container with image {wanted}'{expected_image}'.", "container_image")

    @declares_fields(required=("kind", "name", "resource_name", "expected"),
                     optional=("namespace", "container", "resource_type"))
    def _check_container_resources(self, check) -> CheckResult:
        """Verify a container declares the given resource request/limit,
        e.g. {resource_type: limits, resource_name: memory, expected: 256Mi}"""
        obj = self._get(check)
        if not obj:
            return CheckResult(False, f"{self._label(check)} not found.", "container_resources")
        spec = obj.get("spec") or {}
        containers = (
            spec.get("containers")
            if "containers" in spec
            else ((spec.get("template") or {}).get("spec") or {}).get("containers")
        ) or []
        container_name = check.get("container")
        rtype = check.get("resource_type", "requests")
        rname = check["resource_name"]
        expected = check["expected"]
        for c in containers:
            if container_name is None or c.get("name") == container_name:
                value = ((c.get("resources") or {}).get(rtype) or {}).get(rname)
                if value == expected:
                    return CheckResult(True, f"{rtype}.{rname} = {value}.", "container_resources")
                elif value is not None:
                    return CheckResult(False, f"{rtype}.{rname} = {value}, expected {expected}.", "container_resources")
        return CheckResult(False, f"no container declares {rtype}.{rname}.", "container_resources")

    @declares_fields(required=("command", "expected"))
    def _check_command_output_contains(self, check) -> CheckResult:
        output = self.cluster.run_raw(check["command"])
        expected = check["expected"]
        if expected in output:
            return CheckResult(True, f"command output contains '{expected}'.", "command_output_contains")
        return CheckResult(False, f"command output did not contain '{expected}'.\n    Output was:\n    {output.strip()[:400]}", "command_output_contains")

    @declares_fields(required=("command", "expected"))
    def _check_command_output_not_contains(self, check) -> CheckResult:
        output = self.cluster.run_raw(check["command"])
        expected = check["expected"]
        if expected not in output:
            return CheckResult(True, f"command output correctly omits '{expected}'.", "command_output_not_contains")
        return CheckResult(False, f"command output unexpectedly contains '{expected}'.", "command_output_not_contains")

    @declares_fields(required=("kind", "name", "jsonpath"), optional=("namespace",))
    def _check_field_absent(self, check) -> CheckResult:
        obj = self._get(check)
        if not obj:
            return CheckResult(False, f"{self._label(check)} not found.", "field_absent")
        value = self.cluster.jsonpath(obj, check["jsonpath"])
        if value is None:
            return CheckResult(True, f"{check['jsonpath']} is absent as expected.", "field_absent")
        return CheckResult(False, f"{check['jsonpath']} unexpectedly set to {value!r}.", "field_absent")

    @declares_fields(required=("question",), optional=("expected", "command", "accept"))
    def _check_answer(self, check) -> CheckResult:
        """Ask the learner `question` and grade the reply. The right answer is
        either `expected` (fixed in the content) or the trimmed output of
        `command` (computed from live state); `accept` lists other accepted
        answers. A wrong reply never reveals the answer."""
        question = check["question"]
        has_expected, has_command = "expected" in check, "command" in check
        if has_expected == has_command:
            return CheckResult(False, "This answer check needs exactly one of 'expected' and 'command' in the content file.", "answer")
        if self.ask is None:
            return CheckResult(False, "This exercise needs to ask you a question, but this game has no way to ask it.", "answer")
        if has_command:
            output = self.cluster.run_raw(check["command"])
            if _unreadable(output):
                return CheckResult(False, "Couldn't read the cluster to work out the right answer, so your reply wasn't graded. Check the cluster is reachable and try again.", "answer")
            right = [output.strip()]
        else:
            right = [check["expected"]]
        right += check.get("accept") or []
        reply = self.ask(question)
        if normalize_answer(reply) in {normalize_answer(r) for r in right}:
            return CheckResult(True, "Correct answer.", "answer")
        return CheckResult(False, "That's not it. Run the command and read the answer from the cluster's own output.", "answer")
