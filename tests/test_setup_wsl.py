"""The Windows setup installer's WSL half, as setup.ps1 runs it.

setup.ps1 gets WSL2 and an Ubuntu distro in place, then runs
scripts/setup_wsl.sh inside Ubuntu from the Windows checkout (/mnt/c/...).
Each test runs that script on a FakeMachine (see fake_machine.py) with stub
git, sudo, ps and uname commands. The stub git clone makes a repo whose
setup.sh only logs its arguments: the Linux installer it stands for has its
own tests in test_setup_linux.py.
"""
import sys

import pytest

from tests.fake_machine import COMMON_STUBS, FakeMachine

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the WSL installer is a bash script")

PUBLISHED = "https://github.com/omegamormegil/k8s-training-game.git"
# The Windows checkout is a learner's fork, so a test can tell it apart.
ORIGIN = "https://github.com/a-learner/k8s-training-game.git"
SYSTEMD_ON = "[boot]\nsystemd=true\n"
RESTART_NEEDED = 75

WSL_STUBS = {
    "uname": """
        case "$1" in
            -m) echo x86_64 ;;
            -r) echo "${FAKE_KERNEL:-6.6.87.2-microsoft-standard-WSL2}" ;;
            *) [ "$FAKE_KERNEL" = MINGW ] && echo MINGW64_NT-10.0-26100 || echo Linux ;;
        esac
    """,
    "sudo": """
        log sudo "$(basename "$1")" "${@:2}"
        PATH="$FAKE_BIN:$FAKE_CORE" exec "$@"
    """,
    "ps": """
        if [ -f "$FAKE_STATE/systemd-running" ]; then echo systemd; else echo init; fi
    """,
    "git": """
        log git "$@"
        if [ "$1" = -C ]; then shift 2; fi
        if [ "$1" = -c ]; then shift 2; fi
        case "$1" in
            remote)
                [ "$2" = get-url ] || exit 0
                [ -n "$FAKE_ORIGIN" ] || exit 2
                echo "$FAKE_ORIGIN"
                ;;
            clone)
                mkdir -p "$3/.git"
                printf '#!/bin/bash\\necho "k8s-quest-setup $*" >> "$FAKE_STATE/calls"\\n' > "$3/setup.sh"
                ;;
        esac
    """,
}


class FakeWSL(FakeMachine):
    """Ubuntu inside WSL2 on a learner's Windows PC, with systemd running."""

    STUBS = {**COMMON_STUBS, **WSL_STUBS}
    TOOLS = ("git", "sudo", "ps")

    def __init__(self, tmp_path, tools=None):
        super().__init__(tmp_path, tools)
        (self.repo / ".git").mkdir()  # the Windows checkout, cloned with git
        self.wsl_conf = tmp_path / "wsl.conf"
        self.wsl_conf.write_text(SYSTEMD_ON)
        (self.state / "systemd-running").touch()

    def stop_systemd(self):
        (self.state / "systemd-running").unlink()

    def run(self, *args, answers="", script="scripts/setup_wsl.sh", **env):
        env = {"FAKE_ORIGIN": ORIGIN, "WSL_CONF": str(self.wsl_conf), "WSL_DISTRO_NAME": "Ubuntu", **env}
        return super().run(*args, answers=answers, script=script, **env)

    @property
    def clone(self):
        return self.home / "k8s-quest"


@pytest.fixture
def wsl(tmp_path):
    return FakeWSL(tmp_path)


def test_clones_the_windows_checkout_into_the_linux_home_and_runs_its_setup(wsl):
    result = wsl.run("--yes")

    assert result.returncode == 0, result.stdout + result.stderr
    calls = wsl.calls()
    assert f"git -c safe.directory=* clone {wsl.repo} {wsl.clone}" in calls
    assert f"git -C {wsl.clone} remote set-url origin {ORIGIN}" in calls
    assert "k8s-quest-setup --yes" in calls


def test_an_ssh_origin_is_swapped_for_the_published_repo(wsl):
    # A fresh Ubuntu has no SSH keys, so git pull would fail there.
    result = wsl.run("--yes", FAKE_ORIGIN="git@github.com:a-learner/k8s-training-game.git")

    assert result.returncode == 0, result.stdout + result.stderr
    assert f"git -C {wsl.clone} remote set-url origin {PUBLISHED}" in wsl.calls()


def test_rerunning_reuses_the_clone(wsl):
    assert wsl.run("--yes").returncode == 0
    first_calls = len(wsl.calls())

    result = wsl.run("--yes")

    assert result.returncode == 0, result.stdout + result.stderr
    second = wsl.calls()[first_calls:]
    assert not any(c.startswith("git clone") for c in second)
    assert "k8s-quest-setup --yes" in second


