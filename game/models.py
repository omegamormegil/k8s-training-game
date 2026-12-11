"""Data models for the k8s-quest content tree (terms as in GLOSSARY.md).

Hierarchy:  Track (a curriculum, e.g. "CKA"; one folder under content/)
              -> Domain (a category of competencies, e.g. "Workloads & Scheduling")
                   -> Competency (a specific skill within that domain)
                        -> Exercise (one concrete, checkable piece of work)
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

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
