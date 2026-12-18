"""The macOS setup installer, as a new learner runs it.

Each test runs ./setup.sh on a FakeMachine (see fake_machine.py) with stub
brew, limactl, kubectl, python3 and uname commands.
"""
import os
import sys

import pytest

from tests.fake_machine import COMMON_STUBS, EXPORT_LINE, OLD_EXPORT_LINE, PATH_LINE, PROFILE_MARKER, FakeMachine

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the macOS installer is a bash script")

MAC_STUBS = {
    "uname": """
        case "$1" in
            -m) echo "${FAKE_ARCH:-arm64}" ;;
            *) echo "${FAKE_OS:-Darwin}" ;;
        esac
    """,
    "brew": """
        log brew "$@"
        if [ "$1" = install ]; then
            case "$2" in
                lima) install_stub limactl ;;
                kubectl) install_stub kubectl ;;
                python|python3) rm -f "$FAKE_STATE/python-old" ;;
                git) install_stub git ;;
            esac
        fi
    """,
    "limactl": """
        log limactl "$@"
        names="$FAKE_STATE/lima-instances"
        touch "$names"
        case "$1" in
            list)
                if [ "$2" = "--format" ]; then cat "$names"; exit 0; fi
                case "$4" in
                    *Status*) echo "$(cat "$FAKE_STATE/lima-status" 2>/dev/null || echo Running)" ;;
                    *Dir*) echo "$FAKE_STATE/lima/$2" ;;
                esac
                ;;
            start)
                case "$2" in
                    --name=*)
                        name="${2#--name=}"
                        echo "$name" >> "$names"
                        mkdir -p "$FAKE_STATE/lima/$name/copied-from-guest"
                        echo "fake: kubeconfig" > "$FAKE_STATE/lima/$name/copied-from-guest/kubeconfig.yaml"
                        ;;
                esac
                echo Running > "$FAKE_STATE/lima-status"
                ;;
            stop) echo Stopped > "$FAKE_STATE/lima-status" ;;
            delete)
                grep -vx "$2" "$names" > "$names.new" || true
                mv "$names.new" "$names"
                rm -rf "$FAKE_STATE/lima/$2"
                ;;
        esac
    """,
}


class FakeMac(FakeMachine):
    """A learner's Mac."""

    STUBS = {**COMMON_STUBS, **MAC_STUBS}
    TOOLS = ("brew", "git", "limactl", "kubectl", "python3")
    SHELL = "/bin/zsh"
    PROFILE = ".zshrc"


@pytest.fixture
def mac(tmp_path):
    return FakeMac(tmp_path)


def test_one_command_sets_up_a_mac_that_has_every_tool(mac):
    result = mac.run("--yes")

    assert result.returncode == 0, result.stdout + result.stderr
    calls = mac.calls()
    assert "limactl start --name=k0s template:k0s" in calls
    assert (mac.home / ".kube" / "k8s-quest.config").read_text() == "fake: kubeconfig\n"
    assert mac.profile().count(EXPORT_LINE) == 1
    assert "python3 -m venv .venv" in calls
    assert "venv-pip install -r requirements.txt" in calls
    assert "venv-python k8s-quest.py --version" in calls
    assert any(c.startswith("kubectl KUBECONFIG=") and c.endswith("get nodes") for c in calls)
    assert "k8s-quest 1.1-beta" in result.stdout


def test_rerunning_reuses_the_vm_venv_and_profile_line(mac):
    assert mac.run("--yes").returncode == 0
    first_calls = len(mac.calls())

    result = mac.run("--yes")

    assert result.returncode == 0, result.stdout + result.stderr
    second = mac.calls()[first_calls:]
    assert not any(c.startswith("limactl start --name=") for c in second)
    assert "python3 -m venv .venv" not in second
    assert "venv-pip install -r requirements.txt" in second
    assert mac.profile().count(EXPORT_LINE) == 1


def test_a_stopped_vm_is_started_again(mac):
    assert mac.run("--yes").returncode == 0
    (mac.state / "lima-status").write_text("Stopped\n")
    first_calls = len(mac.calls())

    assert mac.run("--yes").returncode == 0

    assert "limactl start k0s" in mac.calls()[first_calls:]


