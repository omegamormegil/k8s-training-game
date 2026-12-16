"""A stand-in for a learner's machine, for testing ./setup.sh.

A FakeMachine copies the installer into a temporary repo, points HOME at a
temporary folder and puts stub commands first on PATH. The stubs record every
call, so a test can check what the installer did without touching the real
machine. Each OS's tests subclass it with that OS's stubs and tools.
"""
import os
import shutil
import stat
import subprocess
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

EXPORT_LINE = "export KUBECONFIG=$HOME/.kube/k8s-quest.config"
# The line setup wrote before the kubeconfig was renamed, under its marker.
OLD_EXPORT_LINE = "export KUBECONFIG=$HOME/.kube/k0s.config"
PROFILE_MARKER = "# Added by k8s-quest setup"
# Puts ~/.local/bin, where setup links k8s-quest, on PATH.
PATH_LINE = 'export PATH="$HOME/.local/bin:$PATH"'

# The only real commands on the fake machine's PATH, so a test never finds the
# real git, python3, brew or kubectl of the machine running it.
CORE_UTILS = (
    "awk", "bash", "basename", "cat", "chmod", "cmp", "cp", "cut", "dirname", "env", "grep", "id", "ln",
    "mkdir", "mktemp", "mv", "readlink", "rm", "seq", "sh", "sha256sum", "touch", "tr",
)

PRELUDE = """#!/bin/bash
log() { echo "$*" >> "$FAKE_STATE/calls"; }
install_stub() { cp "$FAKE_STUBS/$1" "$FAKE_BIN/$1"; }
install_packages() {
    local package
    for package in "$@"; do
        case "$package" in
            git|curl|python3) install_stub "$package" ;;
            python3-venv) [ -f "$FAKE_STATE/python-not-system" ] || rm -f "$FAKE_STATE/python-no-venv" ;;
        esac
    done
}
write_venv_stub() {
    cat > "$1" <<EOF
#!/bin/bash
echo "$2 \\$*" >> "$FAKE_STATE/calls"
if [ "\\$1 \\$2" = "k8s-quest.py --version" ]; then echo "k8s-quest 1.1-beta"; fi
EOF
    chmod +x "$1"
}
"""

# Stubs every OS shares. State files in $FAKE_STATE change how they behave:
# python-old, python-no-venv, python-not-system and kubectl-fails-left.
COMMON_STUBS = {
    "sleep": """
        log sleep "$@"
    """,
    "git": """
        log git "$@"
        echo "git version 2.50.0"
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
            case "$2" in
                *ensurepip*) [ -f "$FAKE_STATE/python-no-venv" ] && exit 1 ;;
                *) [ -f "$FAKE_STATE/python-old" ] && exit 1 ;;
            esac
            exit 0
        fi
        if [ "$1" = --version ]; then echo "Python 3.12.0"; exit 0; fi
        if [ "$1" = -m ] && [ "$2" = venv ]; then
            mkdir -p "$3/bin"
            write_venv_stub "$3/bin/python" venv-python
            write_venv_stub "$3/bin/pip" venv-pip
        fi
    """,
}


class FakeMachine:
    """A temporary repo, HOME and PATH that stand in for a learner's machine.

    Subclasses set STUBS (every stub the tests may install), TOOLS (the ones on
    PATH by default), SHELL and PROFILE (the startup file setup writes to).
    """

    STUBS = COMMON_STUBS
    TOOLS = ()
    SHELL = "/bin/bash"
    PROFILE = ".bashrc"

    def __init__(self, tmp_path, tools=None):
        self.repo = tmp_path / "k8s-quest"
        self.home = tmp_path / "home"
        self.bin = tmp_path / "bin"
        # Where installers put programs outside the system folders, like
        # /usr/local/bin: on the learner's PATH but not on sudo's.
        self.local_bin = tmp_path / "local-bin"
        self.stubs = tmp_path / "stubs"
        self.state = tmp_path / "state"
        self.core = tmp_path / "core"
        for d in (self.repo, self.home, self.bin, self.local_bin, self.stubs, self.state, self.core):
            d.mkdir()
        for util in CORE_UTILS:
            os.symlink(shutil.which(util), self.core / util)
        shutil.copy(os.path.join(ROOT, "setup.sh"), self.repo / "setup.sh")
        shutil.copytree(os.path.join(ROOT, "scripts"), self.repo / "scripts")
        shutil.copy(os.path.join(ROOT, "requirements.txt"), self.repo / "requirements.txt")
        shutil.copy(os.path.join(ROOT, "k8s-quest.py"), self.repo / "k8s-quest.py")
        for name, body in self.STUBS.items():
            path = self.stubs / name
            path.write_text(PRELUDE + textwrap.dedent(body))
            path.chmod(path.stat().st_mode | stat.S_IEXEC)
        for name in ("uname", "sleep") + tuple(self.TOOLS if tools is None else tools):
            shutil.copy(self.stubs / name, self.bin / name)

    def run(self, *args, answers="", shell=None, script="setup.sh", **env):
        full_env = {
            "PATH": f"{self.local_bin}:{self.bin}:{self.core}",
            "HOME": str(self.home),
            "SHELL": shell or self.SHELL,
            "FAKE_STATE": str(self.state),
            "FAKE_STUBS": str(self.stubs),
            "FAKE_BIN": str(self.bin),
            "FAKE_LOCAL_BIN": str(self.local_bin),
            "FAKE_CORE": str(self.core),
            **env,
        }
        return subprocess.run(
            ["bash", str(self.repo / script), *args],
            cwd=self.repo, env=full_env, input=answers, capture_output=True, text=True, timeout=60,
        )

    def calls(self):
        path = self.state / "calls"
        return path.read_text().splitlines() if path.exists() else []

    def profile(self, name=None):
        path = self.home / (name or self.PROFILE)
        return path.read_text() if path.exists() else ""
