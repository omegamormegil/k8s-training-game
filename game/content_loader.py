"""Loads Module/Objective/Task definitions out of the content/*.yaml files."""
import os
from typing import List, Optional

import yaml

from .models import Module, Objective, Task
from .validator import known_check_types

HINT_LADDER_LENGTH = 4  # concept, discovery nudge, partial answer, full answer


def load_module(path: str) -> Module:
    with open(path, "r") as f:
        data = yaml.safe_load(f)

    objectives = []
    for obj in data.get("objectives", []):
        tasks = []
        for t in obj.get("tasks", []):
            tasks.append(
                Task(
                    id=t["id"],
                    prompt=t["prompt"].strip(),
                    checks=t.get("checks", []),
                    hints=t.get("hints", []) or [],
                    setup=t.get("setup", []) or [],
                    cleanup=t.get("cleanup", []) or [],
                    points=t.get("points", 1),
                    exam_tip=(t.get("exam_tip") or "").strip(),
                )
            )
        objectives.append(Objective(id=obj["id"], title=obj["title"], tasks=tasks))

    return Module(
        id=data["id"],
        title=data["title"],
        exam=data["exam"],
        weight=data.get("weight", 0),
        objectives=objectives,
    )


def load_all_modules(content_dir: str, exam: Optional[str] = None) -> List[Module]:
    """Walk content_dir for *.yaml files and load them, optionally filtered by exam."""
    modules = []
    for root, _dirs, files in os.walk(content_dir):
        for fname in sorted(files):
            if fname.endswith((".yaml", ".yml")):
                path = os.path.join(root, fname)
                try:
                    module = load_module(path)
                except Exception as e:  # noqa: BLE001 - surfacing bad content files is useful
                    raise RuntimeError(f"Failed to load content file {path}: {e}") from e
                if exam is None or module.exam.lower() == exam.lower():
                    modules.append(module)
    modules.sort(key=lambda m: m.id)
    return modules


def find_content_problems(modules: List[Module]) -> List[str]:
    """Return a human-readable description of every problem in the loaded
    content, or an empty list if it's all well-formed."""
    check_types = known_check_types()
    problems = []
    seen = set()
    for module in modules:
        for task in module.all_tasks():
            if task.id in seen:
                problems.append(f"{task.id}: id is used by more than one Exercise")
            seen.add(task.id)
            if not task.prompt.strip():
                problems.append(f"{task.id}: has an empty prompt")
            if len(task.hints) != HINT_LADDER_LENGTH:
                problems.append(f"{task.id}: has {len(task.hints)} hints, expected {HINT_LADDER_LENGTH} (the Hint ladder)")
            if not task.checks:
                problems.append(f"{task.id}: has no checks, so it can never be graded")
            for check in task.checks:
                if check.get("type") not in check_types:
                    problems.append(f"{task.id}: unknown check type {check.get('type')!r}")
    return problems
