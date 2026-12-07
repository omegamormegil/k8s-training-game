"""Rewards: the pixel-art Scenes played when an Exercise passes.

Each Scene is a YAML file under rewards/ (see rewards/README.md for the
format and the art guideline): a palette, sprites drawn as letter grids, an
opening, and one Ending per Reward level, each frame placing sprites on a
40 x 24 pixel canvas. The number its file name starts with is its Chapter:
its place in the Story. This module loads Scenes and picks the Chapter for a
pass; playing it in the terminal is ui.play_reward's job."""
import json
import os
import random
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import yaml

REWARDS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rewards")
SCENE_SUFFIX = ".yaml"
FULL_ANSWER_LEVEL = 4  # Reward level for a pass after the Full answer was revealed
REWARD_LEVELS = tuple(range(FULL_ANSWER_LEVEL + 1))
CANVAS_WIDTH, CANVAS_HEIGHT = 40, 24  # pixels; two pixels per terminal line
MAX_REWARD_SECONDS = 6.0  # opening + Ending; a Reward is cut off after this, whatever its Scene says
THEMES = ("quest", "starship", "crossover")
DEFAULT_DELAY = 0.18  # seconds per frame when a Scene doesn't say
TRANSPARENT = "."
# Review status of a Scene: a new Scene is pending until it's kept (approved)
# or tossed; tossed Scenes never play.
PENDING, APPROVED, TOSSED = "pending", "approved", "tossed"
REVIEW_STATUSES = (PENDING, APPROVED, TOSSED)

Pixels = List[List[Optional[str]]]  # rows of '#rrggbb' colours, None where transparent
_KEYS = {"theme", "delay", "status", "note", "palette", "sprites", "opening", "endings"}
_COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
_PLACEMENT = re.compile(r"(\w+)@(-?\d+),(-?\d+)")
_CHAPTER_FILE = re.compile(r"(\d+)_(\w+)")  # 001_wizard_spell: Chapter 1, the Scene wizard_spell


def reward_level(hints_revealed: int) -> int:
    """The Reward level a pass earns: 0 (Mastered, no hints) to 4 (Full
    answer revealed)."""
    return max(0, min(hints_revealed, FULL_ANSWER_LEVEL))


@dataclass(frozen=True)
class Placement:
    """A sprite drawn with its top-left corner at pixel (x, y)."""

    sprite: str
    x: int
    y: int


Frame = Tuple[Placement, ...]  # drawn in order: later placements cover earlier ones


@dataclass
class Scene:
    name: str
    theme: str
    palette: Dict[str, str]  # letter -> '#rrggbb'
    sprites: Dict[str, List[str]]  # name -> rows of palette letters, '.' transparent
    opening: List[Frame]  # shared by every Ending
    endings: Dict[int, List[Frame]]  # Reward level -> frames
    delay: float = DEFAULT_DELAY  # seconds each frame stays on screen
    path: str = field(default="", compare=False)
    status: str = PENDING  # review status, one of REVIEW_STATUSES
    note: str = ""  # why it was tossed, or anything else the reviewer noted
    chapter: Optional[int] = None  # its place in the Story, from the file name

    def render(self, frame: Frame) -> Pixels:
        pixels: Pixels = [[None] * CANVAS_WIDTH for _ in range(CANVAS_HEIGHT)]
        for p in frame:
            for dy, row in enumerate(self.sprites[p.sprite]):
                for dx, letter in enumerate(row):
                    if letter != TRANSPARENT:
                        pixels[p.y + dy][p.x + dx] = self.palette[letter]
        return pixels

    def ending_duration(self, level: int) -> float:
        return self.delay * len(self.endings[level])

    def duration(self, level: int) -> float:
        """How long the opening plus this Ending plays."""
        return self.delay * len(self.opening) + self.ending_duration(level)


@dataclass
class Reward:
    """A Scene shown with the Ending a Reward level earned."""

    scene: Scene
    ending: int

    @property
    def frames(self) -> List[Pixels]:
        return [self.scene.render(f) for f in self.scene.opening + self.scene.endings[self.ending]]

    @property
    def delay(self) -> float:
        return self.scene.delay


