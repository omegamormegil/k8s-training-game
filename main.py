#!/usr/bin/env python3
"""k8s-quest — a terminal-based CKA/CKAD trainer that runs against a real
k0s cluster and checks your work by inspecting live cluster state.

Usage:
    python main.py                 # normal play
    python main.py --reset-progress
    python main.py --kubeconfig ~/.kube/k0s.config
    python main.py --no-animations # no Launch teaser, Reward Scenes or Milestone celebrations
    python main.py status [--track cka] [--not-mastered]
                                   # print the Review table and exit
"""
import argparse
import os
import sys
from typing import List, Optional

from game import ui, __version__
from game.cluster import ClusterClient
from game.content_loader import load_all_tracks
from game.diagnostics import is_connected, run_diagnostics
from game.feedback import FeedbackLog
from game.models import Competency, Domain, Exercise, Track
from game.progress import ProgressTracker
from game.review import review_entries
from game.milestones import Milestones, milestones_reached
from game.progress import MASTERED
from game.rewards import (
    CELEBRATIONS, FINALES, POOLS, REWARDS_DIR, TEASERS_DIR, Pool, Story, load_pool, load_scenes, reward_level,
)
from game.validator import Validator

CONTENT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "content")
GAME_NAMESPACE = "game-lab"

# The Story whose Chapters play as Rewards after a pass; set up by
# start_animations(), and left None when --no-animations is given.
rewards = None
# The Milestone celebrations' Pools, by Pool name (CELEBRATIONS, FINALES);
# set up by start_animations(), and left None when --no-animations is given.
celebrations = None
# Every Track, so a pass can tell which Competency, Domain and Track it
# masters; set by main().
all_tracks: List[Track] = []

# Where Feedback is appended, knowing the Tracks so each entry names its
# Exercise's Track and Competency; set up by main().
feedback = None


def parse_args():
    p = argparse.ArgumentParser(description="k8s-quest: CKA/CKAD trainer on k0s")
    p.add_argument("--version", action="version", version=f"k8s-quest {__version__}")
    default_kubeconfig = os.environ.get("KUBECONFIG")
    if not default_kubeconfig:
        # Fall back to the path scripts/install_k0s.sh and install_k0s_macos.sh
        # both write to, so the game works even if KUBECONFIG isn't exported
        # in the current shell.
        candidate = os.path.expanduser("~/.kube/k0s.config")
        if os.path.exists(candidate):
            default_kubeconfig = candidate
    p.add_argument("--kubeconfig", default=default_kubeconfig, help="path to kubeconfig for the k0s cluster")
    p.add_argument("--reset-progress", action="store_true", help="wipe all saved progress and exit")
    p.add_argument("--content-dir", default=CONTENT_DIR, help="override content directory")
    p.add_argument("--no-animations", action="store_true", help="don't play the Launch teaser, Reward Scenes after a pass, or Milestone celebrations")
    commands = p.add_subparsers(dest="command", metavar="command")
    status = commands.add_parser(
        "status", help="print every exercise's Completion level and Hint level, then exit",
        description="Print the Review table (each exercise's Completion level and Hint level) and exit.",
    )
    status.add_argument("--track", help="only this Track (its folder name, e.g. cka, or its name)")
    status.add_argument("--not-mastered", action="store_true", help="only exercises not yet Mastered")
    return p.parse_args()


def set_up(exercise: Exercise, cluster: ClusterClient) -> None:
    """Runs the Exercise's setup, if it has any. Setup may wait a while (e.g.
    for a Pod's image to pull), so the learner is told it's running."""
    if exercise.setup:
        ui.info("Setting up the lab…")
        cluster.run_commands(exercise.setup)


