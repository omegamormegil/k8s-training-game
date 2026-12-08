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


def test_setup_and_cleanup_commands_report_what_they_write_to_stderr():
    # Normal output stays hidden; stderr is how a setup step warns the learner.
    problems = ClusterClient().run_commands(["echo pod/x created", "echo 'metrics-server is slow' >&2; echo 'try later' >&2"])
    assert problems == ["metrics-server is slow", "try later"]


def test_quiet_successful_commands_report_nothing():
    assert ClusterClient().run_commands(["echo pod/x created", "true"]) == []


def test_a_failing_command_is_reported_and_the_rest_still_run(tmp_path):
    out_file = tmp_path / "done"
    problems = ClusterClient().run_commands(["exit 3", "echo 'no such pod' >&2; exit 1", f'echo done > "{out_file}"'])
    # A failure that explains itself on stderr is shown as that; a silent one by its exit status.
    assert problems == ["'exit 3' exited with status 3", "no such pod"]
    assert out_file.read_text().strip() == "done"


def test_a_command_that_times_out_is_reported():
    problems = ClusterClient(setup_timeout=1).run_commands(["sleep 2"])
    assert problems == ["'sleep 2' timed out after 1s"]


def test_a_blank_command_reports_nothing():
    assert ClusterClient().run_commands(["", "   \n  "]) == []
