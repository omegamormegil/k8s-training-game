"""Review: which Exercises the learner can go back to, Track by Track. The
in-game Review screen and the `status` command both list these, rendered by
ui.show_review."""
from typing import Iterable, List, NamedTuple

from .models import Competency, Exercise, Track
from .progress import MASTERED, ProgressTracker


class ReviewEntry(NamedTuple):
    track: Track
    competency: Competency
    exercise: Exercise


def review_entries(tracks: Iterable[Track], progress: ProgressTracker, not_mastered: bool = False) -> List[ReviewEntry]:
    """Every Exercise in the Tracks, in Track -> Competency -> Exercise order.
    With not_mastered, only those whose Completion level isn't Mastered."""
    return [
        ReviewEntry(track, competency, exercise)
        for track in tracks
        for domain in track.domains
        for competency in domain.competencies
        for exercise in competency.exercises
        if not (not_mastered and progress.completion_level(exercise.id) == MASTERED)
    ]
