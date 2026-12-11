# What ./setup.sh does the same way on every OS. The per-OS installers source
# this after setting `set -eEuo pipefail` and REPO_DIR, then set STARTUP_FILES
# (the shell's startup files) before calling add_to_profile.

KUBECONFIG_FILE="$HOME/.kube/k8s-quest.config"
EXPORT_LINE='export KUBECONFIG=$HOME/.kube/k8s-quest.config'
# What setup wrote before 1.3, when the game's kubeconfig was k0s.config.
OLD_EXPORT_LINE='export KUBECONFIG=$HOME/.kube/k0s.config'
PROFILE_MARKER="# Added by k8s-quest setup"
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

    step "Checking the game and the cluster"
    .venv/bin/python k8s-quest.py --version
    kubectl get nodes

    echo ""
    echo "============================================================"
    echo " k8s-quest is ready. Open a new terminal (so KUBECONFIG is"
    echo " set), then start the game:"
    echo ""
    echo "     cd $REPO_DIR"
    echo "     source .venv/bin/activate"
    echo "     python k8s-quest.py"
    echo ""
    echo " $1"
    echo "============================================================"
}
