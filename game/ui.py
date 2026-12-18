"""All terminal rendering lives here, built on `rich`. Kept separate from
game flow logic (game/cli.py) so the presentation layer can be swapped later
(e.g. a curses or web front-end) without touching game rules.
"""
import os
import select
import sys
import time
from contextlib import contextmanager
from typing import Iterator, List, Optional, Tuple

from rich.console import Console
from rich.live import Live
from rich.padding import Padding
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich.style import Style
from rich.table import Table
from rich.text import Text

from .feedback import Feedback
from .models import Competency, Domain, DocLink, Exercise, Track
from .progress import ASSISTED, LEVEL_NAMES, MASTERED, NOT_COMPLETED, LevelCounts, ProgressTracker, hint_level_name
from .review import ReviewEntry
from .rewards import CANVAS_WIDTH, MAX_REWARD_SECONDS, Pixels, PoolScene, Reward
from .validator import CheckResult

try:
    import termios
    import tty
except ImportError:  # not a POSIX terminal (e.g. Windows): Rewards play but can't be skipped
    termios = tty = None

console = Console()


def clear():
    console.clear()


def banner():
    from game import __version__

    console.print(
        Panel.fit(
            f"[bold cyan]k8s-quest[/bold cyan] [dim]v{__version__}[/dim]\n"
            "[dim]A hands-on CKA / CKAD trainer running against your real k0s cluster[/dim]",
            border_style="cyan",
        )
    )


def connection_status(connected: bool, context: str, kubeconfig_path: str = None):
    if connected:
        console.print(f"[green]●[/green] connected to cluster ([bold]{context}[/bold])")
    else:
        console.print("[red]●[/red] could not reach a cluster via kubectl.")
        if kubeconfig_path:
            console.print(f"  Tried kubeconfig: [bold]{kubeconfig_path}[/bold]")
        else:
            console.print("  No kubeconfig was found.")
        console.print(
            "  Make sure k0s is running (./setup.sh sets it up), or pass "
            "--kubeconfig to play against another cluster."
        )


def diagnostics_warnings(results) -> None:
    """Shows the checks that failed without stopping play, such as the
    learner's own kubectl pointing at another cluster, when the game is
    otherwise connected."""
    for r in results:
        if not r.ok:
            console.print(Panel(f"{r.detail}\n\n{r.fix or ''}".rstrip(), title=f"Warning: {r.label}", border_style="yellow"))


def diagnostics_report(results) -> None:
    """Renders a step-by-step preflight report: what passed, what failed,
    and the exact command to fix the first failure."""
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("")
    table.add_column("Check")
    table.add_column("Detail")
    for r in results:
        mark = "[green]✔[/green]" if r.ok else "[red]✘[/red]"
        table.add_row(mark, r.label, r.detail)
    console.print(table)

    failing = [r for r in results if not r.ok]
    if failing:
        first = failing[0]
        console.print(
            Panel(
                first.fix or "No automatic suggestion available — see README.md troubleshooting section.",
                title=f"How to fix: {first.label}",
                border_style="red",
            )
        )
    else:
        console.print("[bold green]Everything checks out.[/bold green]")


def _progress_bar(done: int, total: int, width: int = 24) -> Text:
    if total == 0:
        return Text("no exercises", style="dim")
    filled = int(width * done / total)
    bar = "█" * filled + "░" * (width - filled)
    pct = int(100 * done / total)
    color = "green" if pct == 100 else ("yellow" if pct > 0 else "dim")
    return Text(f"{bar} {done}/{total}", style=color)


def _level_progress(counts: LevelCounts) -> Text:
    """Both counts for a Domain or Competency, e.g. `Completed 7/9 ·
    Mastered 4/9`. Completed counts Assisted and Mastered Exercises."""
    if counts.total == 0:
        return Text("no exercises", style="dim")
    if counts.mastered == counts.total:
        color = "bold green"
    elif counts.completed == counts.total:
        color = "green"
    else:
        color = "yellow" if counts.completed > 0 else "dim"
    return Text(
        f"Completed {counts.completed}/{counts.total} · Mastered {counts.mastered}/{counts.total}",
        style=color,
    )


