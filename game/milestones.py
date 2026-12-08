"""Milestones: the Competency, Domain and Track a pass has just mastered (see
Mastery in GLOSSARY.md), so the game can celebrate them. Mastering a
Competency plays a Competency celebration and mastering a Track the Track
finale (both Pools, see game.rewards.POOLS); each one mastered, a Domain
included, gets a one-line message."""
from dataclasses import dataclass
from typing import Iterable, List, Optional, Tuple

from .models import Competency, Domain, Exercise, Track
from .progress import ProgressTracker
from .review import review_entries


@dataclass(frozen=True)
class Milestones:
    """What one pass mastered, each None if it didn't. Mastering a Track's
    last Exercise also masters its Domain and Competency."""

    competency: Optional[Competency] = None
    domain: Optional[Domain] = None
    track: Optional[Track] = None

    def __bool__(self) -> bool:
        return bool(self.mastered())

    def mastered(self) -> List[Tuple[str, str]]:
        """(kind, title) of each one mastered, smallest first, e.g.
        [("Competency", "Volumes"), ("Domain", "Storage"), ("Track", "CKA")]."""
        named = (
            ("Competency", self.competency and self.competency.title),
            ("Domain", self.domain and self.domain.title),
            ("Track", self.track and self.track.name),
        )
        return [(kind, title) for kind, title in named if title is not None]


def _mastered(exercises: Iterable[Exercise], progress: ProgressTracker) -> bool:
    """Every one is Mastered; a group with no Exercises never is."""
    counts = progress.level_counts(e.id for e in exercises)
    return counts.total > 0 and counts.mastered == counts.total


def milestones_reached(exercise_id: str, tracks: Iterable[Track], progress: ProgressTracker) -> Milestones:
    """The Competency, Domain and Track this Exercise belongs to that are now
    mastered. Ask only right after a pass took the Exercise to Mastered for
    the first time; then, as every other Exercise in them was already
    Mastered, this pass is what mastered them."""
    entry = next((e for e in review_entries(tracks, progress) if e.exercise.id == exercise_id), None)
    if entry is None or not _mastered([entry.exercise], progress):
        return Milestones()
    domain = next(d for d in entry.track.domains if any(c is entry.competency for c in d.competencies))
    return Milestones(
        competency=entry.competency if _mastered(entry.competency.exercises, progress) else None,
        domain=domain if _mastered(domain.all_exercises(), progress) else None,
        track=entry.track if _mastered(entry.track.all_exercises(), progress) else None,
    )
