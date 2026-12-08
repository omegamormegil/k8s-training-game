"""Rewards: the pixel-art Scenes played when an Exercise passes.

Each Scene is a YAML file under rewards/ (see rewards/README.md for the
format and the art guideline): a palette, sprites drawn as letter grids, an
opening, and three Endings (a Big success, a Moderate success and a Poor
outcome), each frame placing sprites on a 40 x 24 pixel canvas. The number
its file name starts with is its Chapter: its place in the Story. The Cast, the Story's recurring characters, are
defined once each in rewards/cast/<name>.yaml (a palette and poses), and a
frame places one of their poses as `<name>.<pose>@x,y`. Palette letters are
local to each file: every sprite is resolved to real colours as it loads.

Scenes outside the Story come in Pools: a folder of Scenes with no Endings,
just `frames`, one picked at random each time it plays, such as the Launch
teasers in rewards/teasers/. They share the Story's Scene format, Cast
library and review status (see docs/adr/0002).

This module loads Scenes and the Cast, and picks the Chapter for a pass or
the Scene a Pool plays; playing them in the terminal is ui's job."""
import json
import os
import random
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

import yaml

REWARDS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rewards")
CAST_FOLDER = "cast"  # the Cast library: rewards/cast/<name>.yaml
CAST_DIR = os.path.join(REWARDS_DIR, CAST_FOLDER)
TEASERS_DIR = os.path.join(REWARDS_DIR, "teasers")  # the Launch teasers' Pool
# Every Pool of Scenes, by name: what scripts/preview_rewards.py --pool plays and reviews.
POOLS = {"teasers": TEASERS_DIR}
SCENE_SUFFIX = ".yaml"
# The three Endings, best first, by the names a Scene file's `endings:` uses.
BIG, MODERATE, POOR = "big", "moderate", "poor"
ENDINGS = (BIG, MODERATE, POOR)
ENDING_NAMES = {BIG: "Big success", MODERATE: "Moderate success", POOR: "Poor outcome"}
CANVAS_WIDTH, CANVAS_HEIGHT = 40, 24  # pixels; two pixels per terminal line
MAX_REWARD_SECONDS = 6.0  # opening + Ending; a Reward is cut off after this, whatever its Scene says
MAX_TEASER_SECONDS = 2.5  # a Launch teaser runs about 2 seconds, and is cut off after this
MAX_SCENE_COLOURS = 24  # distinct colours a Scene may show, its Cast's included
THEMES = ("quest", "starship", "crossover")
DEFAULT_DELAY = 0.18  # seconds per frame when a Scene doesn't say
TRANSPARENT = "."
# Review status of a Scene: a new Scene is pending until it's kept (approved)
# or tossed; tossed Scenes never play.
PENDING, APPROVED, TOSSED = "pending", "approved", "tossed"
REVIEW_STATUSES = (PENDING, APPROVED, TOSSED)

Pixels = List[List[Optional[str]]]  # rows of '#rrggbb' colours, None where transparent
_COMMON_KEYS = {"theme", "delay", "status", "note", "palette", "sprites"}
_SCENE_KEYS = _COMMON_KEYS | {"opening", "endings"}  # a Story Scene: an opening and three Endings
_POOL_SCENE_KEYS = _COMMON_KEYS | {"frames"}  # a Pool's Scene: just its frames
_CAST_KEYS = {"palette", "poses"}
_COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
_NAME = re.compile(r"\w+")
_PLACEMENT = re.compile(r"(\w+(?:\.\w+)?)@(-?\d+),(-?\d+)")  # sprite@x,y, or member.pose@x,y for the Cast
_CHAPTER_FILE = re.compile(r"(\d+)_(\w+)")  # 001_wizard_spell: Chapter 1, the Scene wizard_spell


def reward_level(hints_revealed: int) -> str:
    """The Ending a pass earns: the Big success for no hints (Mastered), the
    Moderate success for one or two, and the Poor outcome for three or more
    (up to the Full answer)."""
    if hints_revealed <= 0:
        return BIG
    return MODERATE if hints_revealed <= 2 else POOR


@dataclass(frozen=True)
class Placement:
    """A sprite drawn with its top-left corner at pixel (x, y)."""

    sprite: str
    x: int
    y: int


Frame = Tuple[Placement, ...]  # drawn in order: later placements cover earlier ones


@dataclass
class CastMember:
    """One of the Story's recurring characters, drawn once in the Cast
    library and placed in any Scene by pose name."""

    name: str
    poses: Dict[str, Pixels]  # pose -> its pixels, resolved with the Cast file's own palette
    path: str = field(default="", compare=False)