def test_missing_tools_are_installed_with_homebrew_after_asking(tmp_path):
    mac = FakeMac(tmp_path, tools=("brew", "python3"))

    result = mac.run(answers="y\ny\ny\n")

    assert result.returncode == 0, result.stdout + result.stderr
    calls = mac.calls()
    for package in ("git", "lima", "kubectl"):
        assert f"brew install {package}" in calls
    assert result.stdout.count("[y/N]") == 3


def test_declining_an_install_stops_with_the_command_to_run(tmp_path):
    mac = FakeMac(tmp_path, tools=("brew", "git", "python3", "kubectl"))

    result = mac.run(answers="n\n")

    assert result.returncode != 0
    assert not any(c.startswith("brew install") for c in mac.calls())
    assert "brew install lima" in result.stdout
    assert "./setup.sh" in result.stdout


def test_a_python_older_than_3_9_is_replaced_with_homebrews(mac):
    (mac.state / "python-old").touch()

    result = mac.run("--yes")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "brew install python" in mac.calls()


def test_bash_users_get_kubeconfig_in_their_bash_profile(mac):
    assert mac.run("--yes", shell="/bin/bash").returncode == 0

    assert mac.profile(".bash_profile").count(EXPORT_LINE) == 1
    assert EXPORT_LINE not in mac.profile(".zshrc")


def test_an_unreachable_cluster_fails_with_a_next_step(mac):
    result = mac.run("--yes", FAKE_KUBECTL_FAIL="1")

    assert result.returncode != 0
    assert "limactl shell k0s -- sudo k0s status" in result.stdout
    assert "./setup.sh" in result.stdout


def test_any_failed_step_names_the_step_and_how_to_retry(mac):
    (mac.bin / "limactl").write_text("#!/bin/bash\nexit 1\n")

    result = mac.run("--yes")

    assert result.returncode != 0
    assert "Setup stopped while starting the k0s cluster" in result.stdout
    assert "./setup.sh" in result.stdout


def test_uninstall_reverses_what_setup_did(mac):
    (mac.home / ".zshrc").write_text("alias k=kubectl\n")
    assert mac.run("--yes").returncode == 0

    result = mac.run("--uninstall", answers="y\n")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "limactl delete k0s" in mac.calls()
    assert not (mac.home / ".kube" / "k8s-quest.config").exists()
    assert not (mac.repo / ".venv").exists()
    assert mac.profile().strip() == "alias k=kubectl"


def test_declining_uninstall_changes_nothing(mac):
    assert mac.run("--yes").returncode == 0

    result = mac.run("--uninstall", answers="n\n")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "limactl delete k0s" not in mac.calls()
    assert (mac.home / ".kube" / "k8s-quest.config").exists()
    assert (mac.repo / ".venv").exists()
    assert EXPORT_LINE in mac.profile()


def test_the_closing_message_says_to_type_kubectl_in_another_terminal(mac):
    result = mac.run("--yes")

    closing = result.stdout.split("==> Checking the game and the cluster")[-1]
    assert "another terminal" in closing
    assert "press c" in closing
    assert EXPORT_LINE in closing  # for a terminal opened before setup


def test_a_successful_setup_ends_with_how_to_start_the_game(mac):
    result = mac.run("--yes")

    closing = result.stdout.split("==> Checking the game and the cluster")[-1]
    assert "k8s-quest" in closing
    assert "./k8s-quest.py" in closing
    assert "source .venv/bin/activate" not in closing
    assert "limactl start" not in closing


def test_setup_puts_k8s_quest_on_the_path(mac):
    assert mac.run("--yes").returncode == 0

    link = mac.home / ".local" / "bin" / "k8s-quest"
    assert os.readlink(link) == str(mac.repo / "k8s-quest.py")
    assert mac.profile().count(PATH_LINE) == 1


def test_rerunning_keeps_one_link_and_one_path_line(mac):
    assert mac.run("--yes").returncode == 0

    assert mac.run("--yes").returncode == 0

    assert os.readlink(mac.home / ".local" / "bin" / "k8s-quest") == str(mac.repo / "k8s-quest.py")
    assert mac.profile().count(PATH_LINE) == 1


