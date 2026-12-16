#!/usr/bin/env bash
# The Linux half of ./setup.sh. Run that instead of this file.
set -eEuo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Present when setup installed the k0s cluster, so uninstall never resets a
# cluster the learner set up themselves.
CLUSTER_CREATED_MARKER="$REPO_DIR/.setup-created-cluster"

source "$REPO_DIR/scripts/setup_common.sh"

case "$(basename "${SHELL:-bash}")" in
    zsh)
        RC_FILE="$HOME/.zshrc"
        STARTUP_FILES=("$HOME/.zshenv" "$HOME/.zprofile" "$HOME/.zshrc")
        ;;
    *)
        RC_FILE="$HOME/.bashrc"
        STARTUP_FILES=("$HOME/.bashrc" "$HOME/.bash_profile" "$HOME/.profile")
        ;;
esac

SUDO=sudo
[ "$(id -u)" = 0 ] && SUDO=""

distro_name() {
    if [ -r /etc/os-release ]; then
        (. /etc/os-release && echo "${PRETTY_NAME:-Linux}")
    else
        echo Linux
    fi
}

check_sudo() {
    [ -z "$SUDO" ] || command -v sudo >/dev/null 2>&1 ||
        stop "Setup needs sudo to install system packages. Install sudo, or run ./setup.sh as root."
}

# apt on Debian and Ubuntu, dnf on Fedora and RHEL. Debian splits venv and
# pip out of python3; Fedora ships venv with it.
if command -v apt-get >/dev/null 2>&1; then
    PACKAGE_MANAGER=apt-get
    PYTHON_PACKAGES=(python3 python3-venv python3-pip)
elif command -v dnf >/dev/null 2>&1; then
    PACKAGE_MANAGER=dnf
    PYTHON_PACKAGES=(python3 python3-pip)
else
    PACKAGE_MANAGER=""
    PYTHON_PACKAGES=(python3)
fi

install_packages() {
    local packages="$*"
    [ -n "$PACKAGE_MANAGER" ] ||
        stop "This installer supports apt (Debian, Ubuntu) and dnf (Fedora, RHEL). Install $packages yourself."
    if ! ask "Install $packages with $PACKAGE_MANAGER (uses sudo)?"; then
        stop "Install them yourself with:  sudo $PACKAGE_MANAGER install $packages"
    fi
    check_sudo
    [ "$PACKAGE_MANAGER" = apt-get ] && $SUDO apt-get update
    $SUDO "$PACKAGE_MANAGER" install -y "$@"
}

python_has_venv() {
    "$PYTHON" -c 'import ensurepip, venv' >/dev/null 2>&1
}

kubectl_arch() {
    case "$(uname -m)" in
        x86_64|amd64) echo amd64 ;;
        aarch64|arm64) echo arm64 ;;
        *) return 1 ;;
    esac
}

# The official binary from dl.k8s.io, checked against its published SHA-256.
install_kubectl() {
    local arch version url tmp
    arch="$(kubectl_arch)" ||
        stop "kubectl isn't published for $(uname -m) here. Install it yourself: https://kubernetes.io/docs/tasks/tools/"
    if ! ask "Download kubectl, the Kubernetes command line, for $arch into /usr/local/bin (uses sudo)?"; then
        stop "Install kubectl yourself: https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/"
    fi
    check_sudo
    version="$(curl -fsSL https://dl.k8s.io/release/stable.txt)"
    url="https://dl.k8s.io/release/$version/bin/linux/$arch/kubectl"
    tmp="$(mktemp -d)"
    curl -fsSL -o "$tmp/kubectl" "$url"
    curl -fsSL -o "$tmp/kubectl.sha256" "$url.sha256"
    if [ "$(sha256sum < "$tmp/kubectl" | cut -d' ' -f1)" != "$(cat "$tmp/kubectl.sha256")" ]; then
        rm -rf "$tmp"
        stop "The kubectl download didn't match its checksum."
    fi
    $SUDO install -o root -g root -m 0755 "$tmp/kubectl" /usr/local/bin/kubectl
    rm -rf "$tmp"
}

k0s_installed() {
    command -v k0s >/dev/null 2>&1 && systemctl cat k0scontroller.service >/dev/null 2>&1
}