@dataclass
class Scene:
    name: str
    theme: str
    # name -> pixels, resolved to colours: the Scene's own sprites, and the
    # Cast poses its frames place, named `<member>.<pose>`
    sprites: Dict[str, Pixels]
    opening: List[Frame]  # shared by every Ending; all a Pool's Scene has (its `frames`)
    endings: Dict[str, List[Frame]]  # big, moderate and poor -> frames; empty for a Pool's Scene
    delay: float = DEFAULT_DELAY  # seconds each frame stays on screen
    path: str = field(default="", compare=False)
    status: str = PENDING  # review status, one of REVIEW_STATUSES
    note: str = ""  # why it was tossed, or anything else the reviewer noted
    chapter: Optional[int] = None  # its place in the Story, from the file name

    @property
    def colours(self) -> Set[str]:
        """Every colour the Scene's sprites can show, its Cast's included."""
        return {colour for rows in self.sprites.values() for row in rows for colour in row if colour}

    def render(self, frame: Frame) -> Pixels:
        pixels: Pixels = [[None] * CANVAS_WIDTH for _ in range(CANVAS_HEIGHT)]
        for p in frame:
            for dy, row in enumerate(self.sprites[p.sprite]):
                for dx, colour in enumerate(row):
                    if colour:
                        pixels[p.y + dy][p.x + dx] = colour
        return pixels

    def frames(self, ending: Optional[str] = None) -> List[Pixels]:
        """The pictures it plays: the opening, then this Ending if one is
        given. A Pool's Scene has no Endings: its frames are all it plays."""
        return [self.render(f) for f in self.opening + (self.endings[ending] if ending else [])]

    def ending_duration(self, ending: str) -> float:
        return self.delay * len(self.endings[ending])

    def duration(self, ending: Optional[str] = None) -> float:
        """How long the opening plus this Ending (if one is given) plays."""
        return self.delay * len(self.opening) + (self.ending_duration(ending) if ending else 0.0)


@dataclass
class Reward:
    """A Scene shown with the Ending a Reward level earned."""

    scene: Scene
    ending: str  # big, moderate or poor

    @property
    def frames(self) -> List[Pixels]:
        return self.scene.frames(self.ending)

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

    def pick(self, exercise_id: str, ending: str, record) -> Optional[Reward]:
        """The Reward for a pass of this Exercise with the Ending its Reward
        level earned (see reward_level), or None if no Chapter can play (none
        drawn, or all tossed)."""
        if ending not in ENDINGS:
            raise ValueError(f"an Ending is one of {', '.join(ENDINGS)}, got {ending!r}")
        scene = self.chapter_for(exercise_id, record)
        return Reward(scene, ending) if scene is not None else None


class Pool:
    """A set of Scenes without Endings, such as the Launch teasers: each time
    it plays, one that isn't tossed is picked at random."""

    def __init__(self, scenes: List[Scene], rng: Optional[random.Random] = None):
        self.scenes = list(scenes)
        self.rng = rng or random.Random()

    def pick(self) -> Optional[Scene]:
        """A random Scene that can play, or None if none can (none drawn, or
        all tossed)."""
        playable = [s for s in self.scenes if s.status != TOSSED]
        return self.rng.choice(playable) if playable else None


def chapters_needed(chapters: List[Scene], exercises: int) -> Tuple[int, int]:
    """How many Chapters can play (not tossed), and how many more are needed
    for every Exercise's first completion to get a Chapter of its own."""
    playable = sum(1 for s in chapters if s.status != TOSSED)
    return playable, max(0, exercises - playable)


def _sprite_size(rows: Pixels) -> Tuple[int, int]:
    return max((len(r) for r in rows), default=0), len(rows)


def _load_yaml(text: str, kind: str, keys: Set[str]) -> dict:
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ValueError(f"not valid YAML: {e}") from None
    if not isinstance(data, dict):
        raise ValueError(f"a {kind} file is a YAML mapping")
    unknown = set(data) - keys
    if unknown:
        raise ValueError(f"unknown key(s): {', '.join(sorted(map(str, unknown)))}")
    return data


def _parse_palette(palette) -> Dict[str, str]:
    """A file's palette, letter -> '#rrggbb'. Its letters mean something in
    that file only."""
    if not isinstance(palette, dict) or not palette:
        raise ValueError("palette must map letters to '#rrggbb' colours")
    for letter, colour in palette.items():
        if not (isinstance(letter, str) and len(letter) == 1 and letter != TRANSPARENT and not letter.isspace()):
            raise ValueError(f"palette keys are single letters (not '{TRANSPARENT}'), got {letter!r}")
        if not (isinstance(colour, str) and _COLOUR.fullmatch(colour)):
            raise ValueError(f"palette colour for {letter!r} must be '#rrggbb', got {colour!r}")
    return dict(palette)