def main_menu(tracks: List[Track], progress: ProgressTracker) -> None:
    """Tracks are numbered 1..n; cluster status, reset and Review follow as
    n+1, n+2 and n+3, then How to play (?)."""
    table = Table(show_header=False, box=None, padding=(0, 2))
    for i, t in enumerate(tracks, start=1):
        done, total = progress.stats(e.id for e in t.all_exercises())
        table.add_row(f"[bold]{i}[/bold]", f"{t.name} track", _progress_bar(done, total), f"[dim]{t.description}[/dim]")
    table.add_row(f"[bold]{len(tracks) + 1}[/bold]", "Cluster status")
    table.add_row(f"[bold]{len(tracks) + 2}[/bold]", "Reset all progress")
    table.add_row(f"[bold]{len(tracks) + 3}[/bold]", "Review", "", "[dim]every exercise's level; reattempt any not yet Mastered[/dim]")
    table.add_row("[bold]?[/bold]", "How to play")
    table.add_row("[bold]q[/bold]", "Quit")
    console.print(table)


def how_to_play(export_line: str) -> None:
    """Where the learner types kubectl while the game runs: shown before the
    main menu until an Exercise is opened, and on `?` after that."""
    console.print(Panel(
        "1. Keep the game open in this terminal: it shows each exercise\n"
        "   and checks your work.\n"
        "2. Open another terminal and type your kubectl commands there.\n"
        "   A terminal opened after setup already reaches the game's\n"
        "   practice cluster; in one opened before, run this first:\n"
        f"       {export_line}\n"
        "3. Come back here and press c to check.",
        title="How to play", border_style="cyan",
    ))


def domain_menu(track: Track, progress: ProgressTracker) -> None:
    console.print(f"\n[bold]{track.name} domains[/bold]\n")
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("#")
    table.add_column("Domain")
    if track.follows_exam:
        table.add_column("Exam weight")
    table.add_column("Progress", no_wrap=True)
    for i, d in enumerate(track.domains, start=1):
        counts = progress.level_counts(e.id for e in d.all_exercises())
        weight = [f"{d.exam_weight}%"] if track.follows_exam else []
        table.add_row(str(i), d.title, *weight, _level_progress(counts))
    console.print(table)
    console.print("[dim]r[/dim] reset track    [dim]b[/dim] back    [dim]q[/dim] quit")


def competency_menu(domain: Domain, progress: ProgressTracker) -> None:
    weight = f" ({domain.exam_weight}% of exam)" if domain.exam_weight is not None else ""
    console.print(f"\n[bold]{domain.title}[/bold]{weight}\n")
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("#")
    table.add_column("Competency")
    table.add_column("Progress", no_wrap=True)
    for i, c in enumerate(domain.competencies, start=1):
        counts = progress.level_counts(e.id for e in c.exercises)
        table.add_row(str(i), c.title, _level_progress(counts))
    console.print(table)
    console.print("[dim]b[/dim] back    [dim]q[/dim] quit")


def exercise_menu(competency: Competency, progress: ProgressTracker) -> None:
    console.print(f"\n[bold]{competency.title}[/bold]\n")
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("#")
    table.add_column("")
    table.add_column("Exercise")
    table.add_column("Level")
    for i, e in enumerate(competency.exercises, start=1):
        level = progress.completion_level(e.id)
        first_line = e.prompt.strip().splitlines()[0]
        table.add_row(str(i), _LEVEL_MARKS[level][0], first_line, _level_label(level, progress.best_hint_level(e.id)))
    console.print(table)
    console.print("[bold green]★[/bold green] mastered (no hints)   [yellow]✔[/yellow] assisted   [dim]○[/dim] not completed")
    console.print("[dim]b[/dim] back    [dim]q[/dim] quit")


