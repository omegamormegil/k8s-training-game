#!/usr/bin/env python3
"""Preview and review every Reward Scene under rewards/.

Usage:
    python scripts/preview_rewards.py              # play each Scene's opening with each Ending in turn, worst first
    python scripts/preview_rewards.py --frames     # print every frame of the opening and each Ending
    python scripts/preview_rewards.py --review     # review each pending Scene, then keep or toss it
    python scripts/preview_rewards.py --review --all   # review every Scene, even ones already decided
    python scripts/preview_rewards.py --status     # list the Chapters in Story order, and how many more are needed
    python scripts/preview_rewards.py --name wizard_spell --ending moderate   # narrow any of the above
    python scripts/preview_rewards.py --cast wizard   # print every pose of a Cast member (rewards/cast/wizard.yaml)
    python scripts/preview_rewards.py --pool teasers --review   # the same for a Pool's Scenes (the Launch teasers)
    python scripts/preview_rewards.py --pool celebrations      # the Competency celebrations (--pool finales: the Track finales)

A Scene's name is its file name without the Chapter number: 001_wizard_spell.yaml
is Chapter 1, wizard_spell. A Pool Scene has no Chapter or Endings, just its
frames: rewards/teasers/wizard_welcome.yaml is the teaser wizard_welcome.
"""
import argparse
import os
import sys
from dataclasses import dataclass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rich.rule import Rule  # noqa: E402
from rich.table import Table  # noqa: E402

from game import ui  # noqa: E402
from game.content_loader import load_all_tracks  # noqa: E402
from game.rewards import (  # noqa: E402
    APPROVED,
    BIG,
    CAST_DIR,
    ENDING_NAMES,
    ENDINGS,
    MAX_BIG_SUCCESS_LEAD,
    MAX_REWARD_SECONDS,
    MIN_BIG_SUCCESS_LEAD,
    PENDING,
    POOLS,
    REWARDS_DIR,
    TOSSED,
    PoolScene,
    chapters_needed,
    load_cast,
    load_pool,
    load_scenes,
    record_review,
)

CONTENT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content")
HINTS_FOR = dict(zip(ENDINGS, ("no hints", "1-2 hints", "3-4 hints")))  # what earns each Ending
PREVIEW_ORDER = tuple(reversed(ENDINGS))  # the Endings worst to best, so the Big success comes last
STATUS_STYLE = {APPROVED: "green", PENDING: "yellow", TOSSED: "red"}


@dataclass
class Take:
    """One way of playing a Scene: a Story Scene's opening with one of its
    Endings, or a Pool Scene's frames."""

    name: str  # e.g. "big success", or "frames"
    label: str  # how a heading describes it
    frames: list
    max_seconds: float  # the game cuts it off after this
    caption: str = ""  # shown under every frame, as in the game


def takes(scene, ending=None, pool=None):
    """Every Take of a Scene, worst Ending first, or only the one with this
    Ending. A Pool Scene's Take is cut off after its Pool's limit."""
    if isinstance(scene, PoolScene):
        return [Take("frames", "frames", scene.frames, POOLS[pool].max_seconds)]
    return [
        Take(
            ENDING_NAMES[e].lower(),
            f"{ENDING_NAMES[e]} ({HINTS_FOR[e]})",
            scene.opening + scene.endings[e],
            MAX_REWARD_SECONDS,
            scene.caption(e),
        )
        for e in PREVIEW_ORDER
        if ending in (None, e)
    ]


def sections(scene, ending=None):
    """What --frames prints, as (label, frames, caption): a Story Scene's
    opening, then its Endings worst first; or a Pool Scene's frames. The
    opening shows a caption only when every Ending shown has the same one."""
    if isinstance(scene, PoolScene):
        return [("frames", scene.frames, "")]
    shown = [e for e in PREVIEW_ORDER if ending in (None, e)]
    shared = {scene.caption(e) for e in shown}
    opening_caption = shared.pop() if len(shared) == 1 else ""
    return [("opening", scene.opening, opening_caption)] + [
        (f"{ENDING_NAMES[e]} ({HINTS_FOR[e]})", scene.endings[e], scene.caption(e)) for e in shown
    ]


def length_warning(scene):
    """What's wrong with a Story Scene's length, or None: the Big success
    should run 1-2 seconds longer than the longer of the other Endings."""
    if isinstance(scene, PoolScene) or scene.big_success_runs_longer:
        return None
    lead = scene.big_success_lead
    if abs(lead) < 0.05:  # rounds to 0.0 s
        compared = "no longer than"
    else:
        compared = f"{abs(lead):.1f} s {'longer' if lead > 0 else 'shorter'} than"
    return (
        f"Length: the Big success runs {scene.ending_duration(BIG):.1f} s, {compared} the other Endings; "
        f"it should run {MIN_BIG_SUCCESS_LEAD:g}-{MAX_BIG_SUCCESS_LEAD:g} s longer."
    )


def warn_length(scene):
    warning = length_warning(scene)
    if warning:
        ui.warn(warning)


def selected(scenes, args):
    return [s for s in scenes if not args.name or s.name == args.name]


def play(scene, take):
    ui.console.print(Rule(f"{scene.name} — {take.label}: {scene.delay * len(take.frames):.1f}s, {len(take.frames)} frames"))
    ui.play_frames([scene.render(f) for f in take.frames], scene.delay, take.max_seconds, caption=take.caption)