def test_a_zip_download_clones_the_published_repo(wsl):
    (wsl.repo / ".git").rmdir()

    result = wsl.run("--yes", FAKE_ORIGIN="")

    assert result.returncode == 0, result.stdout + result.stderr
    assert f"git clone {PUBLISHED} {wsl.clone}" in wsl.calls()


def test_a_k8s_quest_folder_that_isnt_the_game_stops_with_a_next_step(wsl):
    wsl.clone.mkdir()
    (wsl.clone / "notes.txt").write_text("mine\n")

    result = wsl.run("--yes")

    assert result.returncode != 0
    assert not any(c.startswith("git clone") for c in wsl.calls())
    assert str(wsl.clone) in result.stdout
    assert "setup.ps1" in result.stdout


def test_systemd_is_turned_on_and_ubuntu_asked_to_restart(wsl):
    wsl.stop_systemd()
    wsl.wsl_conf.write_text("[user]\ndefault=learner\n")

    result = wsl.run(answers="y\n")

    assert result.returncode == RESTART_NEEDED, result.stdout + result.stderr
    assert any(c.startswith("sudo cp") and c.endswith(str(wsl.wsl_conf)) for c in wsl.calls())
    assert wsl.wsl_conf.read_text() == "[user]\ndefault=learner\n\n[boot]\nsystemd=true\n"
    assert not any(c.startswith(("git clone", "k8s-quest-setup")) for c in wsl.calls())


@pytest.mark.parametrize("before, after", [
    ("", SYSTEMD_ON),
    ("[boot]\ncommand=echo hi\n[user]\ndefault=learner\n",
     "[boot]\ncommand=echo hi\nsystemd=true\n[user]\ndefault=learner\n"),
    ("[boot]\nsystemd=false\n", SYSTEMD_ON),
])
def test_systemd_is_set_in_whatever_wsl_conf_is_there(wsl, before, after):
    wsl.stop_systemd()
    wsl.wsl_conf.write_text(before)

    assert wsl.run("--yes").returncode == RESTART_NEEDED

    assert wsl.wsl_conf.read_text() == after


def test_systemd_already_set_but_not_running_only_needs_a_restart(wsl):
    wsl.stop_systemd()

    result = wsl.run()

    assert result.returncode == RESTART_NEEDED, result.stdout + result.stderr
    assert "[y/N]" not in result.stdout
    assert not any(c.startswith("sudo") for c in wsl.calls())


def test_declining_systemd_stops_with_what_to_add(wsl):
    wsl.stop_systemd()
    wsl.wsl_conf.write_text("")

    result = wsl.run(answers="n\n")

    assert result.returncode not in (0, RESTART_NEEDED)
    assert wsl.wsl_conf.read_text() == ""
    assert "systemd=true" in result.stdout
    assert "setup.ps1" in result.stdout


def test_wsl1_stops_with_how_to_convert_to_wsl2(wsl):
    result = wsl.run("--yes", FAKE_KERNEL="4.4.0-19041-Microsoft")

    assert result.returncode not in (0, RESTART_NEEDED)
    assert "wsl --set-version" in result.stdout
    assert not any(c.startswith(("sudo", "git clone")) for c in wsl.calls())


def test_outside_wsl_it_points_to_setup_sh(wsl):
    result = wsl.run("--yes", FAKE_KERNEL="6.8.0-45-generic", WSL_DISTRO_NAME="")

    assert result.returncode not in (0, RESTART_NEEDED)
    assert "./setup.sh" in result.stdout
    assert not any(c.startswith(("sudo", "git clone")) for c in wsl.calls())


def test_uninstall_runs_the_clones_uninstall(wsl):
    assert wsl.run("--yes").returncode == 0

    result = wsl.run("--uninstall")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "k8s-quest-setup --uninstall" in wsl.calls()
    assert str(wsl.clone) in result.stdout  # says the folder is still there


def test_uninstall_without_a_clone_has_nothing_to_undo(wsl):
    wsl.stop_systemd()

    result = wsl.run("--uninstall")

    assert result.returncode == 0, result.stdout + result.stderr
    assert wsl.calls() == []
    assert "nothing" in result.stdout.lower()


def test_ubuntu_without_git_stops_with_how_to_install_it(tmp_path):
    wsl = FakeWSL(tmp_path, tools=("sudo", "ps"))

    result = wsl.run("--yes")

    assert result.returncode not in (0, RESTART_NEEDED)
    assert "sudo apt-get install -y git" in result.stdout
    assert "setup.ps1" in result.stdout


def test_a_custom_wsl2_kernel_still_counts_as_wsl(wsl):
    result = wsl.run("--yes", FAKE_KERNEL="6.12.0-custom")

    assert result.returncode == 0, result.stdout + result.stderr


def test_setup_sh_in_git_bash_on_windows_points_to_setup_ps1(wsl):
    result = wsl.run(script="setup.sh", FAKE_KERNEL="MINGW")

    assert result.returncode != 0
    assert "setup.ps1" in result.stdout