def start_reattempt(exercise: Exercise, cluster: ClusterClient, progress: ProgressTracker) -> None:
    """Runs an Exercise reset and sets the Exercise up again, so the work
    starts from scratch in a new Attempt with no hints revealed. The best
    Completion level so far is kept. Both reset (r) and Reattempt (a) use
    this; a Reattempt is just this on an Exercise whose Attempt has passed."""
    if exercise.cleanup:
        cluster.run_commands(exercise.cleanup)
        ui.warn("Exercise resources reset.")
    elif exercise.needs_no_cleanup:
        ui.warn("Exercise reset (it doesn't change the cluster, so there was nothing to clean up).")
    else:
        ui.warn("This exercise has no cleanup commands defined.")
    progress.reset_exercise(exercise.id)
    set_up(exercise, cluster)


def reset_track(track: Track, cluster: ClusterClient, progress: ProgressTracker) -> bool:
    """Track reset: runs every Exercise's cleanup to remove its resources, then
    clears the Track's Progress (Completion levels and Attempts). Setup isn't
    run: with its Attempt gone, each Exercise is set up when next opened. Other
    Tracks, the Story and each Exercise's Chapter are kept.

    Returns False and changes nothing if the cluster can't be reached, since
    cleanup failures are ignored and Progress would be cleared with the
    resources left behind."""
    if not cluster.check_connection():
        return False
    exercises = track.all_exercises()
    for exercise in exercises:
        if exercise.cleanup:
            cluster.run_commands(exercise.cleanup)
        elif not exercise.needs_no_cleanup:
            ui.warn(f"{exercise.id} has no cleanup commands defined; its resources may remain.")
    progress.clear_exercises(e.id for e in exercises)
    return True


def confirm_and_reattempt(exercise: Exercise, cluster: ClusterClient, progress: ProgressTracker) -> bool:
    """Asks before a Reattempt of an Exercise whose Attempt has passed and, if
    the learner agrees, starts it. Returns False (changing nothing) if they
    decline."""
    if not ui.confirm_reattempt():
        return False
    start_reattempt(exercise, cluster, progress)
    ui.info("Reattempt started — the exercise is back at its starting state, with no hints revealed.")
    ui.prompt("\n(press enter to continue)")
    return True


def leave_feedback(exercise: Exercise, progress: ProgressTracker) -> None:
    """Asks for Feedback on the Exercise and appends it to the feedback
    file. An empty comment cancels, writing nothing. Feedback never stops
    play: if the file can't be written, the learner is told and carries on."""
    if feedback is None:
        ui.warn("Feedback is off.")
        return
    answer = ui.ask_feedback()
    if answer is None:
        ui.warn("No comment, so nothing was saved.")
        return
    try:
        path = feedback.record(exercise, progress, answer)
    except OSError as e:
        ui.warn(f"Couldn't save feedback: {e}")
        return
    ui.info(f"Thanks — saved to {path}")


