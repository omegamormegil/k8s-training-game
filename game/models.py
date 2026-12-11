"""Data models for the k8s-quest content tree (terms as in GLOSSARY.md).

Hierarchy:  Track (a curriculum, e.g. "CKA"; one folder under content/)
              -> Domain (a category of competencies, e.g. "Workloads & Scheduling")
                   -> Competency (a specific skill within that domain)
                        -> Exercise (one concrete, checkable piece of work)
"""
import re
from dataclasses import dataclass, field, replace
from typing import List, Dict, Any, Optional, Set

# A Variant's value in an Exercise's text: {{name}}. Other braces (jsonpath's
# {.spec}, kubectl go-templates' {{.metadata.name}}) don't match.
PLACEHOLDER = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")

# The Hint ladder: every Exercise's hints, least to most help. Hint level n
# is HINT_LADDER[n - 1].
HINT_LADDER = ("Concept", "Discovery nudge", "Partial answer", "Full answer")


@dataclass
class DocLink:
    url: str
    title: str = ""     # shown as the link text; the URL is shown when empty


@dataclass
class Exercise:
    id: str
    prompt: str
    checks: List[Dict[str, Any]] = field(default_factory=list)
    hints: List[str] = field(default_factory=list)
    setup: List[str] = field(default_factory=list)      # shell commands run when the exercise starts from its starting state
    cleanup: List[str] = field(default_factory=list)    # shell commands run when the exercise is reset
    exam_tip: str = ""
    needs_no_cleanup: bool = False   # declared 'cleanup: none': the exercise only reads cluster state
    folded_hints: List[int] = field(default_factory=list)  # hints written with '>' in the YAML (numbered from 1)
    docs: List[DocLink] = field(default_factory=list)  # the official docs section(s) this Exercise practises
    variants: List[Dict[str, Any]] = field(default_factory=list)  # the values each Attempt plays with (docs/adr/0003)

    def for_variant(self, number: int) -> "Exercise":
        """The Exercise as Variant number plays it (counting from 0, wrapping
        round): every {{placeholder}} in its text, commands and checks filled
        in. An Exercise without Variants is returned as it is."""
        if not self.variants:
            return self
        values = self.variants[number % len(self.variants)]
        fill = lambda value: _fill(value, values)  # noqa: E731
        return replace(
            self,
            prompt=fill(self.prompt), hints=fill(self.hints), setup=fill(self.setup),
            cleanup=fill(self.cleanup), checks=fill(self.checks), exam_tip=fill(self.exam_tip),
        )

    def placeholders(self) -> Set[str]:
        """Every {{placeholder}} name the Exercise's text, commands and checks use."""
        found: Set[str] = set()
        _walk_strings([self.prompt, self.hints, self.setup, self.cleanup, self.checks, self.exam_tip],
                      lambda text: found.update(PLACEHOLDER.findall(text)))
        return found


@dataclass
class Competency:
    id: str
    title: str
    exercises: List[Exercise] = field(default_factory=list)


@dataclass
class Domain:
    id: str
    title: str
    competencies: List[Competency] = field(default_factory=list)
    exam_weight: Optional[int] = None   # percentage of the exam's score; only in Tracks that follow an exam

    def all_exercises(self) -> List[Exercise]:
        return [e for c in self.competencies for e in c.exercises]


@dataclass
class Track:
    id: str             # the Track's folder name under content/
    name: str
    description: str = ""
    follows_exam: bool = False
    domains: List[Domain] = field(default_factory=list)

    def all_exercises(self) -> List[Exercise]:
        return [e for d in self.domains for e in d.all_exercises()]


def _fill(value: Any, values: Dict[str, Any]) -> Any:
    """value with every {{placeholder}} replaced, through lists and dicts. A
    string that is nothing but one placeholder takes the value as it is, so a
    number stays a number for checks that compare numbers."""
    if isinstance(value, str):
        whole = PLACEHOLDER.fullmatch(value)
        if whole and whole.group(1) in values:
            return values[whole.group(1)]
        return PLACEHOLDER.sub(lambda m: str(values.get(m.group(1), m.group(0))), value)
    if isinstance(value, list):
        return [_fill(item, values) for item in value]
    if isinstance(value, dict):
        return {key: _fill(item, values) for key, item in value.items()}
    return value


def _walk_strings(value: Any, visit) -> None:
    if isinstance(value, str):
        visit(value)
    elif isinstance(value, list):
        for item in value:
            _walk_strings(item, visit)
    elif isinstance(value, dict):
        for item in value.values():
            _walk_strings(item, visit)

