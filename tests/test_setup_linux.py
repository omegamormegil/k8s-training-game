"""The Linux setup installer, as a new learner runs it.

Each test runs ./setup.sh on a FakeMachine (see fake_machine.py) with stub
apt-get, dnf, sudo, curl, k0s, systemctl, kubectl, python3 and uname
commands. The stub sudo runs its command as the same user, with a PATH that
leaves out the folder k0s is installed into, like sudo's secure_path on
Fedora and RHEL.
"""
import os
import shutil
import sys

import pytest

from tests.fake_machine import COMMON_STUBS, EXPORT_LINE, OLD_EXPORT_LINE, PATH_LINE, PROFILE_MARKER, FakeMachine

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the Linux installer is a bash script")

KUBECTL_BINARY = "fake kubectl binary"

LINUX_STUBS = {
    "uname": """
        case "$1" in
            -m) echo "${FAKE_ARCH:-x86_64}" ;;
            *) echo Linux ;;
        esac
    """,
    "sudo": """
        log sudo "$(basename "$1")" "${@:2}"
        PATH="$FAKE_BIN:$FAKE_CORE" exec "$@"
    """,
    "apt-get": """
        log apt-get "$@"
        [ "$1" = install ] && install_packages "$@"
        exit 0
    """,
    "dnf": """
        log dnf "$@"
        [ "$1" = install ] && install_packages "$@"
        exit 0
    """,
    "curl": """
        log curl "$@"
        out=""
        while [ $# -gt 1 ]; do
            [ "$1" = -o ] && out="$2"
            shift
        done
        case "$1" in
            https://get.k0s.sh) body='cp "$FAKE_STUBS/k0s" "$FAKE_LOCAL_BIN/k0s"' ;;
            */stable.txt) body=v1.33.1 ;;
            */kubectl) body="KUBECTL_BINARY" ;;
            */kubectl.sha256)
                body="$(echo "KUBECTL_BINARY" | sha256sum | cut -d' ' -f1)"
                [ -f "$FAKE_STATE/bad-checksum" ] && body=0000
                ;;
            *) exit 22 ;;
        esac
        if [ -n "$out" ]; then echo "$body" > "$out"; else echo "$body"; fi
    """.replace("KUBECTL_BINARY", KUBECTL_BINARY),
    "install": """
        log install "$@"
        install_stub kubectl
    """,
    "systemctl": """
        log systemctl "$@"
        [ "$1" = cat ] && [ -f "$FAKE_STATE/k0s-installed" ]
    """,
    "k0s": """
        log k0s "$@"
        case "$1" in
            install) touch "$FAKE_STATE/k0s-installed" ;;
            start)
                [ -f "$FAKE_STATE/k0s-installed" ] || exit 1
                touch "$FAKE_STATE/k0s-running"
                ;;
            status) [ -f "$FAKE_STATE/k0s-running" ] ;;
            stop) rm -f "$FAKE_STATE/k0s-running" ;;
            reset) rm -f "$FAKE_STATE/k0s-installed" ;;
            kubeconfig) echo "fake: kubeconfig" ;;
        esac
    """,
}

EVERY_TOOL = ("apt-get", "sudo", "systemctl", "install", "git", "curl", "kubectl", "python3")


class FakeLinux(FakeMachine):
    """A learner's Linux machine."""

    STUBS = {**COMMON_STUBS, **LINUX_STUBS}
    TOOLS = EVERY_TOOL


@pytest.fixture
def linux(tmp_path):
    return FakeLinux(tmp_path)


def test_one_command_sets_up_a_linux_machine(linux):
    result = linux.run("--yes")

    assert result.returncode == 0, result.stdout + result.stderr
    calls = linux.calls()
    assert "sudo k0s install controller --single" in calls
    assert "sudo k0s start" in calls
    assert (linux.home / ".kube" / "k8s-quest.config").read_text() == "fake: kubeconfig\n"
    assert linux.profile().count(EXPORT_LINE) == 1
    assert "python3 -m venv .venv" in calls
    assert "venv-pip install -r requirements.txt" in calls
    assert "venv-python k8s-quest.py --version" in calls
    assert any(c.startswith("kubectl KUBECONFIG=") and c.endswith("get nodes") for c in calls)
    assert "k8s-quest is ready" in result.stdout


def test_rerunning_reuses_k0s_the_venv_and_profile_line(linux):
    assert linux.run("--yes").returncode == 0
    first_calls = len(linux.calls())

    result = linux.run("--yes")

    assert result.returncode == 0, result.stdout + result.stderr
    second = linux.calls()[first_calls:]
    assert not any(c.startswith(("curl", "sudo k0s install", "sudo k0s start")) for c in second)
    assert "python3 -m venv .venv" not in second
    assert "venv-pip install -r requirements.txt" in second
    assert linux.profile().count(EXPORT_LINE) == 1


