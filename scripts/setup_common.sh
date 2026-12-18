# What ./setup.sh does the same way on every OS. The per-OS installers source
# this after setting `set -eEuo pipefail` and REPO_DIR, then set STARTUP_FILES
# (the shell's startup files) before calling add_to_profile.

KUBECONFIG_FILE="$HOME/.kube/k8s-quest.config"
EXPORT_LINE='export KUBECONFIG=$HOME/.kube/k8s-quest.config'
# What setup wrote before 1.3, when the game's kubeconfig was k0s.config.
OLD_EXPORT_LINE='export KUBECONFIG=$HOME/.kube/k0s.config'
PROFILE_MARKER="# Added by k8s-quest setup"
# The k8s-quest command: a link to this checkout's launcher, in a folder
# setup puts on PATH.
LOCAL_BIN="$HOME/.local/bin"
LAUNCHER="$REPO_DIR/k8s-quest.py"
LAUNCHER_LINK="$LOCAL_BIN/k8s-quest"
PATH_LINE='export PATH="$HOME/.local/bin:$PATH"'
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

# A line already in any of the shell's startup files isn't added again.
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

# The launcher finds the checkout's venv itself, so the link works from any
# folder. A link to another checkout is replaced; anything else is left.
link_launcher() {
    if [ -e "$LAUNCHER_LINK" ] && [ ! -L "$LAUNCHER_LINK" ]; then
        stop "$LAUNCHER_LINK is there but isn't setup's link to the game. Move it aside."
    fi
    chmod +x "$LAUNCHER"
    mkdir -p "$LOCAL_BIN"
    ln -sfn "$LAUNCHER" "$LAUNCHER_LINK"
    echo "    Linked $LAUNCHER_LINK to $LAUNCHER"
    case ":$PATH:" in
        *":$LOCAL_BIN:"*) echo "    $LOCAL_BIN is already on PATH" ;;
        *) add_to_profile "$RC_FILE" "$PATH_LINE" ;;
    esac
}

# Only a link to this checkout: another checkout's setup made any other.
unlink_launcher() {
    if [ -L "$LAUNCHER_LINK" ] && [ "$(readlink "$LAUNCHER_LINK")" = "$LAUNCHER" ]; then
        rm -f "$LAUNCHER_LINK"
        echo "    Removed $LAUNCHER_LINK"
    fi
}

# A new cluster's API server and node take a minute or two to come up.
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

# The venv, the requirements and the closing checks. $1 is the banner's last
# line: how to bring the cluster back after a reboot.
finish_setup() {
    step "Installing the game's Python dependencies"
    cd "$REPO_DIR"
    if [ -x .venv/bin/python ] && [ -x .venv/bin/pip ]; then
        echo "    Reusing the virtual environment in .venv"
    else
        # A venv made without pip (Debian before python3-venv) is no use.
        rm -rf .venv
        "$PYTHON" -m venv .venv
    fi
    .venv/bin/pip install -r requirements.txt

    step "Putting the k8s-quest command on your PATH"
    link_launcher

    step "Checking the game and the cluster"
    .venv/bin/python k8s-quest.py --version
    kubectl get nodes

    echo ""
    echo "============================================================"
    echo " k8s-quest is ready. Open a new terminal (so KUBECONFIG and"
    echo " PATH are set), then start the game from any folder:"
    echo ""
    echo "     k8s-quest"
    echo ""
    echo " or, from $REPO_DIR:  ./k8s-quest.py"
    echo ""
    echo " Keep the game open, and type your kubectl commands in"
    echo " another terminal; then come back to the game and press c"
    echo " to check your work. In a terminal opened before setup,"
    echo " run this first:"
    echo ""
    echo "     $EXPORT_LINE"
    echo ""
    echo " $1"
    echo "============================================================"
}
