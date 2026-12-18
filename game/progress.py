"""Tracks the learner's Progress: each Exercise's Completion level and the
current Attempt's hints, and the Story's place with the Chapter each Exercise
earned, persisted as JSON so progress survives across sessions."""
import json
import os
from datetime import datetime, timezone
from typing import Iterable, NamedTuple, Optional, Tuple

from .models import HINT_LADDER

DEFAULT_PATH = os.path.expanduser("~/.k8s_learning_game/progress.json")

# Completion levels, worst to best.
NOT_COMPLETED = "not_completed"
ASSISTED = "assisted"
MASTERED = "mastered"
_RANK = {NOT_COMPLETED: 0, ASSISTED: 1, MASTERED: 2}
LEVEL_NAMES = {NOT_COMPLETED: "Not completed", ASSISTED: "Assisted", MASTERED: "Mastered"}


def hint_level_name(hint_level: int) -> str:
    """A Hint level with its rung of the Hint ladder, e.g. `2 (Discovery nudge)`."""
    return f"{hint_level} ({HINT_LADDER[min(hint_level, len(HINT_LADDER)) - 1]})"


def _level_for(hints: int) -> str:
    """The Completion level a pass earns after revealing this many hints."""
    return MASTERED if hints == 0 else ASSISTED


class LevelCounts(NamedTuple):
    completed: int  # Assisted + Mastered
    mastered: int
    total: int


def _migrate(entry: dict) -> dict:
    """Upgrades an entry from the old format ({"complete": true, ...}),
    which didn't track hints, to Assisted with an unknown Hint level. Its
    Attempt counts as finished so re-checking can't promote it to
    Mastered."""
    if "complete" not in entry:
        return entry
    if not entry["complete"]:
        return {}
    return {
        "level": ASSISTED,
        "hint_level": None,
        "completed_at": entry.get("completed_at"),
        "attempt": {"hints_revealed": 0, "passed": True},
    }


def _load_story(raw) -> dict:
    """The Story's place and each Exercise's Chapter, dropping anything
    malformed."""
    if not isinstance(raw, dict):
        return _new_story()
    reached = raw.get("reached")
    chapters = raw.get("chapters")
    return {
        "reached": reached if isinstance(reached, int) and not isinstance(reached, bool) else 0,
        "chapters": {
            k: v for k, v in (chapters.items() if isinstance(chapters, dict) else ())
            if isinstance(v, int) and not isinstance(v, bool)
        },
    }


def _new_story() -> dict:
    return {"reached": 0, "chapters": {}}