class Story:
    """Picks the Chapter played for a pass; the Reward level picks its Ending.

    The learner's first completion of an Exercise plays the next Chapter of
    the Story (tossed Chapters are skipped) and records it for that Exercise;
    any later pass of the Exercise, such as a Reattempt, replays its recorded
    Chapter and leaves the Story where it is. If the recorded Chapter has
    since been tossed, or the Story has run out of Chapters, a random earlier
    one plays instead and is recorded, so a Reward never fails for want of
    art.

    `record` is where the Story's place and each Exercise's Chapter are kept
    (ProgressTracker in the game): it answers chapter(exercise_id) and
    story_reached(), and takes record_chapter(exercise_id, number,
    reached=None)."""

    def __init__(self, chapters: List[Scene], rng: Optional[random.Random] = None):
        self.chapters = sorted(chapters, key=lambda s: s.chapter or 0)
        self.rng = rng or random.Random()

    def chapter_for(self, exercise_id: str, record) -> Optional[Scene]:
        playable = [s for s in self.chapters if s.status != TOSSED]
        if not playable:
            return None
        reached = record.story_reached()
        recorded = record.chapter(exercise_id)
        if recorded is not None:
            scene = next((s for s in playable if s.chapter == recorded), None)
            if scene is None:  # tossed (or its file is gone) since it was recorded
                scene = self.rng.choice([s for s in playable if (s.chapter or 0) <= reached] or playable)
                record.record_chapter(exercise_id, scene.chapter)
            return scene
        scene = next((s for s in playable if (s.chapter or 0) > reached), None)
        if scene is not None:
            record.record_chapter(exercise_id, scene.chapter, reached=scene.chapter)
        else:  # past the last Chapter
            scene = self.rng.choice(playable)
            record.record_chapter(exercise_id, scene.chapter)
        return scene

    def pick(self, exercise_id: str, level: int, record) -> Optional[Reward]:
        """The Reward for a pass of this Exercise at this Reward level, or
        None if no Chapter can play (none drawn, or all tossed)."""
        scene = self.chapter_for(exercise_id, record)
        return Reward(scene, reward_level(level)) if scene is not None else None


def chapters_needed(chapters: List[Scene], exercises: int) -> Tuple[int, int]:
    """How many Chapters can play (not tossed), and how many more are needed
    for every Exercise's first completion to get a Chapter of its own."""
    playable = sum(1 for s in chapters if s.status != TOSSED)
    return playable, max(0, exercises - playable)


def _sprite_size(rows: List[str]) -> Tuple[int, int]:
    return max((len(r) for r in rows), default=0), len(rows)


def _parse_frame(entry, sprites: Dict[str, List[str]], where: str) -> Frame:
    if entry is None:
        entry = ""
    if not isinstance(entry, str):
        raise ValueError(f"{where}: a frame is a line of `sprite@x,y` placements, got {entry!r}")
    placements = []
    for token in entry.split():
        m = _PLACEMENT.fullmatch(token)
        if not m:
            raise ValueError(f"{where}: expected `sprite@x,y`, got {token!r}")
        name, x, y = m.group(1), int(m.group(2)), int(m.group(3))
        if name not in sprites:
            raise ValueError(f"{where}: no sprite named {name!r}")
        width, height = _sprite_size(sprites[name])
        if x < 0 or y < 0 or x + width > CANVAS_WIDTH or y + height > CANVAS_HEIGHT:
            raise ValueError(
                f"{where}: {name} ({width}x{height}) at {x},{y} doesn't fit the "
                f"{CANVAS_WIDTH}x{CANVAS_HEIGHT} pixel canvas"
            )
        placements.append(Placement(name, x, y))
    return tuple(placements)


def _parse_frames(entries, sprites: Dict[str, List[str]], where: str) -> List[Frame]:
    if not isinstance(entries, list):
        raise ValueError(f"{where} must be a list of frames")
    return [_parse_frame(e, sprites, f"{where}, frame {i}") for i, e in enumerate(entries, start=1)]