def run_exercise(exercise: Exercise, cluster: ClusterClient, validator: Validator, progress: ProgressTracker, has_next: Optional[bool] = None):
    """Runs the interactive loop for a single exercise. has_next says whether
    another exercise follows in the competency being worked through (None
    when it wasn't opened from its competency, e.g. from Review). Returns
    "next" if the learner asked to advance straight to that next exercise,
    or None if they backed out normally."""
    # The Attempt (and the hints revealed in it) lives in progress, so
    # leaving and re-opening the exercise doesn't wipe them. Setup runs only
    # when a new Attempt starts from the starting state, so re-opening
    # doesn't undo the learner's work.
    if progress.start_attempt(exercise.id):
        set_up(exercise, cluster)

    while True:
        ui.clear()
        already_passed = progress.attempt_passed(exercise.id)
        ui.exercise_screen(exercise, namespace_hint=GAME_NAMESPACE, passed=already_passed)
        if already_passed:
            ui.show_passed_attempt(progress.completion_level(exercise.id), progress.best_hint_level(exercise.id))
        choice = ui.prompt(">").strip().lower()

        if choice in ("b", "back"):
            return None
        if choice in ("q", "quit"):
            sys.exit(0)
        if choice in ("h", "hint"):
            revealed = progress.attempt_hints(exercise.id)
            if exercise.hints:
                if revealed == 0 and not progress.attempt_passed(exercise.id) and not ui.confirm_first_hint():
                    continue
                # Reveal the next rung of the Hint ladder (or repeat the last).
                hint_index = min(revealed, len(exercise.hints) - 1)
                progress.record_hint(exercise.id, hint_index + 1)
            else:
                hint_index = 0
            ui.show_hint(exercise, hint_index)
            ui.prompt("\n(press enter to continue)")
            continue
        if choice in ("f", "feedback"):
            leave_feedback(exercise, progress)
            ui.prompt("\n(press enter to continue)")
            continue
        if choice in ("r", "reset"):
            start_reattempt(exercise, cluster, progress)
            ui.prompt("\n(press enter to continue)")
            continue
        if choice in ("a", "again"):
            if progress.attempt_passed(exercise.id):
                confirm_and_reattempt(exercise, cluster, progress)
            else:
                ui.warn("Nothing to reattempt yet — this attempt hasn't passed. (r resets the exercise.)")
                ui.prompt("\n(press enter to continue)")
            continue
        if choice in ("c", "check", ""):
            if not cluster.check_connection():
                ui.warn("Lost contact with the cluster — running diagnostics instead of checking this exercise:")
                ui.diagnostics_report(run_diagnostics(cluster))
                ui.prompt("\n(press enter to continue)")
                continue
            results = validator.run_checks(exercise.checks)
            passed = ui.show_check_results(results)
            if passed:
                new_pass = not progress.attempt_passed(exercise.id)
                was_mastered = progress.completion_level(exercise.id) == MASTERED
                level = progress.record_pass(exercise.id)
                if new_pass and rewards is not None:
                    # The Exercise's Chapter of the Story, with the Ending this Attempt earned.
                    earned = reward_level(progress.attempt_hints(exercise.id))
                    ui.play_reward(rewards.pick(exercise.id, earned, progress))
                ui.show_completion_level(
                    level, progress.attempt_hints(exercise.id), progress.completion_level(exercise.id)
                )
                if not was_mastered:
                    celebrate(milestones_reached(exercise.id, all_tracks, progress))
                ui.show_exam_tip(exercise.exam_tip)
                nxt = ui.prompt_next_exercise(has_next).strip().lower()
                while nxt in ("f", "feedback"):
                    # Feedback never takes the place of the choice: the same prompt comes back.
                    leave_feedback(exercise, progress)
                    nxt = ui.prompt_next_exercise(has_next).strip().lower()
                if nxt in ("q", "quit"):
                    sys.exit(0)
                if nxt == "n" and has_next:
                    return "next"
                return None
            ui.prompt("\n(press enter to continue)")
            continue

        ui.warn(f"Unrecognized command: {choice}")
        ui.prompt("(press enter to continue)")


def celebrate(reached: Milestones) -> None:
    """Celebrates what a pass mastered, after the Exercise's Reward: the Track
    finale for a Track (and then no Competency celebration), or else a
    Competency celebration for a Competency, unless --no-animations; then
    one line for each Competency, Domain and Track mastered."""
    pool = FINALES if reached.track else CELEBRATIONS if reached.competency else None
    scene = celebrations[pool].pick() if pool is not None and celebrations is not None else None
    if scene is not None:  # none if every one is tossed
        ui.play_pool_scene(scene, POOLS[pool].max_seconds)
    for kind, unit in (("Competency", reached.competency), ("Domain", reached.domain), ("Track", reached.track)):
        if unit is not None:
            ui.show_mastered(kind, unit.name if isinstance(unit, Track) else unit.title)


