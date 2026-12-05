"""Data models for the k8s-quest content tree (terms as in GLOSSARY.md).

Hierarchy:  Domain (a category of competencies, e.g. "Workloads & Scheduling")
              -> Competency (a specific skill within that domain)
                   -> Exercise (one concrete, checkable piece of work)
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any


@dataclass
class Exercise:
    id: str
    prompt: str
    checks: List[Dict[str, Any]] = field(default_factory=list)
    hints: List[str] = field(default_factory=list)
    setup: List[str] = field(default_factory=list)      # shell commands run once when the exercise is opened
    cleanup: List[str] = field(default_factory=list)    # shell commands run when the exercise is reset
    exam_tip: str = ""

    @property
    def is_manual(self) -> bool:
        return any(c.get("type") == "manual" for c in self.checks)


@dataclass
class Competency:
    id: str
    title: str
    exercises: List[Exercise] = field(default_factory=list)


@dataclass
class Domain:
    id: str
    title: str
    exam: str          # "CKA" or "CKAD"
    weight: int         # percentage weight in the real exam, for context
    competencies: List[Competency] = field(default_factory=list)

    def all_exercises(self) -> List[Exercise]:
        return [e for c in self.competencies for e in c.exercises]
