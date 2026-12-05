#!/usr/bin/env python3
"""Preview and review every Reward animation under rewards/.

Usage:
    python scripts/preview_rewards.py              # play each animation in turn
    python scripts/preview_rewards.py --frames     # print every frame of every animation
    python scripts/preview_rewards.py --review     # play each unreviewed animation, then keep or toss it
    python scripts/preview_rewards.py --review --all   # review every animation, even ones already decided
    python scripts/preview_rewards.py --status     # list every animation's review status
    python scripts/preview_rewards.py --level 0 --name wizard_staff   # narrow any of the above
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rich.rule import Rule  # noqa: E402
from rich.table import Table  # noqa: E402
from rich.text import Text  # noqa: E402

from game import ui  # noqa: E402
from game.rewards import APPROVED, PENDING, REWARDS_DIR, THEMES, TOSSED, load_rewards, record_review  # noqa: E402

LEVEL_NAMES = {0: "Mastered (no hints)", 1: "Concept", 2: "Discovery nudge", 3: "Partial answer", 4: "Full answer"}
STATUS_STYLE = {APPROVED: "green", PENDING: "yellow", TOSSED: "red"}
TARGET_PER_LEVEL = 2  # the art guideline asks for at least two per level, across both themes


def title(level, animation):
    return (
        f"Level {level}: {LEVEL_NAMES.get(level, '')} — {animation.name} "
        f"({animation.theme}, {len(animation.frames)} frames, {animation.status})"
    )


def selected(pools, args):
    for level, animations in sorted(pools.items()):
        if args.level is not None and level != args.level:
            continue
        for animation in animations:
            if not args.name or animation.name == args.name:
                yield level, animation


def show_status(pools, args):
    table = Table(show_header=True, header_style="bold magenta")
    for column in ("Level", "Animation", "Theme", "Status", "Note"):
        table.add_column(column)
    for level, a in selected(pools, args):
        table.add_row(str(level), a.name, a.theme, f"[{STATUS_STYLE[a.status]}]{a.status}[/]", a.note)
    ui.console.print(table)
    for level, pool in sorted(pools.items()):
        playable = [a for a in pool if a.status != TOSSED]
        missing = sorted(set(THEMES) - {a.theme for a in playable})
        if len(playable) < TARGET_PER_LEVEL or missing:
            gap = f"only {len(playable)} not tossed" + (f", no {' or '.join(missing)} art" if missing else "")
            ui.warn(f"Level {level} ({LEVEL_NAMES.get(level, '')}) needs a replacement: {gap}.")


def review(pools, args):
    todo = [(lv, a) for lv, a in selected(pools, args) if args.all or a.status == PENDING]
    if not todo:
        ui.info("Nothing to review. Use --all to review animations that already have a decision.")
        return
    for n, (level, animation) in enumerate(todo, start=1):
        while True:
            ui.clear()
            ui.console.print(Rule(f"[{n}/{len(todo)}] {title(level, animation)}"))
            if animation.note:
                ui.console.print(f"[dim]note: {animation.note}[/dim]")
            ui.play_reward(animation)
            choice = ui.prompt("\n\\[k]eep  \\[t]oss  \\[r]eplay  \\[s]kip  \\[q]uit >").strip().lower()
            if choice == "k":
                record_review(animation.path, APPROVED)
            elif choice == "t":
                record_review(animation.path, TOSSED, note=ui.prompt("Why toss it? (optional) >").strip())
            elif choice == "q":
                return
            elif choice != "s":
                continue  # r, or anything unrecognised, plays it again
            break
    ui.info("Review done. Run with --status to see where things stand.")


def main():
    p = argparse.ArgumentParser(description="Preview and review k8s-quest Reward animations")
    p.add_argument("--frames", action="store_true", help="print every frame instead of playing")
    p.add_argument("--review", action="store_true", help="play each unreviewed animation, then keep or toss it")
    p.add_argument("--all", action="store_true", help="with --review: include animations already kept or tossed")
    p.add_argument("--status", action="store_true", help="list every animation's review status")
    p.add_argument("--level", type=int, help="only this Reward level (0-4)")
    p.add_argument("--name", help="only the animation with this name")
    args = p.parse_args()
    pools = load_rewards(REWARDS_DIR)

    if args.status:
        show_status(pools, args)
    elif args.review:
        review(pools, args)
    else:
        for level, animation in selected(pools, args):
            ui.console.print(Rule(title(level, animation)))
            if args.frames:
                for i, frame in enumerate(animation.frames, start=1):
                    ui.console.print(f"[dim]frame {i}/{len(animation.frames)}[/dim]")
                    ui.console.print(Text.from_markup(frame))
            else:
                ui.play_reward(animation)
                ui.prompt("\n(press enter for the next one)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