def run_competency(competency: Competency, cluster: ClusterClient, validator: Validator, progress: ProgressTracker):
    while True:
        ui.clear()
        ui.exercise_menu(competency, progress)
        choice = ui.prompt(">").strip().lower()
        if choice in ("b", "back"):
            return
        if choice in ("q", "quit"):
            sys.exit(0)
        if choice.isdigit() and 1 <= int(choice) <= len(competency.exercises):
            idx = int(choice) - 1
            while True:
                has_next = idx + 1 < len(competency.exercises)
                result = run_exercise(competency.exercises[idx], cluster, validator, progress, has_next=has_next)
                if result == "next" and has_next:
                    idx += 1
                    continue
                break
            continue
        ui.warn(f"Unrecognized selection: {choice}")
        ui.prompt("(press enter to continue)")


def run_domain(domain: Domain, cluster: ClusterClient, validator: Validator, progress: ProgressTracker):
    while True:
        ui.clear()
        ui.competency_menu(domain, progress)
        choice = ui.prompt(">").strip().lower()
        if choice in ("b", "back"):
            return
        if choice in ("q", "quit"):
            sys.exit(0)
        if choice.isdigit() and 1 <= int(choice) <= len(domain.competencies):
            run_competency(domain.competencies[int(choice) - 1], cluster, validator, progress)
            continue
        ui.warn(f"Unrecognized selection: {choice}")
        ui.prompt("(press enter to continue)")


def show_status(tracks: List[Track], progress: ProgressTracker, track: Optional[str] = None, not_mastered: bool = False) -> int:
    """The `status` command: prints the Review table, optionally for one Track
    (matched by folder name or name) and only Exercises not yet Mastered.
    Returns the exit code."""
    if track is not None:
        chosen = [t for t in tracks if track.lower() in (t.id.lower(), t.name.lower())]
        if not chosen:
            ui.error(f"No track called {track!r}. Tracks: {', '.join(t.id for t in tracks)}")
            return 2
        tracks = chosen
    ui.show_review(review_entries(tracks, progress, not_mastered), progress, not_mastered)
    return 0


def run_review(tracks: List[Track], cluster: ClusterClient, validator: Validator, progress: ProgressTracker):
    """The Review screen. Choosing an Exercise whose Attempt has passed starts
    a Reattempt (after the same confirmation as `a`); any other Exercise just
    opens, keeping an Attempt under way."""
    not_mastered = False
    while True:
        entries = review_entries(tracks, progress, not_mastered)
        ui.clear()
        ui.review_screen(entries, progress, not_mastered)
        choice = ui.prompt(">").strip().lower()
        if choice in ("b", "back"):
            return
        if choice in ("q", "quit"):
            sys.exit(0)
        if choice in ("f", "filter"):
            not_mastered = not not_mastered
            continue
        if choice.isdigit() and 1 <= int(choice) <= len(entries):
            exercise = entries[int(choice) - 1].exercise
            if progress.attempt_passed(exercise.id) and not confirm_and_reattempt(exercise, cluster, progress):
                continue
            run_exercise(exercise, cluster, validator, progress)
            continue
        ui.warn(f"Unrecognized selection: {choice}")
        ui.prompt("(press enter to continue)")


def run_track(track: Track, cluster: ClusterClient, validator: Validator, progress: ProgressTracker):
    domains = track.domains
    while True:
        ui.clear()
        ui.domain_menu(track, progress)
        choice = ui.prompt(">").strip().lower()
        if choice in ("b", "back"):
            return
        if choice in ("q", "quit"):
            sys.exit(0)
        if choice.isdigit() and 1 <= int(choice) <= len(domains):
            run_domain(domains[int(choice) - 1], cluster, validator, progress)
            continue
        if choice in ("r", "reset"):
            if ui.confirm_track_reset(track):
                if reset_track(track, cluster, progress):
                    ui.warn(f"{track.name} track reset: every exercise's resources are removed and it's Not completed; "
                            "each one is set up again when you next open it.")
                else:
                    ui.warn("Can't reach the cluster, so nothing was reset. Check the cluster status from the main menu.")
                ui.prompt("\n(press enter to continue)")
            continue
        ui.warn(f"Unrecognized selection: {choice}")
        ui.prompt("(press enter to continue)")