def test_a_stopped_k0s_is_started_again(linux):
    assert linux.run("--yes").returncode == 0
    (linux.state / "k0s-running").unlink()
    first_calls = len(linux.calls())

    assert linux.run("--yes").returncode == 0

    second = linux.calls()[first_calls:]
    assert "sudo k0s start" in second
    assert "sudo k0s install controller --single" not in second


def test_missing_packages_are_installed_with_apt_after_asking(tmp_path):
    linux = FakeLinux(tmp_path, tools=("apt-get", "sudo", "systemctl", "install", "python3"))
    (linux.state / "python-no-venv").touch()

    result = linux.run(answers="y\ny\ny\n")

    assert result.returncode == 0, result.stdout + result.stderr
    calls = linux.calls()
    assert "sudo apt-get update" in calls
    assert "sudo apt-get install -y git curl python3 python3-venv python3-pip" in calls
    assert result.stdout.count("[y/N]") == 3


def test_kubectl_is_downloaded_for_the_machines_architecture(tmp_path):
    linux = FakeLinux(tmp_path, tools=("apt-get", "sudo", "systemctl", "install", "git", "curl", "python3"))

    result = linux.run("--yes", FAKE_ARCH="aarch64")

    assert result.returncode == 0, result.stdout + result.stderr
    calls = linux.calls()
    assert any(c.startswith("curl") and c.endswith("/v1.33.1/bin/linux/arm64/kubectl") for c in calls)
    assert any(c.startswith("sudo install -o root -g root -m 0755") and c.endswith("/usr/local/bin/kubectl") for c in calls)


def test_fedora_installs_missing_packages_with_dnf(tmp_path):
    linux = FakeLinux(tmp_path, tools=("dnf", "sudo", "systemctl", "install", "curl", "kubectl", "python3"))

    result = linux.run("--yes")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "sudo dnf install -y git" in linux.calls()
    assert not any(c.startswith("sudo apt-get") for c in linux.calls())


def test_declining_an_install_stops_with_the_command_to_run(tmp_path):
    linux = FakeLinux(tmp_path, tools=("apt-get", "sudo", "systemctl", "install", "curl", "kubectl", "python3"))

    result = linux.run(answers="n\n")

    assert result.returncode != 0
    assert not any(c.startswith("sudo") for c in linux.calls())
    assert "sudo apt-get install git" in result.stdout
    assert "./setup.sh" in result.stdout


def test_declining_k0s_stops_without_using_sudo(linux):
    result = linux.run(answers="n\n")

    assert result.returncode != 0
    assert not any(c.startswith("sudo") for c in linux.calls())
    assert "./scripts/install_k0s.sh" in result.stdout


def test_a_machine_without_apt_or_dnf_says_what_to_install(tmp_path):
    linux = FakeLinux(tmp_path, tools=("sudo", "systemctl", "install", "curl", "kubectl", "python3"))

    result = linux.run("--yes")

    assert result.returncode != 0
    assert "Install git yourself" in result.stdout


def test_a_kubectl_download_with_the_wrong_checksum_is_not_installed(tmp_path):
    linux = FakeLinux(tmp_path, tools=("apt-get", "sudo", "systemctl", "install", "git", "curl", "python3"))
    (linux.state / "bad-checksum").touch()

    result = linux.run("--yes")

    assert result.returncode != 0
    assert not any(c.startswith("sudo install") for c in linux.calls())
    assert "checksum" in result.stdout


def test_a_python_older_than_3_9_stops_with_a_next_step(linux):
    (linux.state / "python-old").touch()

    result = linux.run("--yes")

    assert result.returncode != 0
    assert "Python 3.9 or newer" in result.stdout
    assert "./setup.sh" in result.stdout


def test_zsh_users_get_kubeconfig_in_their_zshrc(linux):
    assert linux.run("--yes", shell="/usr/bin/zsh").returncode == 0

    assert linux.profile(".zshrc").count(EXPORT_LINE) == 1
    assert EXPORT_LINE not in linux.profile(".bashrc")


def test_a_kubeconfig_line_already_in_bash_profile_is_not_added_to_bashrc(linux):
    (linux.home / ".bash_profile").write_text(EXPORT_LINE + "\n")

    assert linux.run("--yes").returncode == 0

    assert EXPORT_LINE not in linux.profile(".bashrc")


def test_an_unreachable_cluster_fails_with_a_next_step(linux):
    result = linux.run("--yes", FAKE_KUBECTL_FAIL="1")

    assert result.returncode != 0
    assert "sudo k0s status" in result.stdout
    assert "./setup.sh" in result.stdout


