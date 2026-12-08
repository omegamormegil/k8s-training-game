#!/usr/bin/env python3
"""Preview and review every Reward Scene under rewards/.

Usage:
    python scripts/preview_rewards.py              # play each Scene's opening with each Ending in turn
    python scripts/preview_rewards.py --frames     # print every frame of the opening and each Ending
    python scripts/preview_rewards.py --review     # review each pending Scene, then keep or toss it
    python scripts/preview_rewards.py --review --all   # review every Scene, even ones already decided
    python scripts/preview_rewards.py --status     # list the Chapters in Story order, and how many more are needed
    python scripts/preview_rewards.py --name wizard_spell --ending moderate   # narrow any of the above
    python scripts/preview_rewards.py --cast wizard   # print every pose of a Cast member (rewards/cast/wizard.yaml)

A Scene's name is its file name without the Chapter number: 001_wizard_spell.yaml
is Chapter 1, wizard_spell.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rich.rule import Rule  # noqa: E402
from rich.table import Table  # noqa: E402

from game import ui  # noqa: E402
from game.content_loader import load_all_tracks  # noqa: E402
from game.rewards import (  # noqa: E402
    APPROVED,
    CAST_DIR,
    ENDING_NAMES,
    ENDINGS,
    PENDING,
    REWARDS_DIR,
    TOSSED,
    Reward,
    chapters_needed,
    load_cast,
    load_scenes,
    record_review,
)

CONTENT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content")
HINTS_FOR = dict(zip(ENDINGS, ("no hints", "1-2 hints", "3-4 hints")))  # what earns each Ending
REPLAY_KEYS = {ending[0]: ending for ending in ENDINGS}  # b, m, p: replay that Ending during a review
STATUS_STYLE = {APPROVED: "green", PENDING: "yellow", TOSSED: "red"}


def selected(scenes, args):
    return [s for s in scenes if not args.name or s.name == args.name]


def endings(args):
    return ENDINGS if args.ending is None else (args.ending,)


def ending_label(ending):
    return f"{ENDING_NAMES[ending]} ({HINTS_FOR[ending]})"


def ending_title(scene, ending):
    return (
        f"{scene.name} — {ending_label(ending)}: "
        f"{scene.duration(ending):.1f}s, {len(scene.opening) + len(scene.endings[ending])} frames"
    )


def play(scene, ending):
    ui.console.print(Rule(ending_title(scene, ending)))
    ui.play_reward(Reward(scene, ending))


def show_status(scenes, args):
    table = Table(show_header=True, header_style="bold magenta")
    for column in ("Chapter", "Scene", "Theme", "Status", "Note"):
        table.add_column(column)
    for s in selected(scenes, args):
        table.add_row(str(s.chapter), s.name, s.theme, f"[{STATUS_STYLE[s.status]}]{s.status}[/]", s.note)
    ui.console.print(table)
    exercises = len({e.id for track in load_all_tracks(CONTENT_DIR) for e in track.all_exercises()})
    playable, needed = chapters_needed(scenes, exercises)
    ui.info(f"{playable} of {exercises} Chapters exist (one per Exercise; tossed ones don't count); {needed} needed.")
    if not playable:
        ui.warn("Every Scene is tossed: no Reward will play until a new one is drawn.")


def print_frames(scenes, args):
    for s in selected(scenes, args):
        parts = [("opening", s.opening)] + [(ending_label(e), s.endings[e]) for e in endings(args)]
        for label, frames in parts:
            ui.console.print(Rule(f"{s.name} — {label}"))
            for i, frame in enumerate(frames, start=1):
                ui.console.print(f"[dim]frame {i}/{len(frames)}[/dim]")
                ui.console.print(ui.pixel_art(s.render(frame)))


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
        replay = list(endings(args))
        while True:
            ui.clear()
            ui.console.print(Rule(f"[{n}/{len(todo)}] Chapter {scene.chapter}: {scene.name} ({scene.theme}, {scene.status})"))
            if scene.note:
                ui.console.print(f"[dim]note: {scene.note}[/dim]")
            for ending in replay:
                play(scene, ending)
            choice = ui.prompt(
                "\n\\[b]ig success  \\[m]oderate success  \\[p]oor outcome  \\[a]ll again  "
                "\\[k]eep  \\[t]oss  \\[s]kip  \\[q]uit >"
            ).strip().lower()
            if choice in ("k", "t"):
                status = APPROVED if choice == "k" else TOSSED
                question = "Any note? (optional) >" if choice == "k" else "Why toss it? (optional) >"
                record_review(scene.path, status, note=ui.prompt(question).strip())
            elif choice == "q":
                return
            elif choice != "s":
                replay = [REPLAY_KEYS[choice]] if choice in REPLAY_KEYS else list(endings(args))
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
    args = p.parse_args()
    if args.cast:
        print_cast(args.cast)
        return
    scenes = load_scenes(REWARDS_DIR)

    if args.status:
        show_status(scenes, args)
    elif args.frames:
        print_frames(scenes, args)
    elif args.review:
        review(scenes, args)
    else:
        for s in selected(scenes, args):
            for level in endings(args):
                play(s, level)
                ui.prompt("\n(press enter for the next one)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