def start_animations(no_animations: bool) -> None:
    """Sets up the Story whose Chapters play as Rewards and the Milestone
    celebrations, and plays a Launch teaser; with --no-animations, none of
    them."""
    global rewards, celebrations
    if no_animations:
        return
    try:
        rewards = Story(load_scenes(REWARDS_DIR))
    except (ValueError, OSError) as e:
        ui.warn(f"Rewards are off: {e}")
        ui.prompt("(press enter to continue)")
    celebrations = load_celebrations()
    play_launch_teaser()


def load_celebrations(folders: Optional[dict] = None) -> Optional[dict]:
    """The Milestone celebrations' Pools by name (CELEBRATIONS, FINALES),
    loaded from their folders (by default, each Pool's own). A bad file is
    reported and turns them off (None); the game carries on."""
    folders = folders or {name: POOLS[name].folder for name in (CELEBRATIONS, FINALES)}
    try:
        return {name: Pool(load_pool(folder)) for name, folder in folders.items()}
    except (ValueError, OSError) as e:
        ui.warn(f"Milestone celebrations are off: {e}")
        ui.prompt("(press enter to continue)")
        return None


def play_launch_teaser(teasers_dir: str = TEASERS_DIR) -> None:
    """Plays a Launch teaser picked at random from its Pool (tossed ones never
    play). A bad teaser file is reported, and the game carries on."""
    try:
        teaser = Pool(load_pool(teasers_dir)).pick()
    except (ValueError, OSError) as e:
        ui.warn(f"Launch teasers are off: {e}")
        ui.prompt("(press enter to continue)")
        return
    ui.clear()
    ui.play_teaser(teaser)


def main():
    global all_tracks
    args = parse_args()
    progress = ProgressTracker()

    if args.reset_progress:
        progress.reset_all()
        print("Progress reset.")
        return

    try:
        tracks = load_all_tracks(args.content_dir)
    except (RuntimeError, OSError) as e:
        print(f"Error loading content: {e}")
        sys.exit(1)

    if args.command == "status":
        sys.exit(show_status(tracks, progress, args.track, args.not_mastered))
    all_tracks = tracks

    global feedback
    feedback = FeedbackLog(tracks=tracks)

    cluster = ClusterClient(kubeconfig=args.kubeconfig)
    validator = Validator(cluster)

    start_animations(args.no_animations)

    while True:
        ui.clear()
        ui.banner()
        diag = run_diagnostics(cluster)
        connected = is_connected(diag)
        if connected:
            ui.connection_status(True, cluster.current_context(), cluster.kubeconfig)
            cluster.ensure_namespace(GAME_NAMESPACE)
        else:
            ui.diagnostics_report(diag)

        # Tracks are numbered 1..n, followed by the fixed options
        ui.main_menu(tracks, progress)
        choice = ui.prompt(">").strip().lower()
        status_choice, reset_choice, review_choice = (str(len(tracks) + n) for n in (1, 2, 3))

        if choice.isdigit() and 1 <= int(choice) <= len(tracks):
            run_track(tracks[int(choice) - 1], cluster, validator, progress)
        elif choice == review_choice:
            run_review(tracks, cluster, validator, progress)
        elif choice == status_choice:
            ui.clear()
            diag = run_diagnostics(cluster)
            ui.diagnostics_report(diag)
            if is_connected(diag):
                ui.info(cluster.get_nodes_summary())
            ui.prompt("\n(press enter to continue)")
        elif choice == reset_choice:
            confirm = ui.prompt("Type 'yes' to wipe all saved progress:")
            if confirm.strip().lower() == "yes":
                progress.reset_all()
                ui.warn("Progress wiped.")
            ui.prompt("(press enter to continue)")
        elif choice in ("q", "quit"):
            print("Happy kubectl-ing!")
            sys.exit(0)
        else:
            ui.warn(f"Unrecognized selection: {choice}")
            ui.prompt("(press enter to continue)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nBye!")
        sys.exit(0)