def _parse_sprites(raw, palette: Dict[str, str], kind: str) -> Dict[str, Pixels]:
    """Sprites (or a Cast member's poses) drawn as letter grids, resolved to
    pixels with their own file's palette. Short rows are padded with
    transparent pixels to the sprite's width."""
    if not isinstance(raw, dict) or not raw:
        raise ValueError(f"{kind}s must map names to letter grids")
    sprites: Dict[str, Pixels] = {}
    for name, grid in raw.items():
        if not (isinstance(name, str) and _NAME.fullmatch(name)):
            raise ValueError(f"{kind} names are letters, digits and _, got {name!r}")
        if not isinstance(grid, str) or not grid.strip():
            raise ValueError(f"{kind} {name!r} must be a block of letter rows")
        rows = grid.rstrip("\n").split("\n")
        for row in rows:
            bad = sorted(set(row) - set(palette) - {TRANSPARENT})
            if bad:
                raise ValueError(f"{kind} {name!r} uses {', '.join(map(repr, bad))}, not in the palette")
        width = max(len(row) for row in rows)
        sprites[name] = [[palette.get(letter) for letter in row.ljust(width, TRANSPARENT)] for row in rows]
    return sprites


def _resolve(name: str, sprites: Dict[str, Pixels], cast: Dict[str, CastMember], where: str) -> Pixels:
    """The pixels a placement's name stands for: one of the Scene's own
    sprites, or a Cast member's pose, `<member>.<pose>`."""
    if "." not in name:
        if name not in sprites:
            raise ValueError(f"{where}: no sprite named {name!r}")
        return sprites[name]
    member, pose = name.split(".")
    if member not in cast:
        raise ValueError(f"{where}: no Cast member named {member!r} (the Cast library is rewards/{CAST_FOLDER}/)")
    if pose not in cast[member].poses:
        raise ValueError(f"{where}: the Cast member {member} has no pose {pose!r}")
    return cast[member].poses[pose]


def _parse_frame(entry, sprites: Dict[str, Pixels], cast: Dict[str, CastMember], where: str) -> Frame:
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
        width, height = _sprite_size(_resolve(name, sprites, cast, where))
        if x < 0 or y < 0 or x + width > CANVAS_WIDTH or y + height > CANVAS_HEIGHT:
            raise ValueError(
                f"{where}: {name} ({width}x{height}) at {x},{y} doesn't fit the "
                f"{CANVAS_WIDTH}x{CANVAS_HEIGHT} pixel canvas"
            )
        placements.append(Placement(name, x, y))
    return tuple(placements)


def _parse_frames(entries, sprites: Dict[str, Pixels], cast: Dict[str, CastMember], where: str) -> List[Frame]:
    if not isinstance(entries, list):
        raise ValueError(f"{where} must be a list of frames")
    return [_parse_frame(e, sprites, cast, f"{where}, frame {i}") for i, e in enumerate(entries, start=1)]


def parse_cast(text: str, name: str, path: str = "") -> CastMember:
    """Parses a Cast file's YAML (a palette and poses); raises ValueError
    saying what's wrong."""
    data = _load_yaml(text, "Cast", _CAST_KEYS)
    palette = _parse_palette(data.get("palette"))
    return CastMember(name=name, poses=_parse_sprites(data.get("poses"), palette, "pose"), path=path)


def load_cast(cast_dir: str) -> Dict[str, CastMember]:
    """Loads the Cast library: every Cast file (*.yaml) in cast_dir, by name
    (the file name without .yaml, e.g. wizard.yaml is the wizard). No folder,
    no Cast."""
    if not os.path.isdir(cast_dir):
        return {}
    cast: Dict[str, CastMember] = {}
    for filename in sorted(os.listdir(cast_dir)):
        if not filename.endswith(SCENE_SUFFIX):
            continue
        path = os.path.join(cast_dir, filename)
        name = filename[: -len(SCENE_SUFFIX)]
        if not _NAME.fullmatch(name):
            raise ValueError(f"Bad Cast file {path}: its name must be letters, digits and _, e.g. wizard.yaml")
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        try:
            cast[name] = parse_cast(text, name=name, path=path)
        except ValueError as e:
            raise ValueError(f"Bad Cast file {path}: {e}") from e
    return cast