def test_a_path_that_already_has_local_bin_is_left_as_it_is(mac):
    local_bin = mac.home / ".local" / "bin"

    assert mac.run("--yes", PATH=f"{local_bin}:{mac.local_bin}:{mac.bin}:{mac.core}").returncode == 0

    assert (local_bin / "k8s-quest").is_symlink()
    assert PATH_LINE not in mac.profile()


def test_uninstall_removes_the_link(mac):
    assert mac.run("--yes").returncode == 0
    assert (mac.home / ".local" / "bin" / "k8s-quest").is_symlink()

    assert mac.run("--uninstall", answers="y\n").returncode == 0

    assert not os.path.lexists(mac.home / ".local" / "bin" / "k8s-quest")


def test_uninstall_keeps_a_link_to_another_checkout(mac, tmp_path):
    assert mac.run("--yes").returncode == 0
    link = mac.home / ".local" / "bin" / "k8s-quest"
    link.unlink()
    os.symlink(tmp_path / "other" / "k8s-quest.py", link)

    assert mac.run("--uninstall", answers="y\n").returncode == 0

    assert os.readlink(link) == str(tmp_path / "other" / "k8s-quest.py")


def test_uninstall_keeps_a_kubeconfig_line_the_learner_wrote_by_hand(mac):
    (mac.home / ".zshrc").write_text(EXPORT_LINE + "\n")
    assert mac.run("--yes").returncode == 0

    assert mac.run("--uninstall", answers="y\n").returncode == 0

    assert mac.profile().strip() == EXPORT_LINE


def test_uninstall_asks_separately_before_deleting_a_vm_setup_did_not_create(mac):
    (mac.state / "lima-instances").write_text("k0s\n")
    guest = mac.state / "lima" / "k0s" / "copied-from-guest"
    guest.mkdir(parents=True)
    (guest / "kubeconfig.yaml").write_text("fake: kubeconfig\n")
    assert mac.run("--yes").returncode == 0  # reuses the learner's own VM

    result = mac.run("--uninstall", answers="y\nn\n")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "limactl delete k0s" not in mac.calls()
    assert not (mac.repo / ".venv").exists()


def test_uninstall_keeps_a_symlinked_profile_a_symlink(mac, tmp_path):
    dotfiles = tmp_path / "dotfiles"
    dotfiles.mkdir()
    (dotfiles / "zshrc").write_text("alias k=kubectl\n")
    os.symlink(dotfiles / "zshrc", mac.home / ".zshrc")
    assert mac.run("--yes").returncode == 0

    assert mac.run("--uninstall", answers="y\n").returncode == 0

    assert (mac.home / ".zshrc").is_symlink()
    assert (dotfiles / "zshrc").read_text().strip() == "alias k=kubectl"


def test_a_failed_uninstall_says_how_to_retry_it(mac):
    assert mac.run("--yes").returncode == 0
    (mac.bin / "limactl").write_text("#!/bin/bash\n[ \"$1\" = list ] && echo k0s && exit 0\nexit 1\n")

    result = mac.run("--uninstall", answers="y\n")

    assert result.returncode != 0
    assert "./setup.sh --uninstall" in result.stdout


def test_setup_waits_for_a_cluster_that_is_still_starting(mac):
    (mac.state / "kubectl-fails-left").write_text("5\n")

    result = mac.run("--yes")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "k8s-quest is ready" in result.stdout


def test_a_kubeconfig_line_already_in_zprofile_is_not_added_to_zshrc(mac):
    (mac.home / ".zprofile").write_text(EXPORT_LINE + "\n")

    assert mac.run("--yes").returncode == 0

    assert EXPORT_LINE not in mac.profile(".zshrc")
    assert mac.profile(".zprofile") == EXPORT_LINE + "\n"


def test_rerunning_replaces_the_kubeconfig_line_an_older_setup_added(mac):
    (mac.home / ".zshrc").write_text(f"{PROFILE_MARKER}\n{OLD_EXPORT_LINE}\n")

    assert mac.run("--yes").returncode == 0

    profile = mac.profile()
    assert OLD_EXPORT_LINE not in profile
    assert profile.count(EXPORT_LINE) == 1
