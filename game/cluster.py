"""Talks to the live k0s cluster via kubectl.

Every check in the game ultimately goes through this module, so it's kept
small and dependency-free (stdlib only) to minimize things that can go wrong
between the learner's terminal and the cluster.
"""
import json
import os
import subprocess
from typing import Any, List, Optional

# The kubeconfig setup writes for the game's practice cluster, and the name
# it had before 1.3, which older installs still use.
GAME_KUBECONFIG = "~/.kube/k8s-quest.config"
OLD_GAME_KUBECONFIG = "~/.kube/k0s.config"


def find_kubeconfig(given: Optional[str] = None) -> str:
    """The kubeconfig the game plays against: the one given with --kubeconfig,
    else the game's own. An exported KUBECONFIG is deliberately ignored, so
    pointing kubectl at another cluster never points the game at it too.
    Before setup has written one, that's the game's path all the same, so the
    game says it's missing instead of kubectl falling back to KUBECONFIG."""
    if given:
        return os.path.expanduser(given)
    for path in (GAME_KUBECONFIG, OLD_GAME_KUBECONFIG):
        path = os.path.expanduser(path)
        if os.path.exists(path):
            return path
    return os.path.expanduser(GAME_KUBECONFIG)


def export_kubeconfig_line(kubeconfig: Optional[str]) -> str:
    """The line that points kubectl in a terminal at this kubeconfig (the
    game's own if None), written with $HOME so it reads the same for anyone."""
    path = kubeconfig or os.path.expanduser(GAME_KUBECONFIG)
    home = os.path.expanduser("~")
    if path.startswith(home + os.sep):
        path = "$HOME" + path[len(home):]
    return f"export KUBECONFIG={path}"