def _parse_endings(raw_endings, sprites: Dict[str, Pixels], cast: Dict[str, CastMember]) -> Dict[str, List[Frame]]:
    if not isinstance(raw_endings, dict) or set(raw_endings) != set(ENDINGS):
        got = ", ".join(map(str, raw_endings)) if isinstance(raw_endings, dict) else repr(raw_endings)
        raise ValueError(f"endings must be exactly three, named big, moderate and poor; got {got}")
    endings = {}
    for ending in ENDINGS:
        where = f"the {ending} Ending"
        endings[ending] = _parse_frames(raw_endings[ending], sprites, cast, where)
        if not endings[ending]:
            raise ValueError(f"{where} has no frames")
    return endings


def parse_scene(
    text: str, name: str, path: str = "", cast: Optional[Dict[str, CastMember]] = None, endings: bool = True
) -> Scene:
    """Parses a Scene file's YAML, placing poses from the `cast` library;
    raises ValueError saying what's wrong. A Story Scene has an opening and
    three Endings; with endings=False it's a Pool's Scene, which has just
    `frames`."""
    cast = cast or {}
    data = _load_yaml(text, "Scene", _SCENE_KEYS if endings else _POOL_SCENE_KEYS)

    theme = data.get("theme")
    if theme not in THEMES:
        raise ValueError(f"theme must be one of {', '.join(THEMES)}, got {theme!r}")
    delay = data.get("delay", DEFAULT_DELAY)
    if isinstance(delay, bool) or not isinstance(delay, (int, float)) or delay <= 0:
        raise ValueError(f"delay must be a positive number of seconds, got {delay!r}")
    status = data.get("status", PENDING)
    if status not in REVIEW_STATUSES:
        raise ValueError(f"status must be one of {', '.join(REVIEW_STATUSES)}, got {status!r}")

    # A Scene drawn only from the Cast needs no palette or sprites of its own.
    has_own = "palette" in data or "sprites" in data
    sprites = _parse_sprites(data.get("sprites"), _parse_palette(data.get("palette")), "sprite") if has_own else {}

    if endings:
        opening = _parse_frames(data.get("opening", []), sprites, cast, "opening")
        ending_frames = _parse_endings(data.get("endings"), sprites, cast)
    else:
        opening = _parse_frames(data.get("frames"), sprites, cast, "frames")
        if not opening:
            raise ValueError("frames has no frames")
        ending_frames = {}

    # Add the Cast poses the frames place, already checked, to the Scene's sprites.
    placed = {p.sprite for frame in opening + [f for e in ending_frames.values() for f in e] for p in frame}
    for pose in sorted(placed - set(sprites)):
        sprites[pose] = _resolve(pose, sprites, cast, "frames")

    note = data.get("note") or ""
    scene = Scene(
        name=name, theme=theme, sprites=sprites, opening=opening, endings=ending_frames,
        delay=float(delay), path=path, status=status, note=str(note),
    )
    if len(scene.colours) > MAX_SCENE_COLOURS:
        raise ValueError(
            f"it shows {len(scene.colours)} colours, its Cast's included; the limit is {MAX_SCENE_COLOURS}"
        )
    return scene


def load_scenes(rewards_dir: str) -> List[Scene]:
    """Loads every Scene file (*.yaml) in rewards_dir, in Story order. Each
    file name starts with its Chapter number, e.g. 001_wizard_spell.yaml is
    Chapter 1, the Scene named wizard_spell. Their frames may place poses
    from the Cast library in its cast/ folder."""
    cast = load_cast(os.path.join(rewards_dir, CAST_FOLDER))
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
            scene = parse_scene(text, name=m.group(2), path=path, cast=cast)
        except ValueError as e:
            raise ValueError(f"Bad Scene file {path}: {e}") from e
        scene.chapter = number
        scenes[number] = scene
    return [scenes[n] for n in sorted(scenes)]


def load_pool(pool_dir: str, cast_dir: str = CAST_DIR) -> List[Scene]:
    """Loads a Pool: every Scene file (*.yaml) in pool_dir, by name (the file
    name without .yaml, e.g. wizard_welcome.yaml), each with `frames` and no
    Endings. Their frames may place poses from the Cast library in cast_dir.
    No folder, no Scenes."""
    if not os.path.isdir(pool_dir):
        return []
    cast = load_cast(cast_dir)
    scenes = []
    for filename in sorted(os.listdir(pool_dir)):
        if not filename.endswith(SCENE_SUFFIX):
            continue
        path = os.path.join(pool_dir, filename)
        name = filename[: -len(SCENE_SUFFIX)]
        if not _NAME.fullmatch(name):
            raise ValueError(f"Bad Scene file {path}: its name must be letters, digits and _, e.g. wizard_welcome.yaml")
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        try:
            scenes.append(parse_scene(text, name=name, path=path, cast=cast, endings=False))
        except ValueError as e:
            raise ValueError(f"Bad Scene file {path}: {e}") from e
    return scenes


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