# Each Completion level's (mark, label).
_LEVEL_MARKS = {
    MASTERED: ("[bold green]★[/bold green]", f"[bold green]{LEVEL_NAMES[MASTERED]}[/bold green]"),
    ASSISTED: ("[yellow]✔[/yellow]", f"[yellow]{LEVEL_NAMES[ASSISTED]}[/yellow]"),
    NOT_COMPLETED: ("[dim]○[/dim]", f"[dim]{LEVEL_NAMES[NOT_COMPLETED]}[/dim]"),
}


def _hint_level(level: str, hint_level: Optional[int]) -> str:
    """The highest Hint level revealed in the pass that earned the Completion
    level: e.g. `2 (Discovery nudge)` when Assisted, `none` when Mastered,
    blank when Not completed."""
    if level == MASTERED:
        return "none"
    if level == NOT_COMPLETED:
        return ""
    if hint_level is None:
        return "unknown"  # progress saved before hints were tracked
    return hint_level_name(hint_level)


def _level_label(level: str, hint_level: Optional[int]) -> str:
    """A Completion level's label, with its Hint level when Assisted, e.g.
    `Assisted — hint 2 (Discovery nudge)`."""
    label = _LEVEL_MARKS[level][1]
    if level == ASSISTED and hint_level is not None:
        label += f" [yellow]— hint {_hint_level(level, hint_level)}[/yellow]"
    return label


def show_review(entries: List[ReviewEntry], progress: ProgressTracker, not_mastered: bool = False) -> None:
    """The Review table: each Exercise, numbered, with its Completion level and
    highest Hint level, under a heading row for its Track and one for its
    Competency (rows rather than columns, so the table fits 80 columns when
    `status` is piped). The Review screen and the `status` command both print
    exactly this."""
    if not entries:
        console.print("[bold green]Every exercise is Mastered.[/bold green]" if not_mastered else "[dim]No exercises.[/dim]")
        return
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("#", justify="right")
    table.add_column("Track / Competency / Exercise")
    table.add_column("Completion level", no_wrap=True)
    table.add_column("Hint level", no_wrap=True)
    shown_track = shown_competency = None
    for i, (track, competency, exercise) in enumerate(entries, start=1):
        if track is not shown_track:
            table.add_row("", f"[bold cyan]{track.name}[/bold cyan]")
        if competency is not shown_competency:
            table.add_row("", Padding(f"[bold]{competency.title}[/bold]", (0, 0, 0, 2)))
        shown_track, shown_competency = track, competency
        level, hint_level = progress.completion_level(exercise.id), progress.best_hint_level(exercise.id)
        mark, label = _LEVEL_MARKS[level]
        table.add_row(str(i), Padding(exercise.id, (0, 0, 0, 4)), f"{mark} {label}", _hint_level(level, hint_level))
    console.print(table)


def review_screen(entries: List[ReviewEntry], progress: ProgressTracker, not_mastered: bool = False) -> None:
    """The in-game Review screen: the Review table and its keys."""
    shown = "exercises not yet Mastered" if not_mastered else "every exercise"
    console.print(f"\n[bold]Review[/bold] [dim]— {shown}[/dim]\n")
    show_review(entries, progress, not_mastered)
    filter_key = "show all" if not_mastered else "show only not Mastered"
    console.print(
        "[dim]#[/dim] open the exercise (a passed one starts a Reattempt)    "
        f"[dim]f[/dim] {filter_key}    [dim]b[/dim] back    [dim]q[/dim] quit"
    )


def show_docs_link(link: DocLink) -> None:
    """One docs link: its title as a terminal hyperlink, then the plain URL
    dimmed so it can be copied where hyperlinks aren't supported. Without a
    title the URL is the link text, so it isn't repeated."""
    if link.title:
        line = Text.assemble("Docs: ", (link.title, Style(link=link.url)), ("  " + link.url, "dim"))
    else:
        line = Text.assemble("Docs: ", (link.url, Style(link=link.url)))
    console.print(line, soft_wrap=True)


