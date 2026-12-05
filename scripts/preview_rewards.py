#!/usr/bin/env python3
"""Preview every Reward animation under rewards/, for reviewing art.

Usage:
    python scripts/preview_rewards.py              # play each animation in turn
    python scripts/preview_rewards.py --frames     # print every frame of every animation
    python scripts/preview_rewards.py --level 0    # only one Reward level
    python scripts/preview_rewards.py --name wizard_staff
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rich.rule import Rule  # noqa: E402
from rich.text import Text  # noqa: E402

from game import ui  # noqa: E402
from game.rewards import REWARDS_DIR, load_rewards  # noqa: E402

LEVEL_NAMES = {0: "Mastered (no hints)", 1: "Concept", 2: "Discovery nudge", 3: "Partial answer", 4: "Full answer"}


def main():
    p = argparse.ArgumentParser(description="Preview k8s-quest Reward animations")
    p.add_argument("--frames", action="store_true", help="print every frame instead of playing")
    p.add_argument("--level", type=int, help="only this Reward level (0-4)")
    p.add_argument("--name", help="only the animation with this name")
    args = p.parse_args()

    for level, animations in sorted(load_rewards(REWARDS_DIR).items()):
        if args.level is not None and level != args.level:
            continue
        for animation in animations:
            if args.name and animation.name != args.name:
                continue
            title = f"Level {level}: {LEVEL_NAMES.get(level, '')} — {animation.name} ({animation.theme}, {len(animation.frames)} frames)"
            ui.console.print(Rule(title))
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
