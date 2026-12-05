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

    @property
    def duration(self) -> float:
        return self.delay * len(self.frames)


class RewardPicker:
    """Picks a random Reward from the pool for a Reward level, never the
    animation that played last (unless it's the only one in the pool)."""

    def __init__(self, pools: Dict[int, List[Animation]], rng: Optional[random.Random] = None):
        self.pools = pools
        self.rng = rng or random.Random()
        self._last: Optional[Animation] = None

    def pick(self, level: int) -> Optional[Animation]:
        pool = self.pools.get(level) or []
        if not pool:
            return None
        fresh = [a for a in pool if a is not self._last] or pool
        self._last = self.rng.choice(fresh)
        return self._last


def parse_animation(text: str, name: str, path: str = "") -> Animation:
    """Parses an art file: a header of `key: value` lines (`theme`, and
    optionally `delay`) and `#` comments, then frames, each starting with a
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

    unknown = set(header) - {"theme", "delay"}
    if unknown:
        raise ValueError(f"unknown header key(s): {', '.join(sorted(unknown))}")
    theme = header.get("theme")
    if theme not in THEMES:
        raise ValueError(f"theme must be one of {', '.join(THEMES)}, got {theme!r}")
    try:
        delay = float(header.get("delay", DEFAULT_DELAY))
    except ValueError:
        raise ValueError(f"delay must be a number of seconds, got {header['delay']!r}") from None
    if not frames:
        raise ValueError(f"no frames (each frame starts with a `{FRAME_MARKER}` line)")

    rendered = []
    for lines in frames:
        while lines and not lines[-1].strip():
            lines.pop()
        if not lines:
            raise ValueError("a frame is empty")
        rendered.append("\n".join(lines))
    return Animation(name=name, theme=theme, frames=rendered, delay=delay, path=path)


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