def exercise_screen(
    exercise: Exercise, namespace_hint: Optional[str] = None, passed: bool = False, hints_revealed: int = 0
) -> None:
    """The Exercise, the hints revealed so far in this Attempt (in order,
    below the docs links) and the key legend, which offers the next hint. A
    passed Attempt adds the Reattempt key (a)."""
    body = exercise.prompt.strip()
    if namespace_hint:
        body += f"\n\n[dim]Target namespace (unless stated otherwise): {namespace_hint}[/dim]"
    console.print(Panel(body, title=f"Exercise {exercise.id}", border_style="blue"))
    for link in exercise.docs:
        show_docs_link(link)
    total = len(exercise.hints)
    for index in range(min(hints_revealed, total)):
        show_hint(exercise, index)
    if not total:
        hint_key = "[bold]h[/bold] hints: none"
    elif hints_revealed >= total:
        hint_key = f"[bold]h[/bold] hints: all {total} shown"
    else:
        hint_key = f"[bold]h[/bold] next hint ({hints_revealed + 1}/{total})"
    reattempt = "[bold]a[/bold]ttempt again   " if passed else ""
    console.print(
        "[dim]Run your kubectl commands in another terminal, then press c to check.[/dim]\n"
        f"[bold]c[/bold]heck   {hint_key}   [bold]r[/bold]eset exercise   "
        f"{reattempt}[bold]f[/bold]eedback   [bold]b[/bold]ack   [bold]q[/bold]uit"
    )


def show_passed_attempt(best_level: str, best_hint_level: Optional[int]) -> None:
    """Shown on the screen of an Exercise whose current Attempt has passed:
    the best Completion level so far, and an invitation to Reattempt it if
    it isn't Mastered yet."""
    label = _level_label(best_level, best_hint_level)
    if best_level == MASTERED:
        console.print(f"{label} [cyan]— this attempt passed; checking again just confirms it still holds.[/cyan]")
    else:
        console.print(f"{label} [cyan]— press [bold]a[/bold] to Reattempt for Mastery.[/cyan]")


def show_setup_problems(problems: List[str]) -> None:
    """What went wrong while setting the Exercise up, e.g. a warning a setup
    step wrote to stderr, shown as written (not read as markup)."""
    warn("Setup reported a problem; the exercise may not start as described:")
    for line in problems:
        console.print(Text(f"  {line}", style="yellow"), soft_wrap=True)


def show_hint(exercise: Exercise, hint_index: int) -> None:
    """One hint, labelled with its place on the Hint ladder. The hint is
    shown as written: its line breaks kept and no markup read."""
    console.print(Text.assemble((f"Hint {hint_index + 1}/{len(exercise.hints)}:", "yellow"), " ", exercise.hints[hint_index]))


def confirm_track_reset(track: Track) -> bool:
    """Asked before a Track reset, since it removes resources and Progress.
    Like a Full reset it needs "yes" typed in full; anything else changes
    nothing."""
    answer = console.input(
        f"[yellow]Resetting the {track.name} track runs every exercise's cleanup, removing "
        f"their resources from the cluster, and clears your {track.name} progress "
        "(levels and attempts); other tracks are kept. Type 'yes' to reset the track:[/yellow] "
    )
    return answer.strip().lower() == "yes"


def show_completion_level(level: str, hint_level: Optional[int], best_level: str) -> None:
    """Tells the learner what Completion level this pass earned, and their
    best so far if that's higher."""
    if level == MASTERED:
        console.print("[bold green]★ Mastered — passed without any hints.[/bold green]")
    else:
        detail = f" after revealing hint {hint_level}" if hint_level else ""
        console.print(f"[yellow]✔ Assisted — passed{detail}.[/yellow] Reattempt it (a) and pass without hints to master it.")
        if best_level == MASTERED:
            console.print("[green]You've already mastered this exercise; that's kept.[/green]")


def show_check_results(results: List[CheckResult]) -> bool:
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("")
    table.add_column("Result")
    for r in results:
        mark = "[green]PASS[/green]" if r.passed else "[red]FAIL[/red]"
        table.add_row(mark, r.message)
    console.print(table)
    passed = all(r.passed for r in results) and len(results) > 0
    if passed:
        console.print("[bold green]All checks passed! 🎉[/bold green]")
    else:
        console.print("[bold red]Not quite yet — keep going.[/bold red]")
    return passed


