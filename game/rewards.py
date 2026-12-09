"""Rewards: the pixel-art Scenes played when an Exercise passes.

Each Scene is a YAML file under rewards/ (see rewards/README.md for the
format and the art guideline): a palette, sprites drawn as letter grids, an
opening, and three Endings (a Big success, a Moderate success and a Poor
outcome), each frame placing sprites on a 40 x 24 pixel canvas, and an
optional one-line caption shown under it. The number
its file name starts with is its Chapter: its place in the Story. The Cast, the Story's recurring characters, are
defined once each in rewards/cast/<name>.yaml (a palette and poses), and a
frame places one of their poses as `<name>.<pose>@x,y`. Palette letters are
local to each file: every sprite is resolved to real colours as it loads.

Scenes outside the Story come in Pools: a folder of Scenes with no Endings,
just `frames`, one picked at random each time it plays, such as the Launch
teasers in rewards/teasers/, or the Milestone celebrations in
rewards/celebrations/ and rewards/finales/ (see POOLS). They share the
Story's Scene format, Cast library and review status (see docs/adr/0002).

This module loads Scenes and the Cast, and picks the Chapter for a pass or
the Scene a Pool plays; playing them in the terminal is ui's job."""
import json
import os
import random
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set, Tuple, TypeVar

import yaml

REWARDS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rewards")
CAST_FOLDER = "cast"  # the Cast library: rewards/cast/<name>.yaml
CAST_DIR = os.path.join(REWARDS_DIR, CAST_FOLDER)
TEASERS_DIR = os.path.join(REWARDS_DIR, "teasers")  # the Launch teasers' Pool
CELEBRATIONS_DIR = os.path.join(REWARDS_DIR, "celebrations")  # the Competency celebrations' Pool
FINALES_DIR = os.path.join(REWARDS_DIR, "finales")  # the Track finales' Pool
SCENE_SUFFIX = ".yaml"
# The three Endings, best first, by the names a Scene file's `endings:` uses.
BIG, MODERATE, POOR = "big", "moderate", "poor"
ENDINGS = (BIG, MODERATE, POOR)
ENDING_NAMES = {BIG: "Big success", MODERATE: "Moderate success", POOR: "Poor outcome"}
CANVAS_WIDTH, CANVAS_HEIGHT = 40, 24  # pixels; two pixels per terminal line
MAX_REWARD_SECONDS = 7.5  # opening + Ending; a Reward is cut off after this, whatever its Scene says
# The Big success runs this many seconds longer than the longer of
# the other two Endings, Ending frames only (see Scene.big_success_runs_longer).
MIN_BIG_SUCCESS_LEAD, MAX_BIG_SUCCESS_LEAD = 1.0, 2.0
MAX_TEASER_SECONDS = 2.5  # a Launch teaser runs about 2 seconds, and is cut off after this
# Milestone celebrations are "bigger" by a few more frames, not cinematic:
MAX_CELEBRATION_SECONDS = 5.0  # a Competency celebration runs 3 to 5 seconds
MAX_FINALE_SECONDS = 8.0  # the Track finale, the biggest piece in the game, runs 5 to 8 seconds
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
_SCENE_KEYS = _COMMON_KEYS | {"opening", "endings", "caption"}  # a Story Scene: an opening and three Endings
_POOL_SCENE_KEYS = _COMMON_KEYS | {"frames"}  # a Pool Scene: just its frames
T = TypeVar("T")
_CAST_KEYS = {"palette", "poses"}
_COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
_NAME = re.compile(r"\w+")
_PLACEMENT = re.compile(r"(\w+(?:\.\w+)?)@(-?\d+),(-?\d+)")  # sprite@x,y, or member.pose@x,y for the Cast
_CHAPTER_FILE = re.compile(r"(\d+)_(\w+)")  # 001_wizard_spell: Chapter 1, the Scene wizard_spell


@dataclass(frozen=True)
class PoolKind:
    """Where a Pool's Scenes live and how long one runs: the bundled Scenes
    are held to min_seconds..max_seconds, and the game cuts one off after
    max_seconds whatever its file says."""

    folder: str
    min_seconds: float
    max_seconds: float


