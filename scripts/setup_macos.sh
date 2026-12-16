#!/usr/bin/env bash
# The macOS half of ./setup.sh. Run that instead of this file.
set -eEuo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTANCE_NAME="k0s"
# Present when setup created the VM, so uninstall never deletes a VM the
# learner made themselves.
VM_CREATED_MARKER="$REPO_DIR/.setup-created-vm"

source "$REPO_DIR/scripts/setup_common.sh"

# zsh is the default shell on macOS; bash users get ~/.bash_profile. A line
# already in any of the shell's startup files isn't added again.
case "$(basename "${SHELL:-zsh}")" in
    bash)
        RC_FILE="$HOME/.bash_profile"; LOGIN_FILE="$HOME/.bash_profile"
        STARTUP_FILES=("$HOME/.bash_profile" "$HOME/.bashrc" "$HOME/.profile")
        ;;
    *)
        RC_FILE="$HOME/.zshrc"; LOGIN_FILE="$HOME/.zprofile"
        STARTUP_FILES=("$HOME/.zshenv" "$HOME/.zprofile" "$HOME/.zshrc")
        ;;
esac

vm_exists() {
    command -v limactl >/dev/null 2>&1 &&
        limactl list --format '{{.Name}}' 2>/dev/null | grep -qx "$INSTANCE_NAME"
}

delete_vm() {
    limactl stop "$INSTANCE_NAME" >/dev/null 2>&1 || true
    limactl delete "$INSTANCE_NAME"
}

uninstall() {
    RETRY_COMMAND="./setup.sh --uninstall"
    step "Removing what ./setup.sh set up"
    if [ -f "$VM_CREATED_MARKER" ]; then
        echo "  - the Lima VM '$INSTANCE_NAME' and the practice cluster inside it"
    fi
    echo "  - $KUBECONFIG_FILE"
    echo "  - the KUBECONFIG and PATH lines setup added to your shell profile"
    echo "  - the game's virtual environment, $REPO_DIR/.venv"
    echo "  - the k8s-quest command, $LAUNCHER_LINK"
    if ! ask "Remove them?"; then
        echo "Nothing removed."
        return 0
    fi
    if vm_exists; then
        if [ -f "$VM_CREATED_MARKER" ]; then
            delete_vm
        elif ask "The Lima VM '$INSTANCE_NAME' was there before setup. Delete it too?"; then
            delete_vm
        fi
    fi
    rm -f "$VM_CREATED_MARKER" "$KUBECONFIG_FILE"
    for line in "$EXPORT_LINE" "$OLD_EXPORT_LINE" "$PATH_LINE"; do
        remove_from_profile "$HOME/.zshrc" "$line"
        remove_from_profile "$HOME/.bash_profile" "$line"
    done
    rm -rf "$REPO_DIR/.venv"
    unlink_launcher
    echo ""
    echo "Done. Homebrew and the tools it installed (git, python, lima, kubectl) are"
    echo "still there; remove them with 'brew uninstall' if you don't need them."
    echo "Your progress is kept in ~/.k8s_learning_game/; delete that folder to forget it."
}

# Homebrew lives in /opt/homebrew on Apple silicon and /usr/local on Intel, and
# a fresh install isn't on PATH until the shell profile loads it.
find_brew() {
    command -v brew >/dev/null 2>&1 && return 0
    local brew
    for brew in /opt/homebrew/bin/brew /usr/local/bin/brew; do
        if [ -x "$brew" ]; then
            eval "$("$brew" shellenv)"
            add_to_profile "$LOGIN_FILE" "eval \"\$($brew shellenv)\""
            return 0
        fi
    done
    return 1
}

install_with_brew() {
    local package="$1" why="$2"
    if ask "Install $package with Homebrew ($why)?"; then
        brew install "$package"
    else
        stop "Install it yourself with:  brew install $package"
    fi
}

if [ "$UNINSTALL" = 1 ]; then
    uninstall
    exit 0
fi

step "Checking the prerequisites ($(uname -m) Mac)"
if ! find_brew; then
    if ask "Install Homebrew, the macOS package manager (asks for your password)?"; then
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
        find_brew || stop "Homebrew installed but wasn't found. Open a new terminal."
    else
        stop "Install Homebrew from https://brew.sh first."
    fi
fi
echo "    Homebrew: found"

# /usr/bin/git is a stub until the Xcode Command Line Tools are installed.
git --version >/dev/null 2>&1 || install_with_brew git "to download game updates"
echo "    git: found"

if ! command -v "$PYTHON" >/dev/null 2>&1 || ! python_is_new_enough; then
    install_with_brew python "the game needs Python 3.9 or newer"
    if [ -x "$(brew --prefix)/bin/python3" ]; then
        PYTHON="$(brew --prefix)/bin/python3"
    fi
    python_is_new_enough || stop "Python 3.9 or newer still isn't on PATH. Open a new terminal."
fi
echo "    Python: $("$PYTHON" --version 2>&1)"

command -v limactl >/dev/null 2>&1 || install_with_brew lima "it runs the k0s cluster in a small Linux VM"
echo "    Lima: found"

command -v kubectl >/dev/null 2>&1 || install_with_brew kubectl "the Kubernetes command line"
echo "    kubectl: found"

step "Starting the k0s cluster"
vm_exists || touch "$VM_CREATED_MARKER"
K0S_INSTALL_NO_SUMMARY=1 bash "$REPO_DIR/scripts/install_k0s_macos.sh"

step "Pointing kubectl at the cluster"
remove_from_profile "$RC_FILE" "$OLD_EXPORT_LINE"
add_to_profile "$RC_FILE" "$EXPORT_LINE"
export KUBECONFIG="$KUBECONFIG_FILE"

step "Waiting for the cluster's node to be Ready"
wait_for_ready_node || stop "The cluster isn't Ready after 3 minutes. Check it with:  limactl shell $INSTANCE_NAME -- sudo k0s status"
echo "    The node is Ready."

finish_setup "After a reboot, the game starts the cluster VM for you."
