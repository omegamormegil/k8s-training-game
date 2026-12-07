"""Shell commands the game runs target the same cluster as the rest of the game."""
import os

from game.cluster import ClusterClient

ECHO_KUBECONFIG = 'echo "$KUBECONFIG"'


def test_shell_commands_use_the_resolved_kubeconfig(monkeypatch):
    monkeypatch.setenv("KUBECONFIG", "/somewhere/else")
    out = ClusterClient(kubeconfig="/tmp/x").run_raw(ECHO_KUBECONFIG)
    assert out.strip() == "/tmp/x"


def test_an_exported_kubeconfig_passes_through_when_none_is_resolved(monkeypatch):
    monkeypatch.setenv("KUBECONFIG", "/exported/config")
    out = ClusterClient(kubeconfig=None).run_raw(ECHO_KUBECONFIG)
    assert out.strip() == "/exported/config"


def test_running_a_shell_command_leaves_the_game_environment_alone(monkeypatch):
    monkeypatch.setenv("KUBECONFIG", "/exported/config")
    ClusterClient(kubeconfig="/tmp/x").run_raw(ECHO_KUBECONFIG)
    assert os.environ["KUBECONFIG"] == "/exported/config"


def test_setup_and_cleanup_commands_use_the_resolved_kubeconfig(monkeypatch, tmp_path):
    monkeypatch.delenv("KUBECONFIG", raising=False)
    out_file = tmp_path / "seen"
    ClusterClient(kubeconfig="/tmp/x").run_commands([f'echo "$KUBECONFIG" > "{out_file}"'])
    assert out_file.read_text().strip() == "/tmp/x"