# Every Pool of Scenes, by name: what the game plays, and what
# scripts/preview_rewards.py --pool plays and reviews. A new Pool is a folder
# and an entry here.
TEASERS, CELEBRATIONS, FINALES = "teasers", "celebrations", "finales"
POOLS = {
    TEASERS: PoolKind(TEASERS_DIR, 1.5, MAX_TEASER_SECONDS),  # one plays at launch
    CELEBRATIONS: PoolKind(CELEBRATIONS_DIR, 3.0, MAX_CELEBRATION_SECONDS),  # a Competency is mastered
    FINALES: PoolKind(FINALES_DIR, 5.0, MAX_FINALE_SECONDS),  # a Track is mastered
}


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
    opening: List[Frame]  # shared by every Ending
    endings: Dict[str, List[Frame]]  # big, moderate and poor -> frames
    delay: float = DEFAULT_DELAY  # seconds each frame stays on screen
    path: str = field(default="", compare=False)
    status: str = PENDING  # review status, one of REVIEW_STATUSES
    note: str = ""  # why it was tossed, or anything else the reviewer noted
    chapter: Optional[int] = None  # its place in the Story, from the file name
    # big, moderate and poor -> the line shown under the Scene with that
    # Ending; an Ending left out shows none
    captions: Dict[str, str] = field(default_factory=dict)

    @property
    def colours(self) -> Set[str]:
        """Every colour the Scene's sprites can show, its Cast's included."""
        return _colours(self.sprites)

    def caption(self, ending: str) -> str:
        """The line shown under the Scene with this Ending, or "" for none."""
        return self.captions.get(ending, "")

    def render(self, frame: Frame) -> Pixels:
        return _render(self.sprites, frame)

    def ending_duration(self, ending: str) -> float:
        return self.delay * len(self.endings[ending])

    def duration(self, ending: str) -> float:
        """How long the opening plus this Ending plays."""
        return self.delay * len(self.opening) + self.ending_duration(ending)

    @property
    def big_success_lead(self) -> float:
        """How many seconds longer the Big success runs than the longer of the
        Moderate success and the Poor outcome (negative if it's shorter)."""
        return self.ending_duration(BIG) - max(self.ending_duration(MODERATE), self.ending_duration(POOR))

    @property
    def big_success_runs_longer(self) -> bool:
        """Whether the Big success runs MIN_BIG_SUCCESS_LEAD to
        MAX_BIG_SUCCESS_LEAD seconds longer than the other Endings, as the art
        guideline asks."""
        tolerance = 1e-9  # frames x delay in floats: 0.2 * 7 - 0.2 * 2 is a hair over 1
        return MIN_BIG_SUCCESS_LEAD - tolerance <= self.big_success_lead <= MAX_BIG_SUCCESS_LEAD + tolerance


@dataclass
class PoolScene:
    """A Scene in a Pool, such as a Launch teaser: outside the Story, so it
    has no Chapter and no Endings, just frames it plays in order."""

    name: str
    theme: str
    sprites: Dict[str, Pixels]  # as a Scene's: its own sprites and the Cast poses it places
    frames: List[Frame]
    delay: float = DEFAULT_DELAY  # seconds each frame stays on screen
    path: str = field(default="", compare=False)
    status: str = PENDING  # review status, one of REVIEW_STATUSES
    note: str = ""  # why it was tossed, or anything else the reviewer noted

    @property
    def colours(self) -> Set[str]:
        return _colours(self.sprites)

    @property
    def duration(self) -> float:
        return self.delay * len(self.frames)

    def render(self, frame: Frame) -> Pixels:
        return _render(self.sprites, frame)

    def rendered(self) -> List[Pixels]:
        """Every frame, rendered, in the order it plays."""
        return [self.render(f) for f in self.frames]


def _colours(sprites: Dict[str, Pixels]) -> Set[str]:
    return {colour for rows in sprites.values() for row in rows for colour in row if colour}


