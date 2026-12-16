#!/usr/bin/env python3
"""k8s-quest: a terminal-based CKA/CKAD trainer that runs against a real
k0s cluster and checks your work by inspecting live cluster state.

Usage:
    k8s-quest                 # normal play (or ./k8s-quest.py from the checkout)
    k8s-quest --reset-progress
    k8s-quest --kubeconfig ~/.kube/other.config
    k8s-quest --no-animations # no Launch teaser, Reward Scenes or Milestone celebrations
    k8s-quest status [--track cka] [--not-mastered]
                              # print the Review table and exit
"""
import os
import sys

# The checkout this file is in, even when started through setup's link to it
# (~/.local/bin/k8s-quest).
LAUNCHER = os.path.realpath(__file__)
VENV_DIR = os.path.join(os.path.dirname(LAUNCHER), ".venv")


def run_in_venv():
    """Runs this launcher again with the checkout's venv Python, unless it
    already is that Python, so the game starts without activating the venv.
    Only the standard library is available until it does."""
    if os.path.realpath(sys.prefix) == os.path.realpath(VENV_DIR):
        return
    python = os.path.join(VENV_DIR, "bin", "python")
    if not os.access(python, os.X_OK):
        print(f"The game's virtual environment, {VENV_DIR}, isn't set up yet.")
        print(f"Run ./setup.sh in {os.path.dirname(LAUNCHER)} first.")
        sys.exit(1)
    os.execv(python, [python, LAUNCHER, *sys.argv[1:]])


if __name__ == "__main__":
    run_in_venv()
    from game.cli import main

    main()
