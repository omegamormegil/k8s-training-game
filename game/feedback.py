"""Feedback: the learner's optional note on an Exercise (a one-line comment
and an optional 1-5 rating), appended as Markdown to a local file the
maintainer can collect. The game only ever writes the file, never reads it
back, and resets leave it alone."""
import os
from datetime import datetime, timezone
from typing import Dict, Iterable, Optional, Tuple

from . import __version__
from .models import HINT_LADDER, Exercise, Track
from .progress import ASSISTED, DEFAULT_PATH as PROGRESS_PATH, MASTERED, NOT_COMPLETED, ProgressTracker

DEFAULT_PATH = os.path.join(os.path.dirname(PROGRESS_PATH), "feedback.md")

_LEVEL_NAMES = {NOT_COMPLETED: "Not completed", ASSISTED: "Assisted", MASTERED: "Mastered"}


class FeedbackLog:
    """Appends Feedback entries to the file at path. The Tracks let each
    entry name its Exercise's Track and Competency."""

    def __init__(self, path: str = DEFAULT_PATH, tracks: Iterable[Track] = ()):
        self.path = path
        self._where: Dict[str, Tuple[str, str]] = {
            exercise.id: (track.name, competency.title)
            for track in tracks
            for domain in track.domains
            for competency in domain.competencies
            for exercise in competency.exercises
        }

    def record(self, exercise: Exercise, progress: ProgressTracker, rating: Optional[int], comment: str,
               now: Optional[datetime] = None) -> str:
        """Appends one entry and returns the file's path."""
        entry = self._entry(exercise, progress, rating, comment, now or datetime.now(timezone.utc))
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "a") as f:
            f.write(entry)
        return self.path

    def _entry(self, exercise: Exercise, progress: ProgressTracker, rating: Optional[int], comment: str,
               now: datetime) -> str:
        track, competency = self._where.get(exercise.id, ("unknown", "unknown"))
        # The current Attempt's own Completion level, not the best so far.
        hints = progress.attempt_hints(exercise.id)
        passed = progress.attempt_passed(exercise.id)
        level = NOT_COMPLETED if not passed else MASTERED if hints == 0 else ASSISTED
        hint_level = f"{hints} ({HINT_LADDER[min(hints, len(HINT_LADDER)) - 1]})" if hints else "none"
        return (
            f"## Feedback on {exercise.id}\n"
            "\n"
            f"- **When:** {now.astimezone(timezone.utc):%Y-%m-%d %H:%M} UTC\n"
            f"- **Track:** {track}\n"
            f"- **Competency:** {competency}\n"
            f"- **Exercise:** {exercise.id}\n"
            f"- **Attempt:** {'passed' if passed else 'not passed'}, {_LEVEL_NAMES[level]}\n"
            f"- **Hint level:** {hint_level}\n"
            f"- **Version:** {__version__}\n"
            f"- **Rating:** {f'{rating}/5' if rating else 'none'}\n"
            "\n"
            f"> {comment}\n"
            "\n"
        )