class ClusterClient:
    def __init__(self, kubeconfig: Optional[str] = None, kubectl_bin: str = "kubectl", timeout: int = 20,
                 setup_timeout: int = 180):
        self.kubeconfig = kubeconfig
        self.kubectl_bin = kubectl_bin
        self.timeout = timeout  # for each check's kubectl call or command
        # setup/cleanup commands may wait for a Pod to pull its image and
        # become Ready, so each gets far longer than a check's kubectl call
        self.setup_timeout = setup_timeout

    def _base_cmd(self):
        cmd = [self.kubectl_bin]
        if self.kubeconfig:
            cmd += ["--kubeconfig", self.kubeconfig]
        return cmd

    # ---- raw execution -------------------------------------------------

    def run_raw(self, command: str, timeout: Optional[int] = None) -> str:
        """Run an arbitrary shell command (e.g. a full 'kubectl ...' invocation
        or 'k0s ...') and return combined stdout+stderr. Used both for
        'command_output_contains' checks and for the in-game shell helper.

        The command runs with KUBECONFIG set to this client's kubeconfig, so it
        targets the same cluster as the structured calls. Without one, the
        learner's environment (and any exported KUBECONFIG) is used as is.
        """
        try:
            result = self._shell(command, timeout or self.timeout)
            return (result.stdout or "") + (result.stderr or "")
        except subprocess.TimeoutExpired:
            return "ERROR: command timed out"
        except Exception as e:  # noqa: BLE001
            return f"ERROR: {e}"

    def _shell(self, command: str, timeout: int) -> subprocess.CompletedProcess:
        env = None
        if self.kubeconfig:
            env = dict(os.environ, KUBECONFIG=self.kubeconfig)
        return subprocess.run(command, shell=True, capture_output=True, text=True, timeout=timeout, env=env)

    # ---- structured access ----------------------------------------------

    def get_resource(self, kind: str, name: str, namespace: Optional[str] = None) -> Optional[dict]:
        """Return the JSON representation of a resource, or None if it doesn't exist."""
        cmd = self._base_cmd() + ["get", kind, name, "-o", "json"]
        if namespace:
            cmd += ["-n", namespace]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)
        except subprocess.TimeoutExpired:
            return None
        if result.returncode != 0:
            return None
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError:
            return None

    def list_resources(self, kind: str, namespace: Optional[str] = None, label_selector: Optional[str] = None):
        cmd = self._base_cmd() + ["get", kind, "-o", "json"]
        if namespace:
            cmd += ["-n", namespace]
        else:
            cmd += ["--all-namespaces"]
        if label_selector:
            cmd += ["-l", label_selector]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)
        except subprocess.TimeoutExpired:
            return []
        if result.returncode != 0:
            return []
        try:
            data = json.loads(result.stdout)
            return data.get("items", [])
        except json.JSONDecodeError:
            return []

    @staticmethod
    def jsonpath(obj: dict, path: str) -> Any:
        """Minimal accessor supporting kubectl-style '{.a.b[0].c}' syntax.
        Not a full JSONPath implementation, but covers everything the
        bundled checks need (dotted field access + single-level list index).
        """
        if obj is None:
            return None
        path = path.strip()
        if path.startswith("{") and path.endswith("}"):
            path = path[1:-1]
        path = path.lstrip(".")

        tokens = []
        token = ""
        i = 0
        while i < len(path):
            ch = path[i]
            if ch == ".":
                if token:
                    tokens.append(token)
                    token = ""
                i += 1
            elif ch == "[":
                if token:
                    tokens.append(token)
                    token = ""
                j = path.index("]", i)
                idx_str = path[i + 1 : j]
                tokens.append(int(idx_str))
                i = j + 1
            else:
                token += ch
                i += 1
        if token:
            tokens.append(token)

        current: Any = obj
        for t in tokens:
            if current is None:
                return None
            if isinstance(t, int):
                if isinstance(current, list) and -len(current) <= t < len(current):
                    current = current[t]
                else:
                    return None
            else:
                if isinstance(current, dict) and t in current:
                    current = current[t]
                else:
                    return None
        return current

    # ---- connectivity -----------------------------------------------------

    def check_connection(self) -> bool:
        cmd = self._base_cmd() + ["get", "--raw", "/healthz"]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            return result.returncode == 0
        except Exception:  # noqa: BLE001
            return False

    def server(self) -> str:
        """The address of the API server this client's kubeconfig points at,
        or "" if there isn't one."""
        cmd = self._base_cmd() + ["config", "view", "--minify", "-o", "jsonpath={.clusters[0].cluster.server}"]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:  # noqa: BLE001
            pass
        return ""

    def current_context(self) -> str:
        cmd = self._base_cmd() + ["config", "current-context"]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:  # noqa: BLE001
            pass
        return "unknown"

    def ensure_namespace(self, namespace: str) -> None:
        cmd = self._base_cmd() + ["create", "namespace", namespace]
        subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)

    def get_nodes_summary(self) -> str:
        """Plain-text 'kubectl get nodes' output, using the resolved kubeconfig.
        Used both for the in-game 'cluster status' view and for diagnostics."""
        cmd = self._base_cmd() + ["get", "nodes", "--no-headers"]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)
            return (result.stdout or "") + (result.stderr or "")
        except subprocess.TimeoutExpired:
            return "ERROR: command timed out"
        except Exception as e:  # noqa: BLE001
            return f"ERROR: {e}"

    def run_commands(self, commands) -> List[str]:
        """Run a list of setup/cleanup shell commands, carrying on past individual
        failures (e.g. 'delete if exists' patterns) so partial state never blocks
        the learner. Each command may run for up to setup_timeout seconds.

        Normal output is discarded. Returns what went wrong, for the game to
        warn about: every line a command wrote to stderr, or, for one that
        failed or timed out without saying why, a line naming it.
        """
        problems = []
        for cmd in commands or []:
            lines = cmd.strip().splitlines()
            if not lines:
                continue  # a blank command has nothing to run
            label = lines[0] + (" …" if len(lines) > 1 else "")
            try:
                result = self._shell(cmd, self.setup_timeout)
            except subprocess.TimeoutExpired:
                problems.append(f"'{label}' timed out after {self.setup_timeout}s")
                continue
            except Exception as e:  # noqa: BLE001
                problems.append(f"'{label}' couldn't run: {e}")
                continue
            stderr = [line.strip() for line in (result.stderr or "").splitlines() if line.strip()]
            if stderr:
                problems.extend(stderr)
            elif result.returncode != 0:
                problems.append(f"'{label}' exited with status {result.returncode}")
        return problems
