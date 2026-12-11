"""The startup checks, as the learner sees them before playing.

A stub kubectl stands in for the real one. Each fake kubeconfig file holds
just its cluster's server address; the stub reads the file named by
--kubeconfig, or else by KUBECONFIG, like kubectl does.
"""
import stat

import pytest

from game.cluster import ClusterClient
from game.diagnostics import is_connected, run_diagnostics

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
    return next(r for r in results if r.label == "your kubectl uses the game's cluster")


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
