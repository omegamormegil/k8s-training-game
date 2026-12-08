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


def test_the_k0s_config_fallback_reaches_shell_commands(monkeypatch, tmp_path):
    # No KUBECONFIG exported: the game falls back to ~/.kube/k0s.config, and
    # its shell commands must use that file too.
    import main

    (tmp_path / ".kube").mkdir()
    (tmp_path / ".kube" / "k0s.config").write_text("")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("KUBECONFIG", raising=False)
    monkeypatch.setattr("sys.argv", ["main.py"])
    args = main.parse_args()
    out = ClusterClient(kubeconfig=args.kubeconfig).run_raw(ECHO_KUBECONFIG)
    assert out.strip() == str(tmp_path / ".kube" / "k0s.config")


def test_setup_and_cleanup_commands_may_outlast_a_check(tmp_path):
    # Setup may wait for a Pod to pull its image and become Ready, which can
    # take far longer than a check's kubectl call is allowed.
    out_file = tmp_path / "done"
    ClusterClient(timeout=1, setup_timeout=5).run_commands([f'sleep 2 && echo done > "{out_file}"'])
    assert out_file.read_text().strip() == "done"


def test_a_check_command_still_times_out(tmp_path):
    out = ClusterClient(timeout=1, setup_timeout=5).run_raw("sleep 2")
    assert out == "ERROR: command timed out"


def test_setup_and_cleanup_commands_time_out_after_the_setup_timeout(tmp_path):
    out_file = tmp_path / "done"
    ClusterClient(timeout=5, setup_timeout=1).run_commands([f'sleep 2 && echo done > "{out_file}"'])
    assert not out_file.exists()