@contextmanager
def _cbreak() -> Iterator[Optional[int]]:
    """Puts the terminal in cbreak mode (keys arrive one at a time, unechoed;
    Ctrl-C still works) while in its `with` block, and yields stdin's file
    descriptor. Only on a POSIX terminal; elsewhere (stdin piped, Windows)
    it yields None and keys can't be read one at a time."""
    fd, saved = None, None
    if termios is not None:
        try:
            if sys.stdin.isatty():
                saved = termios.tcgetattr(sys.stdin.fileno())
                tty.setcbreak(sys.stdin.fileno())
                fd = sys.stdin.fileno()
        except (OSError, ValueError, termios.error):
            pass
    try:
        yield fd
    finally:
        if saved is not None:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, saved)


class _KeyWatcher:
    """Notices a keypress without waiting for Enter, while in its `with`
    block. Where keys can't be read one at a time (see _cbreak), pressed()
    just waits out its timeout."""

    def __enter__(self):
        self._cbreak = _cbreak()
        self._fd = self._cbreak.__enter__()
        return self

    def pressed(self, timeout: float) -> bool:
        """Waits up to timeout seconds; True (and the key is swallowed) if a
        key was pressed."""
        if self._fd is None:
            time.sleep(timeout)
            return False
        ready, _, _ = select.select([self._fd], [], [], timeout)
        if ready:
            os.read(self._fd, 1024)  # the key, plus the rest of an escape sequence
            return True
        return False

    def __exit__(self, *exc):
        return self._cbreak.__exit__(*exc)


def half_block_cells(pixels: Pixels) -> List[List[Tuple[str, str]]]:
    """Turns a pixel grid into terminal cells, two stacked pixels per cell:
    `▀` in the top pixel's colour on the bottom one's, `▄` when only the
    bottom pixel is set, a plain space when neither (transparent, so the
    learner's own background shows). Each cell is (character, rich style)."""
    lines = []
    for y in range(0, len(pixels), 2):
        top_row = pixels[y]
        bottom_row = pixels[y + 1] if y + 1 < len(pixels) else [None] * len(top_row)
        line = []
        for top, bottom in zip(top_row, bottom_row):
            if top and bottom:
                line.append(("▀", f"{top} on {bottom}"))
            elif top:
                line.append(("▀", top))
            elif bottom:
                line.append(("▄", bottom))
            else:
                line.append((" ", ""))
        lines.append(line)
    return lines


def pixel_art(pixels: Pixels, caption: str = "") -> Text:
    """A frame of pixel art as half-block text, ready to print, with its
    caption (if any) dim and centred on the canvas on the line below."""
    text = Text()
    for n, line in enumerate(half_block_cells(pixels)):
        while line and line[-1] == (" ", ""):
            line.pop()  # trailing transparent cells: nothing to wrap on a narrow terminal
        if n:
            text.append("\n")
        for char, style in line:
            text.append(char, style or None)
    if caption:
        indent = (CANVAS_WIDTH - len(caption)) // 2
        text.append("\n" + " " * indent)
        text.append(caption, "dim italic")
    return text


def play_reward(reward: Optional[Reward]) -> None:
    """Plays a Reward (a Scene's opening, then the Ending the Reward level
    earned, with that Ending's caption under every frame) in place. Any key
    skips to its last frame, which stays on screen; it never runs longer than
    MAX_REWARD_SECONDS."""
    if reward is not None:
        play_frames(reward.frames, reward.delay, MAX_REWARD_SECONDS, caption=reward.caption)


def play_pool_scene(scene: Optional[PoolScene], max_seconds: float) -> None:
    """Plays a Pool Scene, such as a Launch teaser or a Milestone celebration
    (just its frames), in place. Any key skips to its last frame; it never
    runs longer than max_seconds, its Pool's limit (game.rewards.POOLS)."""
    if scene is not None:
        play_frames(scene.rendered(), scene.delay, max_seconds)


