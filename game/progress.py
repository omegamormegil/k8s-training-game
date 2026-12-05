"""Tracks the learner's Progress: each Exercise's Completion level and the
current Attempt's hints, persisted as JSON so progress survives across
sessions."""
import json
import os
from datetime import datetime, timezone
from typing import Iterable, NamedTuple, Optional, Tuple

DEFAULT_PATH = os.path.expanduser("~/.k8s_learning_game/progress.json")

# Completion levels, worst to best.
NOT_COMPLETED = "not_completed"
ASSISTED = "assisted"
MASTERED = "mastered"
_RANK = {NOT_COMPLETED: 0, ASSISTED: 1, MASTERED: 2}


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


class ProgressTracker:
    def __init__(self, path: str = DEFAULT_PATH):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.data = self._load()

    def _load(self) -> dict:
        if os.path.exists(self.path):
            try:
                with open(self.path, "r") as f:
                    data = json.load(f)
            except (json.JSONDecodeError, OSError):
                return {}
            if isinstance(data, dict):
                return {k: _migrate(v) for k, v in data.items() if isinstance(v, dict)}
        return {}

    def save(self) -> None:
        with open(self.path, "w") as f:
            json.dump(self.data, f, indent=2)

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

    def record_pass(self, exercise_id: str) -> str:
        """Records that the current Attempt passed and returns the Completion
        level it earned. The best level ever reached is kept, and re-checking
        a finished Attempt changes nothing."""
        attempt = self._attempt(exercise_id)
        hints = attempt["hints_revealed"]
        level = MASTERED if hints == 0 else ASSISTED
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

    def reset_exercise(self, exercise_id: str) -> None:
        """Exercise reset: starts a new Attempt with no hints revealed. The
        Completion level is kept."""
        self._entry(exercise_id)["attempt"] = {"hints_revealed": 0, "passed": False}
        self.save()

    def reset_all(self) -> None:
        self.data = {}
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
