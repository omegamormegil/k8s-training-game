"""Milestones: the Competency, Domain and Track a pass has just mastered (see
Mastery in GLOSSARY.md), so the game can celebrate them. Mastering a
Competency plays a Competency celebration and mastering a Track the Track
finale (both Pools, see game.rewards.POOLS); mastering a Domain gets a
one-line message."""
from dataclasses import dataclass
from typing import Iterable, Optional

from .models import Competency, Domain, Track
from .progress import MASTERED, ProgressTracker


@dataclass(frozen=True)
class Milestones:
    """What one pass mastered, each None if it didn't. Mastering a Track's
    last Exercise also masters its Domain and Competency."""

    competency: Optional[Competency] = None
    domain: Optional[Domain] = None
    track: Optional[Track] = None

    def __bool__(self) -> bool:
        return any((self.competency, self.domain, self.track))


def milestones_reached(exercise_id: str, tracks: Iterable[Track], progress: ProgressTracker) -> Milestones:
    """The Competency, Domain and Track this Exercise belongs to that are now
    mastered: every Exercise in them is Mastered. Ask only right after a pass
    took the Exercise to Mastered for the first time; then, as every other
    Exercise in them was already Mastered, this pass is what mastered them."""
    if progress.completion_level(exercise_id) != MASTERED:
        return Milestones()

    def mastered(exercises) -> bool:
        return all(progress.completion_level(e.id) == MASTERED for e in exercises)

    for track in tracks:
        for domain in track.domains:
            for competency in domain.competencies:
                if any(e.id == exercise_id for e in competency.exercises):
                    return Milestones(
                        competency=competency if mastered(competency.exercises) else None,
                        domain=domain if mastered(domain.all_exercises()) else None,
                        track=track if mastered(track.all_exercises()) else None,
                    )
    return Milestones()
