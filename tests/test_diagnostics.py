"""The startup checks, as the learner sees them before playing.

A stub kubectl stands in for the real one. Each fake kubeconfig file holds
just its cluster's server address; the stub reads the file named by
--kubeconfig, or else by KUBECONFIG, like kubectl does.
"""
import os
import platform
import stat

import pytest

from game.cluster import ClusterClient
from game.diagnostics import is_connected, run_diagnostics, start_stopped_vm

GAME_SERVER = "https://127.0.0.1:6443"

STUB_KUBECTL = """#!/bin/bash
config="$KUBECONFIG"
if [ "$1" = --kubeconfig ]; then config="$2"; shift 2; fi
[ -n "$config" ] && [ -f "$config" ] || { echo "no configuration has been provided" >&2; exit 1; }
case "$*" in
    "config view --minify -o jsonpath={.clusters[0].cluster.server}") cat "$config" ;;
    "config current-context") basename "$config" .config ;;
    "get --raw /healthz") echo ok ;;
    "get nodes --no-headers") echo "${STUB_NODES-k0s   Ready   control-plane   1m   v1.33.1+k0s}" ;;
    *) exit 1 ;;
esac
"""


@pytest.fixture
def kubectl(tmp_path):
    path = tmp_path / "kubectl"
    path.write_text(STUB_KUBECTL)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


@pytest.fixture
def game_cluster(tmp_path, kubectl):
    config = tmp_path / "k8s-quest.config"
    config.write_text(GAME_SERVER)
    return ClusterClient(kubeconfig=str(config), kubectl_bin=kubectl)


def kubeconfig(tmp_path, name, server):
    path = tmp_path / f"{name}.config"
    path.write_text(server)
    return str(path)


def shell_check(results):
    return next(r for r in results if r.label.startswith("kubectl in this terminal"))


def test_a_terminal_pointing_at_the_games_cluster_passes(tmp_path, monkeypatch, game_cluster):
    monkeypatch.setenv("KUBECONFIG", game_cluster.kubeconfig)

    results = run_diagnostics(game_cluster)

    assert all(r.ok for r in results)
    assert shell_check(results).ok


def test_a_terminal_pointing_at_another_cluster_is_warned_about(tmp_path, monkeypatch, game_cluster):
    monkeypatch.setenv("KUBECONFIG", kubeconfig(tmp_path, "work", "https://prod.example.com:443"))

    results = run_diagnostics(game_cluster)

    check = shell_check(results)
    assert not check.ok
    assert "work" in check.detail
    assert "https://prod.example.com:443" in check.detail
    assert "export KUBECONFIG=" in check.fix
    assert is_connected(results)  # a warning, not a blocker: the game's cluster is fine


def test_a_copy_of_the_games_kubeconfig_counts_as_the_games_cluster(tmp_path, monkeypatch, game_cluster):
    monkeypatch.setenv("KUBECONFIG", kubeconfig(tmp_path, "merged", GAME_SERVER))

    assert shell_check(run_diagnostics(game_cluster)).ok


def test_a_terminal_with_no_kubeconfig_is_warned_about(tmp_path, monkeypatch, game_cluster):
    monkeypatch.setenv("KUBECONFIG", str(tmp_path / "missing.config"))

    check = shell_check(run_diagnostics(game_cluster))

    assert not check.ok
    assert "export KUBECONFIG=" in check.fix


def test_a_terminal_whose_kubectl_misses_the_games_cluster_says_so_in_its_title(tmp_path, monkeypatch, game_cluster):
    monkeypatch.setenv("KUBECONFIG", str(tmp_path / "missing.config"))

    check = shell_check(run_diagnostics(game_cluster))

    assert check.label == "kubectl in this terminal isn't set up for the game's cluster"
    assert "every terminal you type kubectl in" in check.fix


def test_a_terminal_whose_kubectl_reaches_the_games_cluster_says_so_in_its_title(monkeypatch, game_cluster):
    monkeypatch.setenv("KUBECONFIG", game_cluster.kubeconfig)

    assert shell_check(run_diagnostics(game_cluster)).label == "kubectl in this terminal uses the game's cluster"


def node_check(results):
    return next(r for r in results if r.label == "node Ready")


def test_a_not_ready_node_fails_the_node_ready_check(monkeypatch, game_cluster):
    monkeypatch.setenv("STUB_NODES", "k0s   NotReady   control-plane   1m   v1.33.1+k0s")

    results = run_diagnostics(game_cluster)

    check = node_check(results)
    assert not check.ok
    assert "NotReady" in check.detail
    assert "Give the cluster a little longer" in check.fix
    assert is_connected(results)  # the API server answers; the node just is not up yet


