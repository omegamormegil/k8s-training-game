"""Feedback: the learner's optional note on an Exercise (a one-line comment
and an optional 1-5 rating), appended as Markdown to a local file the
maintainer can collect. The game only ever writes the file, never reads it
back, and resets leave it alone."""
import os
from datetime import datetime, timezone
from typing import Iterable, NamedTuple, Optional

from . import __version__
from .models import Exercise, Track
from .progress import DEFAULT_PATH as PROGRESS_PATH, LEVEL_NAMES, ProgressTracker, hint_level_name
from .review import review_entries

DEFAULT_PATH = os.path.join(os.path.dirname(PROGRESS_PATH), "feedback.md")


class Feedback(NamedTuple):
    rating: Optional[int]  # 1-5, or None when skipped
    comment: str


class FeedbackLog:
    """Appends Feedback entries to the file at path. The Tracks let each
    entry name its Exercise's Track and Competency."""

    def __init__(self, path: str = DEFAULT_PATH, tracks: Iterable[Track] = ()):
        self.path = path
        self.tracks = list(tracks)

    def record(self, exercise: Exercise, progress: ProgressTracker, feedback: Feedback,
               now: Optional[datetime] = None) -> str:
        """Appends one entry and returns the file's path. Raises OSError if
        the file can't be written."""
        entry = self._entry(exercise, progress, feedback, now or datetime.now(timezone.utc))
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "a") as f:
            f.write(entry)
        return self.path

    def _entry(self, exercise: Exercise, progress: ProgressTracker, feedback: Feedback, now: datetime) -> str:
        where = next((e for e in review_entries(self.tracks, progress) if e.exercise.id == exercise.id), None)
        track, competency = (where.track.name, where.competency.title) if where else ("unknown", "unknown")
        hints = progress.attempt_hints(exercise.id)
        passed = progress.attempt_passed(exercise.id)
        return (
            f"## Feedback on {exercise.id}\n"
            "\n"
            f"- **When:** {now.astimezone(timezone.utc):%Y-%m-%d %H:%M} UTC\n"
            f"- **Track:** {track}\n"
            f"- **Competency:** {competency}\n"
            f"- **Exercise:** {exercise.id}\n"
            f"- **Attempt:** {'passed' if passed else 'not passed'}, {LEVEL_NAMES[progress.attempt_level(exercise.id)]}\n"
            f"- **Hint level:** {hint_level_name(hints) if hints else 'none'}\n"
            f"- **Version:** {__version__}\n"
            f"- **Rating:** {f'{feedback.rating}/5' if feedback.rating else 'none'}\n"
            "\n"
            f"> {feedback.comment}\n"
            "\n"
        )