def play_frames(pixel_frames: List[Pixels], delay: float, max_seconds: float, caption: str = "") -> None:
    """Plays frames in place, `delay` seconds each, with the caption (if
    any) under every one. Any key skips to the last frame, which stays on
    screen; it stops after max_seconds whatever."""
    frames = [pixel_art(f, caption) for f in pixel_frames]

    def show(frame: Text) -> None:
        live.update(Padding(frame, (0, 0, 0, 2)), refresh=True)

    deadline = time.monotonic() + max_seconds
    with _KeyWatcher() as keys, Live(console=console, auto_refresh=False) as live:
        for frame in frames:
            show(frame)
            remaining = deadline - time.monotonic()
            if remaining <= 0 or keys.pressed(min(delay, remaining)):
                show(frames[-1])
                break


def show_exam_tip(tip: str) -> None:
    if tip:
        console.print(Panel(tip, title="Exam tip", border_style="green"))


def show_mastered(kind: str, title: str) -> None:
    """One line saying a Competency, Domain or Track is now mastered, e.g.
    `★ Domain mastered: Storage — every exercise passed without hints.`"""
    console.print(f"[bold green]★ {kind} mastered: {title}[/bold green] [green]— every exercise passed without hints.[/green]")


def prompt(text: str) -> str:
    return console.input(f"[bold]{text}[/bold] ")


def prompt_next_exercise(has_next: Optional[bool]) -> str:
    """Asked after a pass. has_next says whether another Exercise follows in
    the Competency being worked through; None means the Exercise wasn't
    opened from its Competency (e.g. from Review), so neither is mentioned.
    Every variant also offers a to Reattempt and f to leave Feedback."""
    again = "[bold]a[/bold] to try it again"
    feedback = " ([bold]f[/bold] to leave feedback on this exercise)"
    if has_next is None:
        return console.input(
            f"\n[bold green]Exercise complete![/bold green] Press {again}, or [bold]Enter[/bold] to go back{feedback}: "
        )
    if has_next:
        return console.input(
            "\n[bold green]Exercise complete![/bold green] "
            f"Press [bold]n[/bold] for the next exercise, {again}, or [bold]Enter[/bold]/[bold]b[/bold] to return "
            f"to the list{feedback}: "
        )
    return console.input(
        "\n[bold green]Exercise complete![/bold green] "
        f"That's the last exercise in this competency — press {again}, or [bold]Enter[/bold] to return to the "
        f"list{feedback}: "
    )


def read_key(text: str) -> str:
    """Shows text and returns the next key pressed (with the rest of its
    escape sequence, e.g. an arrow key), unechoed and without waiting for
    Enter. Where keys can't be read one at a time (stdin piped, Windows), a
    line is read instead and its first character returned ("\n" if empty)."""
    console.print(text, end="")
    with _cbreak() as fd:
        if fd is not None:
            return os.read(fd, 1024).decode(errors="ignore") or "\n"
    return (console.input("") or "\n")[0]


_RATING_KEYS = ("1", "2", "3", "4", "5")
_SKIP_KEYS = ("\n", "\r", "\x1b")  # Enter or Esc


def ask_feedback() -> Optional[Feedback]:
    """Asks for Feedback on the Exercise: a single-key rating from 1 to 5
    (Enter or Esc skips it; other keys are ignored, so typing the comment
    early doesn't lose its first letter), then a one-line comment. Returns
    None when the comment is left empty, which cancels."""
    key = read_key("[bold]Rate this exercise 1–5[/bold] [dim](Enter to skip)[/dim]: ")
    while key not in _RATING_KEYS + _SKIP_KEYS:
        key = read_key("")
    rating = int(key) if key in _RATING_KEYS else None
    console.print(key if rating else "")
    comment = console.input(
        "[bold]What was wrong or could be better?[/bold] [dim](one line; Enter on its own cancels)[/dim] "
    ).strip()
    return Feedback(rating, comment) if comment else None


def info(text: str) -> None:
    console.print(f"[cyan]{text}[/cyan]")


def warn(text: str) -> None:
    console.print(f"[yellow]{text}[/yellow]")


def error(text: str) -> None:
    console.print(f"[red]{text}[/red]")
