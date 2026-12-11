#!/usr/bin/env python3
"""k8s-quest: a terminal-based CKA/CKAD trainer that runs against a real
k0s cluster and checks your work by inspecting live cluster state.

Usage:
    python k8s-quest.py                 # normal play
    python k8s-quest.py --reset-progress
    python k8s-quest.py --kubeconfig ~/.kube/other.config
    python k8s-quest.py --no-animations # no Launch teaser, Reward Scenes or Milestone celebrations
    python k8s-quest.py status [--track cka] [--not-mastered]
                                        # print the Review table and exit
"""
from game.cli import main

if __name__ == "__main__":
    main()