def _render(sprites: Dict[str, Pixels], frame: Frame) -> Pixels:
    pixels: Pixels = [[None] * CANVAS_WIDTH for _ in range(CANVAS_HEIGHT)]
    for p in frame:
        for dy, row in enumerate(sprites[p.sprite]):
            for dx, colour in enumerate(row):
                if colour:
                    pixels[p.y + dy][p.x + dx] = colour
    return pixels


@dataclass
class Reward:
    """A Scene shown with the Ending a Reward level earned."""

    scene: Scene
    ending: str  # big, moderate or poor

    @property
    def frames(self) -> List[Pixels]:
        return [self.scene.render(f) for f in self.scene.opening + self.scene.endings[self.ending]]

    @property
    def delay(self) -> float:
        return self.scene.delay

    @property
    def caption(self) -> str:
        return self.scene.caption(self.ending)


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
    """A folder of Scenes outside the Story, such as the Launch teasers: each
    time it plays, one that isn't tossed is picked at random."""

    def __init__(self, scenes: List[PoolScene], rng: Optional[random.Random] = None):
        self.scenes = list(scenes)
        self.rng = rng or random.Random()

    def pick(self) -> Optional[PoolScene]:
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


def _load_each(folder: str, kind: str, load: Callable[[str, str, str], T]) -> List[T]:
    """Runs load(name, path, text) on every *.yaml file in folder, in file
    name order, where name is the file name without .yaml. A ValueError it
    raises is reported naming the file."""
    loaded = []
    for filename in sorted(os.listdir(folder)):
        if not filename.endswith(SCENE_SUFFIX):
            continue
        path = os.path.join(folder, filename)
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        try:
            loaded.append(load(filename[: -len(SCENE_SUFFIX)], path, text))
        except ValueError as e:
            raise ValueError(f"Bad {kind} file {path}: {e}") from e
    return loaded


def _check_name(name: str, example: str) -> None:
    if not _NAME.fullmatch(name):
        raise ValueError(f"its name must be letters, digits and _, e.g. {example}")


def load_cast(cast_dir: str) -> Dict[str, CastMember]:
    """Loads the Cast library: every Cast file (*.yaml) in cast_dir, by name
    (the file name without .yaml, e.g. wizard.yaml is the wizard). No folder,
    no Cast."""
    if not os.path.isdir(cast_dir):
        return {}

    def load(name: str, path: str, text: str) -> CastMember:
        _check_name(name, "wizard.yaml")
        return parse_cast(text, name=name, path=path)

    return {member.name: member for member in _load_each(cast_dir, "Cast", load)}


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


def _parse_captions(raw) -> Dict[str, str]:
    """A Scene's optional `caption`: one line shown under every Ending, or a
    mapping from Ending to its own line. Each fits the canvas's width."""
    if raw is None:
        return {}
    captions = raw if isinstance(raw, dict) else dict.fromkeys(ENDINGS, raw)
    unknown = [str(e) for e in captions if e not in ENDINGS]
    if unknown:
        raise ValueError(f"caption Endings are big, moderate and poor; got {', '.join(unknown)}")
    lines = {}
    for ending, text in captions.items():
        if not isinstance(text, str):
            raise ValueError(f"a caption is a line of text, got {text!r}")
        line = text.rstrip("\n")  # a `|` block ends in one
        if "\n" in line or "\r" in line:
            raise ValueError(f"a caption is one line, got {text!r}")
        if not line.strip():
            raise ValueError("a caption can't be empty: leave out the Ending (or the key) to show none")
        if line != line.strip():
            raise ValueError(f"a caption has no leading or trailing spaces (the game centres it), got {text!r}")
        if len(line) > CANVAS_WIDTH:
            raise ValueError(f"a caption is at most {CANVAS_WIDTH} characters (the canvas's width), got {text!r}")
        lines[ending] = line
    return lines


def _parse_details(data: dict) -> Tuple[dict, Dict[str, Pixels]]:
    """What every Scene file has, in the Story or a Pool: its theme, delay,
    review status and note (as keyword arguments), and its own sprites."""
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
    details = dict(theme=theme, delay=float(delay), status=status, note=str(data.get("note") or ""))
    return details, sprites


