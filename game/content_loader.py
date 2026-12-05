"""Loads Domain/Competency/Exercise definitions out of the content/*.yaml files."""
import os
from typing import List, Optional

import yaml

from .models import Competency, Domain, Exercise
from .validator import known_check_types

HINT_LADDER_LENGTH = 4  # concept, discovery nudge, partial answer, full answer


def load_domain(path: str) -> Domain:
    with open(path, "r") as f:
        data = yaml.safe_load(f)

    competencies = []
    for comp in data.get("competencies", []):
        exercises = []
        for e in comp.get("exercises", []):
            exercises.append(
                Exercise(
                    id=e["id"],
                    prompt=e["prompt"].strip(),
                    checks=e.get("checks", []),
                    hints=e.get("hints", []) or [],
                    setup=e.get("setup", []) or [],
                    cleanup=e.get("cleanup", []) or [],
                    exam_tip=(e.get("exam_tip") or "").strip(),
                )
            )
        competencies.append(Competency(id=comp["id"], title=comp["title"], exercises=exercises))

    return Domain(
        id=data["id"],
        title=data["title"],
        exam=data["exam"],
        weight=data.get("weight", 0),
        competencies=competencies,
    )


def load_all_domains(content_dir: str, exam: Optional[str] = None) -> List[Domain]:
    """Walk content_dir for *.yaml files and load them, optionally filtered by exam."""
    domains = []
    for root, _dirs, files in os.walk(content_dir):
        for fname in sorted(files):
            if fname.endswith((".yaml", ".yml")):
                path = os.path.join(root, fname)
                try:
                    domain = load_domain(path)
                except Exception as e:  # noqa: BLE001 - surfacing bad content files is useful
                    raise RuntimeError(f"Failed to load content file {path}: {e}") from e
                if exam is None or domain.exam.lower() == exam.lower():
                    domains.append(domain)
    domains.sort(key=lambda d: d.id)
    return domains


def find_content_problems(domains: List[Domain]) -> List[str]:
    """Return a human-readable description of every problem in the loaded
    content, or an empty list if it's all well-formed."""
    check_types = known_check_types()
    problems = []
    seen = set()
    for domain in domains:
        if not domain.competencies:
            problems.append(f"{domain.id}: has no Competencies (check it uses 'competencies:' and 'exercises:')")
        for exercise in domain.all_exercises():
            if exercise.id in seen:
                problems.append(f"{exercise.id}: id is used by more than one Exercise")
            seen.add(exercise.id)
            if not exercise.prompt.strip():
                problems.append(f"{exercise.id}: has an empty prompt")
            if len(exercise.hints) != HINT_LADDER_LENGTH:
                problems.append(f"{exercise.id}: has {len(exercise.hints)} hints, expected {HINT_LADDER_LENGTH} (the Hint ladder)")
            if not exercise.checks:
                problems.append(f"{exercise.id}: has no checks, so it can never be graded")
            for check in exercise.checks:
                if check.get("type") not in check_types:
                    problems.append(f"{exercise.id}: unknown check type {check.get('type')!r}")
    return problems