def show_status(scenes, args):
    table = Table(show_header=True, header_style="bold magenta")
    for column in ("Scene", "Theme", "Status", "Note") if args.pool else ("Chapter", "Scene", "Theme", "Status", "Note"):
        table.add_column(column)
    for s in selected(scenes, args):
        row = (s.name, s.theme, f"[{STATUS_STYLE[s.status]}]{s.status}[/]", s.note)
        table.add_row(*row if args.pool else (str(s.chapter),) + row)
    ui.console.print(table)
    if args.pool:
        playable = sum(1 for s in scenes if s.status != TOSSED)
        ui.info(f"{playable} of {len(scenes)} Scenes in the {args.pool} Pool can play (tossed ones never do).")
        return
    exercises = len({e.id for track in load_all_tracks(CONTENT_DIR) for e in track.all_exercises()})
    playable, needed = chapters_needed(scenes, exercises)
    ui.info(f"{playable} of {exercises} Chapters exist (one per Exercise; tossed ones don't count); {needed} needed.")
    if not playable:
        ui.warn("Every Scene is tossed: no Reward will play until a new one is drawn.")


def print_frames(scenes, args):
    for s in selected(scenes, args):
        warn_length(s)
        for label, frames, caption in sections(s, args.ending):
            ui.console.print(Rule(f"{s.name} — {label}"))
            for i, frame in enumerate(frames, start=1):
                ui.console.print(f"[dim]frame {i}/{len(frames)}[/dim]")
                ui.console.print(ui.pixel_art(s.render(frame), caption))


def print_cast(name):
    cast = load_cast(CAST_DIR)
    if name not in cast:
        ui.warn(f"No Cast member named {name!r}. The Cast library has: {', '.join(sorted(cast)) or 'nobody yet'}.")
        return
    for pose, pixels in cast[name].poses.items():
        ui.console.print(Rule(f"{name}.{pose} ({max(map(len, pixels))}x{len(pixels)})"))
        ui.console.print(ui.pixel_art(pixels))


def review(scenes, args):
    todo = [s for s in selected(scenes, args) if args.all or s.status == PENDING]
    if not todo:
        ui.info("Nothing to review. Use --all to review Scenes that already have a decision.")
        return
    for n, scene in enumerate(todo, start=1):
        replay = takes(scene, args.ending, args.pool)
        # With several Takes (a Story Scene's Endings), each one's first letter replays it: p, m, b.
        every = takes(scene, pool=args.pool)
        by_key = {t.name[0]: t for t in every} if len(every) > 1 else {}
        keys = [f"\\[{k}]{t.name[1:]}" for k, t in by_key.items()] + ["\\[a]ll again" if by_key else "\\[a]gain"]
        where = f"the {args.pool} Pool" if args.pool else f"Chapter {scene.chapter}"
        while True:
            ui.clear()
            ui.console.print(Rule(f"[{n}/{len(todo)}] {where}: {scene.name} ({scene.theme}, {scene.status})"))
            if scene.note:
                ui.console.print(f"[dim]note: {scene.note}[/dim]")
            warn_length(scene)
            for take in replay:
                play(scene, take)
            choice = ui.prompt(f"\n{'  '.join(keys)}  \\[k]eep  \\[t]oss  \\[s]kip  \\[q]uit >").strip().lower()
            if choice in ("k", "t"):
                status = APPROVED if choice == "k" else TOSSED
                question = "Any note? (optional) >" if choice == "k" else "Why toss it? (optional) >"
                record_review(scene.path, status, note=ui.prompt(question).strip())
            elif choice == "q":
                return
            elif choice != "s":
                replay = [by_key[choice]] if choice in by_key else takes(scene, args.ending, args.pool)
                continue
            break
    ui.info("Review done. Run with --status to see where things stand.")


def main():
    p = argparse.ArgumentParser(description="Preview and review k8s-quest Reward Scenes")
    p.add_argument("--frames", action="store_true", help="print every frame instead of playing")
    p.add_argument("--review", action="store_true", help="review each pending Scene, then keep or toss it")
    p.add_argument("--all", action="store_true", help="with --review: include Scenes already kept or tossed")
    p.add_argument("--status", action="store_true", help="list the Chapters in Story order with their review status")
    p.add_argument("--name", help="only the Scene with this name (e.g. wizard_spell)")
    p.add_argument("--ending", choices=ENDINGS, help="only this Ending: big, moderate or poor")
    p.add_argument("--cast", metavar="NAME", help="print every pose of this Cast member (e.g. wizard)")
    p.add_argument("--pool", choices=sorted(POOLS), help="a Pool's Scenes instead of the Story's (teasers, celebrations or finales)")
    args = p.parse_args()
    if args.pool and args.ending:
        p.error("a Pool's Scenes have no Endings: --ending goes with the Story's Scenes")
    if args.cast:
        print_cast(args.cast)
        return
    scenes = load_pool(POOLS[args.pool].folder) if args.pool else load_scenes(REWARDS_DIR)

    if args.status:
        show_status(scenes, args)
    elif args.frames:
        print_frames(scenes, args)
    elif args.review:
        review(scenes, args)
    else:
        for s in selected(scenes, args):
            warn_length(s)
            for take in takes(s, args.ending, args.pool):
                play(s, take)
                ui.prompt("\n(press enter for the next one)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
