"""Preflight diagnostics for the game's environment.

Goal: when something's wrong (kubectl missing, KUBECONFIG unset, VM stopped,
etc.), tell the learner exactly what failed and exactly what command fixes
it, instead of a generic "can't connect" message that requires opening an
issue or asking for tech support.
"""
import os
import platform
import shutil
import subprocess
import time
from dataclasses import dataclass
from typing import Callable, List, Optional

from .cluster import GAME_KUBECONFIG, ClusterClient

# The Lima VM setup creates on macOS to run the practice cluster.
LIMA_INSTANCE = "k0s"


@dataclass
class DiagnosticResult:
    ok: bool
    label: str
    detail: str
    fix: Optional[str] = None  # suggested command(s), shown verbatim


def _lima_instance_status(instance_name: str) -> Optional[str]:
    """Best-effort lookup of a Lima VM's status, if Lima is installed.
    Returns None if Lima isn't present or the instance doesn't exist."""
    if shutil.which("limactl") is None:
        return None
    try:
        result = subprocess.run(
            ["limactl", "list", instance_name, "--format", "{{.Status}}"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except Exception:  # noqa: BLE001
        pass
    return None


def start_stopped_vm(cluster: ClusterClient, announce: Callable[[str], None], timeout: float = 240,
                     poll_seconds: float = 3) -> bool:
    """On macOS, starts the practice cluster's Lima VM when it is stopped
    (after a reboot, say) and the cluster can't be reached, then waits up to
    `timeout` seconds for a Ready node. Returns whether it got one; when it
    didn't, the startup diagnostics say what to do. Linux and WSL need none
    of this: k0s starts at boot."""
    if platform.system() != "Darwin" or shutil.which("limactl") is None:
        return False
    status = _lima_instance_status(LIMA_INSTANCE)
    if status is None or status.lower() == "running" or cluster.check_connection():
        return False
    announce("Starting the cluster VM…")
    deadline = time.monotonic() + timeout
    try:
        started = subprocess.run(["limactl", "start", LIMA_INSTANCE], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return False
    if started.returncode != 0:
        return False
    while True:
        if cluster.check_connection() and _ready_node(cluster.get_nodes_summary()):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(poll_seconds)


def run_diagnostics(cluster: ClusterClient) -> List[DiagnosticResult]:
    """Runs a sequence of checks, stopping as soon as one blocks the rest
    (e.g. no point checking cluster reachability if kubectl isn't installed).
    Each result before the stopping point still gets reported so the learner
    sees exactly how far things got.
    """
    results: List[DiagnosticResult] = []
    is_mac = platform.system() == "Darwin"

    # 1. kubectl binary present on PATH
    kubectl_path = shutil.which(cluster.kubectl_bin)
    if kubectl_path:
        results.append(DiagnosticResult(True, "kubectl installed", kubectl_path))
    else:
        fix = "brew install kubectl" if is_mac else (
            "Install kubectl for your OS: https://kubernetes.io/docs/tasks/tools/"
        )
        results.append(DiagnosticResult(False, "kubectl installed", "kubectl was not found on PATH.", fix))
        return results

    # 2. a kubeconfig path was resolved (--kubeconfig or the game's own)
    kubeconfig_path = cluster.kubeconfig
    if kubeconfig_path:
        results.append(DiagnosticResult(True, "KUBECONFIG resolved", kubeconfig_path))
    else:
        results.append(
            DiagnosticResult(
                False,
                "KUBECONFIG resolved",
                "No kubeconfig was given.",
                "./setup.sh   # sets up the practice cluster and writes ~/.kube/k8s-quest.config",
            )
        )
        return results

    # 3. that kubeconfig file actually exists on disk
    if os.path.exists(kubeconfig_path):
        results.append(DiagnosticResult(True, "kubeconfig file exists", kubeconfig_path))
    else:
        results.append(
            DiagnosticResult(
                False,
                "kubeconfig file exists",
                f"{kubeconfig_path} does not exist on disk.",
                "./setup.sh   # sets up the practice cluster and writes its kubeconfig",
            )
        )
        return results

    # 4. the API server is actually reachable
    if cluster.check_connection():
        ctx = cluster.current_context()
        results.append(DiagnosticResult(True, "cluster reachable", f"context: {ctx}"))
    else:
        fix_lines = []
        if is_mac and shutil.which("limactl"):
            status = _lima_instance_status(LIMA_INSTANCE)
            if status and status.lower() != "running":
                fix_lines.append(
                    f"Your Lima VM '{LIMA_INSTANCE}' is currently '{status}'. Start it with:\n    limactl start {LIMA_INSTANCE}"
                )
            elif status is None:
                fix_lines.append(
                    f"No Lima instance named '{LIMA_INSTANCE}' was found. List your VMs with "
                    "'limactl list', then start the right one with 'limactl start <name>'."
                )
        if not fix_lines:
            fix_lines.append(
                "Confirm the cluster/VM is powered on, then verify with a plain "
                "'kubectl get nodes' outside this game."
            )
        results.append(
            DiagnosticResult(False, "cluster reachable", "kubectl could not reach the API server.", "\n".join(fix_lines))
        )
        return results

    # 5. at least one node is Ready
    nodes_output = cluster.get_nodes_summary()
    ready_line = _ready_node(nodes_output)
    if ready_line:
        results.append(DiagnosticResult(True, "node Ready", ready_line))
    else:
        results.append(
            DiagnosticResult(
                False,
                "node Ready",
                nodes_output.strip() or "kubectl get nodes returned nothing.",
                "Give the cluster a little longer to finish starting, then check:\n    kubectl get nodes",
            )
        )
        return results

    # 6. kubectl as the learner types it, in the terminal the game started
    # from, reaches the same cluster. Only a warning: the game itself plays
    # against its own kubeconfig either way.
    results.append(_shell_kubectl_check(cluster))
    return results


def _shell_kubectl_check(cluster: ClusterClient) -> DiagnosticResult:
    label = "your kubectl uses the game's cluster"
    game_server = cluster.server()
    shell = ClusterClient(kubeconfig=None, kubectl_bin=cluster.kubectl_bin)
    shell_server = shell.server()
    if shell_server and shell_server == game_server:
        return DiagnosticResult(True, label, shell_server)
    if shell_server:
        detail = (
            f"kubectl in this terminal talks to '{shell.current_context()}' ({shell_server}), "
            f"not the game's cluster ({game_server}). Commands you type there won't reach it."
        )
    else:
        detail = "kubectl in this terminal has no cluster set up, so commands you type won't reach the game's cluster."
    home = os.path.expanduser("~")
    path = cluster.kubeconfig or os.path.expanduser(GAME_KUBECONFIG)
    if path.startswith(home + os.sep):
        path = "$HOME" + path[len(home):]
    return DiagnosticResult(
        False, label, detail,
        f"Point kubectl at the game's cluster in every terminal you play in:\n    export KUBECONFIG={path}",
    )


def _ready_node(nodes_output: str) -> Optional[str]:
    """The first Ready node's line in `kubectl get nodes --no-headers`
    output, or None."""
    return next((line for line in nodes_output.strip().splitlines() if _node_is_ready(line)), None)


def _node_is_ready(line: str) -> bool:
    """True when a `kubectl get nodes --no-headers` line has STATUS Ready.

    STATUS is the second column and may carry other conditions after a comma
    (`Ready,SchedulingDisabled`); `NotReady` must not count.
    """
    fields = line.split()
    return len(fields) > 1 and "Ready" in fields[1].split(",")


def is_connected(results: List[DiagnosticResult]) -> bool:
    for r in results:
        if r.label == "cluster reachable":
            return r.ok
    return False