def _add_cast_poses(sprites: Dict[str, Pixels], frames: List[Frame], cast: Dict[str, CastMember]) -> None:
    """Adds the Cast poses the frames place, already checked, to the Scene's
    sprites, and checks the colours they show together."""
    placed = {p.sprite for frame in frames for p in frame}
    for pose in sorted(placed - set(sprites)):
        sprites[pose] = _resolve(pose, sprites, cast, "frames")
    colours = len(_colours(sprites))
    if colours > MAX_SCENE_COLOURS:
        raise ValueError(f"it shows {colours} colours, its Cast's included; the limit is {MAX_SCENE_COLOURS}")


def parse_scene(text: str, name: str, path: str = "", cast: Optional[Dict[str, CastMember]] = None) -> Scene:
    """Parses a Story Scene file's YAML (an opening and three Endings),
    placing poses from the `cast` library; raises ValueError saying what's
    wrong."""
    cast = cast or {}
    data = _load_yaml(text, "Scene", _SCENE_KEYS)
    details, sprites = _parse_details(data)
    opening = _parse_frames(data.get("opening", []), sprites, cast, "opening")
    endings = _parse_endings(data.get("endings"), sprites, cast)
    _add_cast_poses(sprites, opening + [f for e in ENDINGS for f in endings[e]], cast)
    captions = _parse_captions(data.get("caption"))
    return Scene(name=name, sprites=sprites, opening=opening, endings=endings, path=path, captions=captions, **details)


def parse_pool_scene(text: str, name: str, path: str = "", cast: Optional[Dict[str, CastMember]] = None) -> PoolScene:
    """Parses a Pool Scene file's YAML (just `frames`), placing poses from
    the `cast` library; raises ValueError saying what's wrong."""
    cast = cast or {}
    data = _load_yaml(text, "Scene", _POOL_SCENE_KEYS)
    details, sprites = _parse_details(data)
    frames = _parse_frames(data.get("frames"), sprites, cast, "frames")
    if not frames:
        raise ValueError("A Pool Scene needs at least one frame.")
    _add_cast_poses(sprites, frames, cast)
    return PoolScene(name=name, sprites=sprites, frames=frames, path=path, **details)


def load_scenes(rewards_dir: str) -> List[Scene]:
    """Loads every Scene file (*.yaml) in rewards_dir, in Story order. Each
    file name starts with its Chapter number, e.g. 001_wizard_spell.yaml is
    Chapter 1, the Scene named wizard_spell. Their frames may place poses
    from the Cast library in its cast/ folder."""
    cast = load_cast(os.path.join(rewards_dir, CAST_FOLDER))
    scenes: Dict[int, Scene] = {}

    def load(stem: str, path: str, text: str) -> Scene:
        m = _CHAPTER_FILE.fullmatch(stem)
        if not m or int(m.group(1)) == 0:
            raise ValueError("its name must start with its Chapter number, e.g. 001_wizard_spell.yaml")
        number = int(m.group(1))
        if number in scenes:
            raise ValueError(f"Chapter {number} is already {scenes[number].path}")
        scene = parse_scene(text, name=m.group(2), path=path, cast=cast)
        scene.chapter = number
        scenes[number] = scene
        return scene

    _load_each(rewards_dir, "Scene", load)
    return [scenes[n] for n in sorted(scenes)]


def load_pool(pool_dir: str, cast_dir: str = CAST_DIR) -> List[PoolScene]:
    """Loads a Pool: every Pool Scene file (*.yaml) in pool_dir, by name (the
    file name without .yaml, e.g. quest_begins.yaml). Their frames may place
    poses from the Cast library in cast_dir. No folder, no Scenes."""
    if not os.path.isdir(pool_dir):
        return []
    cast = load_cast(cast_dir)

    def load(name: str, path: str, text: str) -> PoolScene:
        _check_name(name, "quest_begins.yaml")
        return parse_pool_scene(text, name=name, path=path, cast=cast)

    return _load_each(pool_dir, "Scene", load)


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
