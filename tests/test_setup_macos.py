"""The macOS setup installer, as a new learner runs it.

Each test copies the installer into a temporary repo, points HOME at a temporary
folder and puts stub brew, limactl, kubectl, python3 and uname commands first on
PATH. The stubs record every call, so a test can check what the installer did
without touching the real machine.
"""
import os
import shutil
import stat
import subprocess
import sys
import textwrap

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the macOS installer is a bash script")

EXPORT_LINE = "export KUBECONFIG=$HOME/.kube/k0s.config"

# The only real commands on the fake Mac's PATH, so a test never finds the real
# git, python3 or brew of the machine running it.
CORE_UTILS = ("bash", "basename", "cat", "chmod", "cmp", "cp", "dirname", "env", "grep", "mkdir", "mv", "rm", "seq", "touch", "tr")

STUBS = {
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
    "git": """
        log git "$@"
        echo "git version 2.50.0"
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
    "sleep": """
        log sleep "$@"
    """,
    "kubectl": """
        log kubectl "KUBECONFIG=$KUBECONFIG" "$@"
        if [ -f "$FAKE_STATE/kubectl-fails-left" ]; then
            left=$(cat "$FAKE_STATE/kubectl-fails-left")
            if [ "$left" -gt 0 ]; then
                echo $((left - 1)) > "$FAKE_STATE/kubectl-fails-left"
                echo "The connection to the server localhost:6443 was refused" >&2
                exit 1
            fi
        fi
        if [ -n "$FAKE_KUBECTL_FAIL" ]; then
            echo "The connection to the server was refused" >&2
            exit 1
        fi
        echo "NAME   STATUS   ROLES           AGE   VERSION"
        echo "k0s    Ready    control-plane   1m    v1.33.1+k0s"
    """,
    "python3": """
        log python3 "$@"
        if [ "$1" = -c ]; then
            [ -f "$FAKE_STATE/python-old" ] && exit 1
            exit 0
        fi
        if [ "$1" = -m ] && [ "$2" = venv ]; then
            mkdir -p "$3/bin"
            write_venv_stub "$3/bin/python" venv-python
            write_venv_stub "$3/bin/pip" venv-pip
        fi
    """,
}

PRELUDE = """#!/bin/bash
log() { echo "$*" >> "$FAKE_STATE/calls"; }
install_stub() { cp "$FAKE_STUBS/$1" "$FAKE_BIN/$1"; }
write_venv_stub() {
    cat > "$1" <<EOF
#!/bin/bash
echo "$2 \\$*" >> "$FAKE_STATE/calls"
if [ "\\$1 \\$2" = "main.py --version" ]; then echo "k8s-quest 1.1-beta"; fi
EOF
    chmod +x "$1"
}
"""


class FakeMac:
    """A temporary repo, HOME and PATH that stand in for a learner's Mac."""

    def __init__(self, tmp_path, tools=("brew", "git", "limactl", "kubectl", "python3")):
        self.repo = tmp_path / "k8s-quest"
        self.home = tmp_path / "home"
        self.bin = tmp_path / "bin"
        self.stubs = tmp_path / "stubs"
        self.state = tmp_path / "state"
        self.core = tmp_path / "core"
        for d in (self.repo, self.home, self.bin, self.stubs, self.state, self.core):
            d.mkdir()
        for util in CORE_UTILS:
            os.symlink(shutil.which(util), self.core / util)
        shutil.copy(os.path.join(ROOT, "setup.sh"), self.repo / "setup.sh")
        shutil.copytree(os.path.join(ROOT, "scripts"), self.repo / "scripts")
        shutil.copy(os.path.join(ROOT, "requirements.txt"), self.repo / "requirements.txt")
        for name, body in STUBS.items():
            path = self.stubs / name
            path.write_text(PRELUDE + textwrap.dedent(body))
            path.chmod(path.stat().st_mode | stat.S_IEXEC)
        for name in ("uname", "sleep") + tuple(tools):
            shutil.copy(self.stubs / name, self.bin / name)

    def run(self, *args, answers="", shell="/bin/zsh", **env):
        full_env = {
            "PATH": f"{self.bin}:{self.core}",
            "HOME": str(self.home),
            "SHELL": shell,
            "FAKE_STATE": str(self.state),
            "FAKE_STUBS": str(self.stubs),
            "FAKE_BIN": str(self.bin),
            **env,
        }
        return subprocess.run(
            ["bash", str(self.repo / "setup.sh"), *args],
            cwd=self.repo, env=full_env, input=answers, capture_output=True, text=True, timeout=60,
        )

    def calls(self):
        path = self.state / "calls"
        return path.read_text().splitlines() if path.exists() else []

    def profile(self, name=".zshrc"):
        path = self.home / name
        return path.read_text() if path.exists() else ""


@pytest.fixture
def mac(tmp_path):
    return FakeMac(tmp_path)


def test_one_command_sets_up_a_mac_that_has_every_tool(mac):
    result = mac.run("--yes")

    assert result.returncode == 0, result.stdout + result.stderr
    calls = mac.calls()
    assert "limactl start --name=k0s template:k0s" in calls
    assert (mac.home / ".kube" / "k0s.config").read_text() == "fake: kubeconfig\n"
    assert mac.profile().count(EXPORT_LINE) == 1
    assert "python3 -m venv .venv" in calls
    assert "venv-pip install -r requirements.txt" in calls
    assert "venv-python main.py --version" in calls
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
    assert not (mac.home / ".kube" / "k0s.config").exists()
    assert not (mac.repo / ".venv").exists()
    assert mac.profile().strip() == "alias k=kubectl"


def test_declining_uninstall_changes_nothing(mac):
    assert mac.run("--yes").returncode == 0

    result = mac.run("--uninstall", answers="n\n")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "limactl delete k0s" not in mac.calls()
    assert (mac.home / ".kube" / "k0s.config").exists()
    assert (mac.repo / ".venv").exists()
    assert EXPORT_LINE in mac.profile()


def test_a_successful_setup_ends_with_how_to_start_the_game(mac):
    result = mac.run("--yes")

    assert "source .venv/bin/activate" in result.stdout
    assert "python main.py" in result.stdout.split("==> Checking the game and the cluster")[-1]


def test_uninstall_keeps_a_kubeconfig_line_the_learner_wrote_by_hand(mac):
    (mac.home / ".zshrc").write_text(EXPORT_LINE + "\n")
    assert mac.run("--yes").returncode == 0

    assert mac.run("--uninstall", answers="y\n").returncode == 0

    assert mac.profile() == EXPORT_LINE + "\n"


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