class ProgressTracker:
    """Each Exercise's Completion level and current Attempt, keyed by Exercise
    id, plus the Story: how far it has reached (the number of the latest
    Chapter a first completion played) and the Chapter each Exercise earned,
    kept under the STORY_KEY entry of the JSON file."""

    STORY_KEY = "_story"  # not an Exercise id: those are like cka-05-app-t1

    def __init__(self, path: str = DEFAULT_PATH):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.story = _new_story()
        self.data = self._load()

    def _load(self) -> dict:
        if os.path.exists(self.path):
            try:
                with open(self.path, "r") as f:
                    data = json.load(f)
            except (json.JSONDecodeError, OSError):
                return {}
            if isinstance(data, dict):
                self.story = _load_story(data.pop(self.STORY_KEY, None))
                return {k: _migrate(v) for k, v in data.items() if isinstance(v, dict)}
        return {}

    def save(self) -> None:
        data = dict(self.data)
        if self.story != _new_story():
            data[self.STORY_KEY] = self.story
        with open(self.path, "w") as f:
            json.dump(data, f, indent=2)

    def _entry(self, exercise_id: str) -> dict:
        return self.data.setdefault(exercise_id, {})

    def _attempt(self, exercise_id: str) -> dict:
        return self._entry(exercise_id).setdefault("attempt", {"hints_revealed": 0, "passed": False})

    def completion_level(self, exercise_id: str) -> str:
        return self.data.get(exercise_id, {}).get("level", NOT_COMPLETED)

    def best_hint_level(self, exercise_id: str) -> Optional[int]:
        """The highest Hint level revealed in the Attempt that earned the
        current Completion level, if it's Assisted (None when Mastered,
        not completed, or unknown)."""
        return self.data.get(exercise_id, {}).get("hint_level")

    def has_started(self) -> bool:
        """True once any Exercise has saved Progress, which opening it (starting
        an Attempt) gives it."""
        return bool(self.data)

    def is_complete(self, exercise_id: str) -> bool:
        return self.completion_level(exercise_id) != NOT_COMPLETED

    def start_attempt(self, exercise_id: str) -> bool:
        """Starts an Attempt the first time an Exercise is opened and returns
        True, meaning the Exercise starts from its starting state. An Attempt
        already under way (or finished) is left alone and False is
        returned."""
        if "attempt" in self.data.get(exercise_id, {}):
            return False
        self._attempt(exercise_id)
        self.save()
        return True

    def record_hint(self, exercise_id: str, hint_level: int) -> None:
        """Records that a Hint level (1-4) was revealed in the current
        Attempt."""
        attempt = self._attempt(exercise_id)
        attempt["hints_revealed"] = max(attempt["hints_revealed"], hint_level)
        self.save()

    def attempt_hints(self, exercise_id: str) -> int:
        """The highest Hint level revealed so far in the current Attempt
        (0 if none)."""
        return self.data.get(exercise_id, {}).get("attempt", {}).get("hints_revealed", 0)

    def attempt_passed(self, exercise_id: str) -> bool:
        """Whether the current Attempt has passed. A passed Attempt is
        finished: only an Exercise reset starts a new one."""
        return self.data.get(exercise_id, {}).get("attempt", {}).get("passed", False)

    def attempt_level(self, exercise_id: str) -> str:
        """The current Attempt's own Completion level: what its pass earned,
        or Not completed until it passes. Not the best level so far."""
        if not self.attempt_passed(exercise_id):
            return NOT_COMPLETED
        # Never above the best level: a migrated Attempt counts as passed
        # with no hints, though its level is Assisted.
        return min(_level_for(self.attempt_hints(exercise_id)), self.completion_level(exercise_id), key=_RANK.get)

    def record_pass(self, exercise_id: str) -> str:
        """Records that the current Attempt passed and returns the Completion
        level it earned. The best level ever reached is kept, and re-checking
        a finished Attempt changes nothing."""
        attempt = self._attempt(exercise_id)
        hints = attempt["hints_revealed"]
        level = _level_for(hints)
        if attempt["passed"]:
            return level
        attempt["passed"] = True
        entry = self._entry(exercise_id)
        if self._is_better(entry, level, hints):
            entry["level"] = level
            entry["hint_level"] = hints or None
            entry["completed_at"] = datetime.now(timezone.utc).isoformat()
        self.save()
        return level

    @staticmethod
    def _is_better(entry: dict, level: str, hints: int) -> bool:
        current = entry.get("level", NOT_COMPLETED)
        if _RANK[level] != _RANK[current]:
            return _RANK[level] > _RANK[current]
        # Two Assisted passes: fewer hints is better. An unknown hint level
        # (migrated progress) is beaten by any known one.
        best = entry.get("hint_level")
        return level == ASSISTED and (best is None or hints < best)

    def attempt_variant(self, exercise_id: str) -> int:
        """Which of the Exercise's Variants the current Attempt plays, counting
        from 0. Progress saved before Variants existed plays the first."""
        return self.data.get(exercise_id, {}).get("attempt", {}).get("variant", 0)

    def reset_exercise(self, exercise_id: str, variant: Optional[int] = None) -> None:
        """Exercise reset: starts a new Attempt with no hints revealed, playing
        the given Variant (the current one if None). The Completion level is
        kept."""
        if variant is None:
            variant = self.attempt_variant(exercise_id)
        self._entry(exercise_id)["attempt"] = {"hints_revealed": 0, "passed": False, "variant": variant}
        self.save()

    def clear_exercises(self, exercise_ids: Iterable[str]) -> None:
        """Forgets these Exercises' Completion levels and Attempts, so each
        starts over as Not completed: the Progress half of a Track reset. The
        Story's place and each Exercise's Chapter are kept, so passing one
        again replays its Chapter."""
        for exercise_id in exercise_ids:
            self.data.pop(exercise_id, None)
        self.save()

    def reset_all(self) -> None:
        """Full reset: clears every Exercise's Progress and the Story."""
        self.data = {}
        self.story = _new_story()
        self.save()

    def chapter(self, exercise_id: str) -> Optional[int]:
        """The number of the Chapter this Exercise earned, if it has one."""
        return self.story["chapters"].get(exercise_id)

    def story_reached(self) -> int:
        """The number of the latest Chapter a first completion played (0
        before the Story starts)."""
        return self.story["reached"]

    def record_chapter(self, exercise_id: str, chapter: int, reached: Optional[int] = None) -> None:
        """Records the Chapter an Exercise earned and, when a first completion
        moved the Story forward, the Story's new place."""
        self.story["chapters"][exercise_id] = chapter
        if reached is not None:
            self.story["reached"] = reached
        self.save()

    def level_counts(self, exercise_ids: Iterable[str]) -> LevelCounts:
        levels = [self.completion_level(t) for t in exercise_ids]
        return LevelCounts(
            completed=sum(1 for lv in levels if lv != NOT_COMPLETED),
            mastered=sum(1 for lv in levels if lv == MASTERED),
            total=len(levels),
        )

    def stats(self, exercise_ids: Iterable[str]) -> Tuple[int, int]:
        counts = self.level_counts(exercise_ids)
        return counts.completed, counts.total