# k0s recommends a reboot after a reset, to clear its network setup. sudo gets
# k0s's full path, as /usr/local/bin isn't on its PATH on Fedora and RHEL.
reset_cluster() {
    local k0s
    k0s="$(command -v k0s)"
    check_sudo
    $SUDO "$k0s" stop || true
    $SUDO "$k0s" reset
    echo "    Reset the k0s cluster. Reboot when you can to finish cleaning up."
}

uninstall() {
    RETRY_COMMAND="./setup.sh --uninstall"
    step "Removing what ./setup.sh set up"
    if [ -f "$CLUSTER_CREATED_MARKER" ]; then
        echo "  - the k0s practice cluster (asks for sudo)"
    fi
    echo "  - $KUBECONFIG_FILE"
    echo "  - the KUBECONFIG and PATH lines setup added to your shell profile"
    echo "  - the game's virtual environment, $REPO_DIR/.venv"
    echo "  - the k8s-quest command, $LAUNCHER_LINK"
    if ! ask "Remove them?"; then
        echo "Nothing removed."
        return 0
    fi
    if k0s_installed; then
        if [ -f "$CLUSTER_CREATED_MARKER" ]; then
            reset_cluster
        elif ask "The k0s cluster was there before setup. Reset it too?"; then
            reset_cluster
        fi
    fi
    rm -f "$CLUSTER_CREATED_MARKER" "$KUBECONFIG_FILE"
    for line in "$EXPORT_LINE" "$OLD_EXPORT_LINE" "$PATH_LINE"; do
        remove_from_profile "$HOME/.bashrc" "$line"
        remove_from_profile "$HOME/.zshrc" "$line"
    done
    rm -rf "$REPO_DIR/.venv"
    unlink_launcher
    echo ""
    echo "Done. The k0s and kubectl programs and the packages setup installed are"
    echo "still there; remove them with 'sudo rm /usr/local/bin/k0s /usr/local/bin/kubectl'"
    echo "and your package manager if you don't need them."
    echo "Your progress is kept in ~/.k8s_learning_game/; delete that folder to forget it."
}

if [ "$UNINSTALL" = 1 ]; then
    uninstall
    exit 0
fi

step "Checking the prerequisites ($(distro_name), $(uname -m))"
missing=()
command -v git >/dev/null 2>&1 || missing+=(git)
command -v curl >/dev/null 2>&1 || missing+=(curl)
if ! command -v "$PYTHON" >/dev/null 2>&1 || ! python_has_venv; then
    missing+=("${PYTHON_PACKAGES[@]}")
fi
[ ${#missing[@]} = 0 ] || install_packages "${missing[@]}"
# The packages go into the system Python, which isn't the python3 on PATH when
# pyenv or conda put theirs first.
python_has_venv || stop "The python3 on your PATH, $(command -v "$PYTHON"), can't create a virtual
environment even after installing the system packages. If it comes from pyenv or conda,
install a Python 3.9+ there that includes venv, or put /usr/bin first on PATH while you run setup."
echo "    git: found"
echo "    curl: found"
python_is_new_enough ||
    stop "The game needs Python 3.9 or newer; this machine has $("$PYTHON" --version 2>&1). Install a newer python3."
echo "    Python: $("$PYTHON" --version 2>&1)"

command -v kubectl >/dev/null 2>&1 || install_kubectl
echo "    kubectl: found"

step "Starting the k0s cluster"
if ! k0s_installed; then
    if ! ask "Install k0s and run a single-node practice cluster on this machine (uses sudo)?"; then
        stop "To set the cluster up yourself, run:  ./scripts/install_k0s.sh"
    fi
    check_sudo
    touch "$CLUSTER_CREATED_MARKER"
else
    echo "    Reusing the k0s cluster already installed (sudo reads its kubeconfig)."
fi
K0S_INSTALL_NO_SUMMARY=1 bash "$REPO_DIR/scripts/install_k0s.sh"

step "Pointing kubectl at the cluster"
remove_from_profile "$RC_FILE" "$OLD_EXPORT_LINE"
add_to_profile "$RC_FILE" "$EXPORT_LINE"
export KUBECONFIG="$KUBECONFIG_FILE"

step "Waiting for the cluster's node to be Ready"
wait_for_ready_node || stop "The cluster isn't Ready after 3 minutes. Check it with:  sudo k0s status"
echo "    The node is Ready."

finish_setup "k0s starts by itself after a reboot."