@pytest.mark.parametrize("status", ["Ready", "Ready,SchedulingDisabled"])
def test_a_ready_node_passes_the_node_ready_check(monkeypatch, game_cluster, status):
    monkeypatch.setenv("STUB_NODES", f"k0s   {status}   control-plane   1m   v1.33.1+k0s")

    assert node_check(run_diagnostics(game_cluster)).ok


@pytest.mark.parametrize("status", ["NotReady", "NotReady,SchedulingDisabled"])
def test_a_not_ready_node_fails_whatever_else_it_reports(monkeypatch, game_cluster, status):
    monkeypatch.setenv("STUB_NODES", f"k0s   {status}   control-plane   1m   v1.33.1+k0s")

    assert not node_check(run_diagnostics(game_cluster)).ok


def test_one_ready_node_among_not_ready_ones_is_enough(monkeypatch, game_cluster):
    monkeypatch.setenv(
        "STUB_NODES",
        "worker   NotReady   <none>   1m   v1.33.1+k0s\ncontroller   Ready   control-plane   2m   v1.33.1+k0s",
    )

    assert node_check(run_diagnostics(game_cluster)).ok


# The Lima VM on a Mac. The stub limactl keeps the VM's status in a file;
# the stub kubectl can't reach the cluster while it says Stopped.
STUB_LIMACTL = """#!/bin/bash
echo "limactl $*" >> "$LIMA_STATE/calls"
case "$1" in
    list) cat "$LIMA_STATE/status" ;;
    start)
        [ -f "$LIMA_STATE/start-fails" ] && exit 1
        echo Running > "$LIMA_STATE/status"
        ;;
esac
"""

VM_KUBECTL = """#!/bin/bash
grep -qx Running "$LIMA_STATE/status" || { echo "connection refused" >&2; exit 1; }
exec "$REAL_STUB_KUBECTL" "$@"
"""


@pytest.fixture
def mac_vm(tmp_path, monkeypatch, kubectl):
    """A Mac whose Lima VM 'k0s' is Stopped; returns the folder holding the
    VM's status and the calls made to limactl."""
    state = tmp_path / "lima"
    state.mkdir()
    (state / "status").write_text("Stopped\n")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in (("limactl", STUB_LIMACTL), ("kubectl", VM_KUBECTL)):
        path = bin_dir / name
        path.write_text(body)
        path.chmod(path.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("LIMA_STATE", str(state))
    monkeypatch.setenv("REAL_STUB_KUBECTL", kubectl)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    return state


@pytest.fixture
def vm_cluster(tmp_path, mac_vm):
    config = tmp_path / "k8s-quest.config"
    config.write_text(GAME_SERVER)
    return ClusterClient(kubeconfig=str(config), kubectl_bin="kubectl")


def limactl_calls(state):
    path = state / "calls"
    return path.read_text().splitlines() if path.exists() else []


def test_a_stopped_vm_is_started_before_play(mac_vm, vm_cluster):
    said = []

    started = start_stopped_vm(vm_cluster, said.append, poll_seconds=0)

    assert started
    assert said == ["Starting the cluster VM…"]
    assert "limactl start k0s" in limactl_calls(mac_vm)
    assert all(r.ok for r in run_diagnostics(vm_cluster) if not r.label.startswith("kubectl in this terminal"))


def test_a_vm_that_fails_to_start_leaves_the_fix_message(mac_vm, vm_cluster):
    (mac_vm / "start-fails").touch()

    assert not start_stopped_vm(vm_cluster, lambda _: None, poll_seconds=0)

    reachable = next(r for r in run_diagnostics(vm_cluster) if r.label == "cluster reachable")
    assert not reachable.ok
    assert "limactl start k0s" in reachable.fix


def test_a_vm_whose_node_never_gets_ready_gives_up_after_the_time_limit(mac_vm, vm_cluster, monkeypatch):
    monkeypatch.setenv("STUB_NODES", "k0s   NotReady   control-plane   1m   v1.33.1+k0s")

    assert not start_stopped_vm(vm_cluster, lambda _: None, timeout=1, poll_seconds=0.2)

    assert "limactl start k0s" in limactl_calls(mac_vm)
    assert not node_check(run_diagnostics(vm_cluster)).ok


def test_a_running_vm_is_left_alone(mac_vm, vm_cluster):
    (mac_vm / "status").write_text("Running\n")
    said = []

    assert not start_stopped_vm(vm_cluster, said.append, poll_seconds=0)

    assert said == []
    assert "limactl start k0s" not in limactl_calls(mac_vm)


def test_linux_never_starts_a_vm(mac_vm, vm_cluster, monkeypatch):
    monkeypatch.setattr(platform, "system", lambda: "Linux")

    assert not start_stopped_vm(vm_cluster, lambda _: None, poll_seconds=0)

    assert "limactl start k0s" not in limactl_calls(mac_vm)
