#!/usr/bin/env bash
# The macOS half of ./setup.sh. Run that instead of this file.
set -eEuo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTANCE_NAME="k0s"
# Present when setup created the VM, so uninstall never deletes a VM the
# learner made themselves.
VM_CREATED_MARKER="$REPO_DIR/.setup-created-vm"
KUBECONFIG_FILE="$HOME/.kube/k0s.config"
EXPORT_LINE='export KUBECONFIG=$HOME/.kube/k0s.config'
PYTHON=python3

ASSUME_YES=0
UNINSTALL=0
for arg in "$@"; do
    case "$arg" in
        -y|--yes) ASSUME_YES=1 ;;
        --uninstall) UNINSTALL=1 ;;
        *) echo "Unknown option: $arg (see the top of setup.sh)"; exit 2 ;;
    esac
done

CURRENT_STEP="starting"
RETRY_COMMAND="./setup.sh"
step() {
    CURRENT_STEP="$(echo "${1:0:1}" | tr '[:upper:]' '[:lower:]')${1:1}"
    echo ""
    echo "==> $1"
}
retry_hint() { echo "Then run $RETRY_COMMAND again; it skips whatever is already done."; }
trap 'echo ""; echo "Setup stopped while $CURRENT_STEP (see the error above). Fix that."; retry_hint' ERR

ask() {
    if [ "$ASSUME_YES" = 1 ]; then
        echo "$1 [y/N] y"
        return 0
    fi
    local answer=""
    printf '%s [y/N] ' "$1"
    read -r answer || true
    [[ "$answer" =~ ^[Yy] ]]
}

stop() {
    echo ""
    echo "Setup stopped. $1"
    retry_hint
    exit 1
}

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

PROFILE_MARKER="# Added by k8s-quest setup"

add_to_profile() {
    local profile="$1" line="$2" file
    for file in "${STARTUP_FILES[@]}"; do
        if [ -f "$file" ] && grep -qxF "$line" "$file"; then
            echo "    Already in $file: $line"
            return 0
        fi
    done
    printf '\n%s\n%s\n' "$PROFILE_MARKER" "$line" >> "$profile"
    echo "    Added to $profile: $line"
}

# Removes the line only where setup wrote it, under its marker comment, so a
# line the learner added by hand stays. Writes back in place, which keeps a
# symlinked profile a symlink.
remove_from_profile() {
    local profile="$1" line="$2" current held=0
    [ -f "$profile" ] && grep -qxF "$PROFILE_MARKER" "$profile" || return 0
    local tmp="$profile.k8s-quest-tmp"
    while IFS= read -r current || [ -n "$current" ]; do
        if [ "$held" = 1 ]; then
            held=0
            [ "$current" = "$line" ] && continue
            printf '%s\n' "$PROFILE_MARKER"
        fi
        if [ "$current" = "$PROFILE_MARKER" ]; then
            held=1
        else
            printf '%s\n' "$current"
        fi
    done < "$profile" > "$tmp"
    [ "$held" = 1 ] && printf '%s\n' "$PROFILE_MARKER" >> "$tmp"
    if ! cmp -s "$tmp" "$profile"; then
        cat "$tmp" > "$profile"
        echo "    Removed from $profile: $line"
    fi
    rm -f "$tmp"
}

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
    echo "  - the KUBECONFIG line setup added to your shell profile"
    echo "  - the game's virtual environment, $REPO_DIR/.venv"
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
    remove_from_profile "$HOME/.zshrc" "$EXPORT_LINE"
    remove_from_profile "$HOME/.bash_profile" "$EXPORT_LINE"
    rm -rf "$REPO_DIR/.venv"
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

# A new VM's API server and node take a minute or two to come up.
wait_for_ready_node() {
    local attempt
    for attempt in $(seq 1 60); do
        kubectl get nodes 2>/dev/null | grep -qw Ready && return 0
        sleep 3
    done
    return 1
}

python_is_new_enough() {
    "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1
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
add_to_profile "$RC_FILE" "$EXPORT_LINE"
export KUBECONFIG="$KUBECONFIG_FILE"

step "Waiting for the cluster's node to be Ready"
wait_for_ready_node || stop "The cluster isn't Ready after 3 minutes. Check it with:  limactl shell $INSTANCE_NAME -- sudo k0s status"
echo "    The node is Ready."

step "Installing the game's Python dependencies"
cd "$REPO_DIR"
if [ -x .venv/bin/python ]; then
    echo "    Reusing the virtual environment in .venv"
else
    "$PYTHON" -m venv .venv
fi
.venv/bin/pip install -r requirements.txt

step "Checking the game and the cluster"
.venv/bin/python main.py --version
kubectl get nodes

echo ""
echo "============================================================"
echo " k8s-quest is ready. Open a new terminal (so KUBECONFIG is"
echo " set), then start the game:"
echo ""
echo "     cd $REPO_DIR"
echo "     source .venv/bin/activate"
echo "     python main.py"
echo ""
echo " After a reboot, start the cluster first: limactl start $INSTANCE_NAME"
echo "============================================================"