def parse_scene(text: str, name: str, path: str = "") -> Scene:
    """Parses a Scene file's YAML; raises ValueError saying what's wrong."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ValueError(f"not valid YAML: {e}") from None
    if not isinstance(data, dict):
        raise ValueError("a Scene file is a YAML mapping")
    unknown = set(data) - _KEYS
    if unknown:
        raise ValueError(f"unknown key(s): {', '.join(sorted(map(str, unknown)))}")

    theme = data.get("theme")
    if theme not in THEMES:
        raise ValueError(f"theme must be one of {', '.join(THEMES)}, got {theme!r}")
    delay = data.get("delay", DEFAULT_DELAY)
    if isinstance(delay, bool) or not isinstance(delay, (int, float)) or delay <= 0:
        raise ValueError(f"delay must be a positive number of seconds, got {delay!r}")
    status = data.get("status", PENDING)
    if status not in REVIEW_STATUSES:
        raise ValueError(f"status must be one of {', '.join(REVIEW_STATUSES)}, got {status!r}")

    palette = data.get("palette")
    if not isinstance(palette, dict) or not palette:
        raise ValueError("palette must map letters to '#rrggbb' colours")
    for letter, colour in palette.items():
        if not (isinstance(letter, str) and len(letter) == 1 and letter != TRANSPARENT and not letter.isspace()):
            raise ValueError(f"palette keys are single letters (not '{TRANSPARENT}'), got {letter!r}")
        if not (isinstance(colour, str) and _COLOUR.fullmatch(colour)):
            raise ValueError(f"palette colour for {letter!r} must be '#rrggbb', got {colour!r}")

    raw_sprites = data.get("sprites")
    if not isinstance(raw_sprites, dict) or not raw_sprites:
        raise ValueError("sprites must map names to letter grids")
    sprites: Dict[str, List[str]] = {}
    for sprite, grid in raw_sprites.items():
        if not (isinstance(sprite, str) and re.fullmatch(r"\w+", sprite)):
            raise ValueError(f"sprite names are letters, digits and _, got {sprite!r}")
        if not isinstance(grid, str) or not grid.strip():
            raise ValueError(f"sprite {sprite!r} must be a block of letter rows")
        rows = grid.rstrip("\n").split("\n")
        for row in rows:
            bad = sorted(set(row) - set(palette) - {TRANSPARENT})
            if bad:
                raise ValueError(f"sprite {sprite!r} uses {', '.join(map(repr, bad))}, not in the palette")
        sprites[sprite] = rows

    opening = _parse_frames(data.get("opening", []), sprites, "opening")
    raw_endings = data.get("endings")
    if not isinstance(raw_endings, dict) or set(raw_endings) != set(REWARD_LEVELS):
        got = sorted(raw_endings) if isinstance(raw_endings, dict) else raw_endings
        raise ValueError(f"endings must have exactly one Ending per Reward level 0-4, got {got!r}")
    endings = {}
    for level in REWARD_LEVELS:
        endings[level] = _parse_frames(raw_endings[level], sprites, f"Ending {level}")
        if not endings[level]:
            raise ValueError(f"Ending {level} has no frames")

    note = data.get("note") or ""
    return Scene(
        name=name, theme=theme, palette=dict(palette), sprites=sprites, opening=opening, endings=endings,
        delay=float(delay), path=path, status=status, note=str(note),
    )


def load_scenes(rewards_dir: str) -> List[Scene]:
    """Loads every Scene file (*.yaml) in rewards_dir, in Story order. Each
    file name starts with its Chapter number, e.g. 001_wizard_spell.yaml is
    Chapter 1, the Scene named wizard_spell."""
    scenes: Dict[int, Scene] = {}
    for filename in sorted(os.listdir(rewards_dir)):
        if not filename.endswith(SCENE_SUFFIX):
            continue
        path = os.path.join(rewards_dir, filename)
        m = _CHAPTER_FILE.fullmatch(filename[: -len(SCENE_SUFFIX)])
        if not m or int(m.group(1)) == 0:
            raise ValueError(
                f"Bad Scene file {path}: its name must start with its Chapter number, e.g. 001_wizard_spell.yaml"
            )
        number = int(m.group(1))
        if number in scenes:
            raise ValueError(f"Bad Scene file {path}: Chapter {number} is already {scenes[number].path}")
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        try:
            scene = parse_scene(text, name=m.group(2), path=path)
        except ValueError as e:
            raise ValueError(f"Bad Scene file {path}: {e}") from e
        scene.chapter = number
        scenes[number] = scene
    return [scenes[n] for n in sorted(scenes)]


def record_review(path: str, status: str, note: str = "") -> None:
    """Records a review decision in a Scene file's top-level `status:` and
    `note:` lines, where the old status was (or after `theme:`). Every other
    line, comments and art included, is left exactly as it was."""
    if status not in REVIEW_STATUSES:
        raise ValueError(f"status must be one of {', '.join(REVIEW_STATUSES)}, got {status!r}")
    with open(path, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()
    at = next((i for i, line in enumerate(lines) if line.startswith("status:")), None)
    if at is None:
        at = next((i + 1 for i, line in enumerate(lines) if line.startswith("theme:")), 0)
    decision = [f"status: {status}"] + ([f"note: {json.dumps(note, ensure_ascii=False)}"] if note else [])  # JSON strings are YAML
    before = [line for line in lines[:at] if not line.startswith(("status:", "note:"))]
    after = [line for line in lines[at:] if not line.startswith(("status:", "note:"))]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(before + decision + after) + "\n")