def test_any_failed_step_names_the_step_and_how_to_retry(linux):
    (linux.stubs / "k0s").write_text("#!/bin/bash\nexit 1\n")

    result = linux.run("--yes")

    assert result.returncode != 0
    assert "Setup stopped while starting the k0s cluster" in result.stdout
    assert "./setup.sh" in result.stdout


def test_the_closing_message_says_to_type_kubectl_in_another_terminal(linux):
    result = linux.run("--yes")

    closing = result.stdout.split("==> Checking the game and the cluster")[-1]
    assert "another terminal" in closing
    assert "press c" in closing
    assert EXPORT_LINE in closing  # for a terminal opened before setup


def test_a_successful_setup_ends_with_how_to_start_the_game(linux):
    result = linux.run("--yes")

    closing = result.stdout.split("==> Checking the game and the cluster")[-1]
    assert "k8s-quest" in closing
    assert "./k8s-quest.py" in closing
    assert "source .venv/bin/activate" not in closing


def test_setup_links_k8s_quest_and_uninstall_removes_it(linux):
    assert linux.run("--yes").returncode == 0
    link = linux.home / ".local" / "bin" / "k8s-quest"
    assert os.readlink(link) == str(linux.repo / "k8s-quest.py")
    assert linux.profile().count(PATH_LINE) == 1

    assert linux.run("--uninstall", answers="y\n").returncode == 0

    assert not os.path.lexists(link)
    assert PATH_LINE not in linux.profile()


def test_uninstall_reverses_what_setup_did(linux):
    (linux.home / ".bashrc").write_text("alias k=kubectl\n")
    assert linux.run("--yes").returncode == 0

    result = linux.run("--uninstall", answers="y\n")

    assert result.returncode == 0, result.stdout + result.stderr
    calls = linux.calls()
    assert "sudo k0s stop" in calls
    assert "sudo k0s reset" in calls
    assert not (linux.home / ".kube" / "k8s-quest.config").exists()
    assert not (linux.repo / ".venv").exists()
    assert not (linux.repo / ".setup-created-cluster").exists()
    assert linux.profile().strip() == "alias k=kubectl"
    assert "reboot" in result.stdout.lower()


def test_declining_uninstall_changes_nothing(linux):
    assert linux.run("--yes").returncode == 0

    result = linux.run("--uninstall", answers="n\n")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "sudo k0s reset" not in linux.calls()
    assert (linux.home / ".kube" / "k8s-quest.config").exists()
    assert (linux.repo / ".venv").exists()
    assert EXPORT_LINE in linux.profile()


def test_uninstall_asks_separately_before_resetting_a_cluster_setup_did_not_create(linux):
    shutil.copy(linux.stubs / "k0s", linux.local_bin / "k0s")
    (linux.state / "k0s-installed").touch()
    (linux.state / "k0s-running").touch()
    assert linux.run("--yes").returncode == 0  # reuses the learner's own cluster

    result = linux.run("--uninstall", answers="y\nn\n")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "sudo k0s reset" not in linux.calls()
    assert not (linux.repo / ".venv").exists()


def test_a_python3_the_packages_cannot_fix_is_named_with_a_next_step(linux):
    # A pyenv or conda python3 without venv: installing python3-venv fixes
    # the system Python, not the one on PATH.
    (linux.state / "python-no-venv").touch()
    (linux.state / "python-not-system").touch()

    result = linux.run("--yes")

    assert result.returncode != 0
    assert "sudo apt-get install -y python3 python3-venv python3-pip" in linux.calls()
    assert str(linux.bin / "python3") in result.stdout
    assert "pyenv or conda" in result.stdout
    assert "./setup.sh" in result.stdout


def test_rerunning_replaces_the_kubeconfig_line_an_older_setup_added(linux):
    (linux.home / ".bashrc").write_text(f"alias k=kubectl\n\n{PROFILE_MARKER}\n{OLD_EXPORT_LINE}\n")

    assert linux.run("--yes").returncode == 0

    profile = linux.profile()
    assert OLD_EXPORT_LINE not in profile
    assert profile.count(EXPORT_LINE) == 1
    assert profile.startswith("alias k=kubectl\n")


def test_uninstall_also_removes_the_kubeconfig_line_an_older_setup_added(linux):
    assert linux.run("--yes").returncode == 0
    with open(linux.home / ".bashrc", "a") as f:
        f.write(f"\n{PROFILE_MARKER}\n{OLD_EXPORT_LINE}\n")

    assert linux.run("--uninstall", answers="y\n").returncode == 0

    assert "KUBECONFIG" not in linux.profile()
