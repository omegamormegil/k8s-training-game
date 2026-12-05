"""Rewards: the short ASCII-art animations shown when an Exercise passes.

Each animation is a data file under rewards/<level>/ (see rewards/README.md
for the format and the art guideline); this module loads them and picks one
for a pass. Playing one in the terminal is ui.play_reward's job."""
import os
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional

REWARDS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rewards")
FULL_ANSWER_LEVEL = 4  # Reward level for a pass after the Full answer was revealed
MAX_REWARD_SECONDS = 5.0  # a Reward is cut off after this, whatever its art file says
THEMES = ("quest", "starship")
DEFAULT_DELAY = 0.3  # seconds per frame when an art file doesn't say
FRAME_MARKER = "=== frame ==="
ART_SUFFIX = ".txt"
# Review status of an art file: new art is pending until it's kept (approved)
# or tossed; tossed art never plays.
PENDING, APPROVED, TOSSED = "pending", "approved", "tossed"
REVIEW_STATUSES = (PENDING, APPROVED, TOSSED)


def reward_level(hints_revealed: int) -> int:
    """The Reward level a pass earns: 0 (Mastered, no hints) to 4 (Full
    answer revealed)."""
    return max(0, min(hints_revealed, FULL_ANSWER_LEVEL))


@dataclass
class Animation:
    name: str
    theme: str
    frames: List[str]
    delay: float  # seconds each frame stays on screen
    path: str = field(default="", compare=False)
    status: str = PENDING  # review status, one of REVIEW_STATUSES
    note: str = ""  # why it was tossed, or anything else the reviewer noted

    @property
    def duration(self) -> float:
        return self.delay * len(self.frames)


class RewardPicker:
    """Picks a random Reward from the pool for a Reward level, never the
    animation that played last (unless it's the only one in the pool) and
    never a tossed one."""

    def __init__(self, pools: Dict[int, List[Animation]], rng: Optional[random.Random] = None):
        self.pools = pools
        self.rng = rng or random.Random()
        self._last: Optional[Animation] = None

    def pick(self, level: int) -> Optional[Animation]:
        pool = [a for a in self.pools.get(level) or [] if a.status != TOSSED]
        if not pool:
            return None
        fresh = [a for a in pool if a is not self._last] or pool
        self._last = self.rng.choice(fresh)
        return self._last


def parse_animation(text: str, name: str, path: str = "") -> Animation:
    """Parses an art file: a header of `key: value` lines (`theme`, and
    optionally `delay`, `status` and `note`) and `#` comments, then frames, each starting with a
    FRAME_MARKER line. A frame's trailing blank lines are dropped."""
    header: Dict[str, str] = {}
    frames: List[List[str]] = []
    for line in text.splitlines():
        if line.strip() == FRAME_MARKER:
            frames.append([])
        elif frames:
            frames[-1].append(line.rstrip())
        elif line.strip() and not line.lstrip().startswith("#"):
            key, sep, value = line.partition(":")
            if not sep:
                raise ValueError(f"expected `key: value` or a `{FRAME_MARKER}` line, got {line!r}")
            header[key.strip()] = value.strip()

    unknown = set(header) - {"theme", "delay", "status", "note"}
    if unknown:
        raise ValueError(f"unknown header key(s): {', '.join(sorted(unknown))}")
    theme = header.get("theme")
    if theme not in THEMES:
        raise ValueError(f"theme must be one of {', '.join(THEMES)}, got {theme!r}")
    try:
        delay = float(header.get("delay", DEFAULT_DELAY))
    except ValueError:
        raise ValueError(f"delay must be a number of seconds, got {header['delay']!r}") from None
    status = header.get("status", PENDING)
    if status not in REVIEW_STATUSES:
        raise ValueError(f"status must be one of {', '.join(REVIEW_STATUSES)}, got {status!r}")
    if not frames:
        raise ValueError(f"no frames (each frame starts with a `{FRAME_MARKER}` line)")

    rendered = []
    for lines in frames:
        while lines and not lines[-1].strip():
            lines.pop()
        if not lines:
            raise ValueError("a frame is empty")
        rendered.append("\n".join(lines))
    return Animation(
        name=name, theme=theme, frames=rendered, delay=delay, path=path, status=status, note=header.get("note", "")
    )


def load_rewards(rewards_dir: str) -> Dict[int, List[Animation]]:
    """Loads every art file under rewards_dir into a pool per Reward level.
    Each level is a folder whose name starts with its number, e.g.
    `0_mastered`; files load in name order."""
    pools: Dict[int, List[Animation]] = {}
    for folder in sorted(os.listdir(rewards_dir)):
        folder_path = os.path.join(rewards_dir, folder)
        if not (os.path.isdir(folder_path) and folder[:1].isdigit()):
            continue
        level = int(folder[0])
        for filename in sorted(os.listdir(folder_path)):
            if not filename.endswith(ART_SUFFIX):
                continue
            path = os.path.join(folder_path, filename)
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
            try:
                animation = parse_animation(text, name=filename[: -len(ART_SUFFIX)], path=path)
            except ValueError as e:
                raise ValueError(f"Bad Reward art file {path}: {e}") from e
            pools.setdefault(level, []).append(animation)
    return pools


def record_review(path: str, status: str, note: str = "") -> None:
    """Records a review decision in an art file's header, replacing any
    earlier `status`/`note`; the frames are left exactly as they were."""
    if status not in REVIEW_STATUSES:
        raise ValueError(f"status must be one of {', '.join(REVIEW_STATUSES)}, got {status!r}")
    with open(path, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()
    first_frame = next((i for i, line in enumerate(lines) if line.strip() == FRAME_MARKER), len(lines))
    header = [
        line for line in lines[:first_frame]
        if line.partition(":")[0].strip() not in ("status", "note") or line.lstrip().startswith("#")
    ]
    while header and not header[-1].strip():
        header.pop()
    header.append(f"status: {status}")
    if note:
        header.append(f"note: {note}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(header + [""] + lines[first_frame:]) + "\n")
