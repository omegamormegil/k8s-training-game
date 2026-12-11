#!/usr/bin/env bash
# The WSL half of setup.ps1, which runs it inside Ubuntu from the Windows
# checkout (/mnt/c/...). Run setup.ps1 instead of this file.
#
# It copies the game into the Linux home folder, which is faster than
# /mnt/c and keeps .venv Linux-native, then runs ./setup.sh there.
set -eEuo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CLONE_DIR="$HOME/k8s-quest"
PUBLISHED_URL="https://github.com/omegamormegil/k8s-training-game.git"

source "$REPO_DIR/scripts/setup_common.sh"
RETRY_COMMAND="'powershell -ExecutionPolicy Bypass -File .\\setup.ps1' in PowerShell"

# Where git pull in the clone fetches from: the Windows checkout's origin, so a
# fork stays a fork, unless it's an SSH address, which a fresh Ubuntu has no
# keys for.
pull_url() {
    local url
    url="$(git -C "$REPO_DIR" -c safe.directory='*' remote get-url origin 2>/dev/null)" || url=""
    case "$url" in
        https://*) echo "$url" ;;
        *) echo "$PUBLISHED_URL" ;;
    esac
}

# Clones the Windows checkout, so Ubuntu gets the same version the learner
# downloaded, branch included. A ZIP download has no git history, so that
# clones the published repo instead. Files on /mnt/c can belong to another
# user as far as git is concerned, hence safe.directory.
clone_game() {
    if [ -d "$REPO_DIR/.git" ]; then
        git -c safe.directory='*' clone "$REPO_DIR" "$CLONE_DIR"
        git -C "$CLONE_DIR" remote set-url origin "$(pull_url)"
    else
        git clone "$PUBLISHED_URL" "$CLONE_DIR"
    fi
}

# setup.ps1 restarts Ubuntu when this script exits with it (EX_TEMPFAIL, which
# no step of ./setup.sh exits with).
RESTART_NEEDED=75
WSL_CONF="${WSL_CONF:-/etc/wsl.conf}"

systemd_running() {
    [ "$(ps -p 1 -o comm= 2>/dev/null)" = systemd ]
}

# wsl.conf, or nothing if there isn't one yet.
read_wsl_conf() {
    if [ -f "$WSL_CONF" ]; then cat "$WSL_CONF"; fi
}

systemd_configured() {
    read_wsl_conf | awk '
        /^[ \t]*\[/ { in_boot = /^[ \t]*\[boot\]/ }
        in_boot && /^[ \t]*systemd[ \t]*=[ \t]*true[ \t]*$/ { found = 1 }
        END { exit !found }'
}

# wsl.conf with systemd=true in its [boot] section, keeping everything else.
wsl_conf_with_systemd() {
    read_wsl_conf | awk '
        /^[ \t]*\[/ {
            if (in_boot && !done) { print "systemd=true"; done = 1 }
            in_boot = /^[ \t]*\[boot\]/
        }
        in_boot && /^[ \t]*systemd[ \t]*=/ {
            if (!done) { print "systemd=true"; done = 1 }
            next
        }
        { print }
        END {
            if (done) exit
            if (!in_boot) {
                if (NR > 0) print ""
                print "[boot]"
            }
            print "systemd=true"
        }'
}

# WSL sets WSL_DISTRO_NAME in every distro. WSL1's stand-in for a kernel
# ("...-Microsoft") has no systemd, so k0s can't run there; WSL2 runs a real
# one ("...-microsoft-standard-WSL2", or the learner's own).
if [ -z "${WSL_DISTRO_NAME:-}" ]; then
    echo "This is for Ubuntu inside WSL on Windows. On Linux, run ./setup.sh instead."
    exit 1
fi
case "$(uname -r)" in
    *-Microsoft)
        stop "This Ubuntu runs on WSL1, which can't run k0s. Convert it to WSL2 in PowerShell:
    wsl --set-version $WSL_DISTRO_NAME 2"
        ;;
esac

forward=()
[ "$ASSUME_YES" = 1 ] && forward+=(--yes)

if [ "$UNINSTALL" = 1 ]; then
    RETRY_COMMAND="'powershell -ExecutionPolicy Bypass -File .\\setup.ps1 -Uninstall' in PowerShell"
    step "Undoing the setup inside Ubuntu"
    if [ ! -f "$CLONE_DIR/setup.sh" ]; then
        echo "There's no $CLONE_DIR, so nothing to undo inside Ubuntu."
        exit 0
    fi
    (cd "$CLONE_DIR" && bash ./setup.sh --uninstall ${forward[@]+"${forward[@]}"})
    echo "The game's folder, $CLONE_DIR, is still there; delete it with 'rm -rf $CLONE_DIR'"
    echo "if you don't need it. systemd stays on in $WSL_CONF."
    exit 0
fi

# k0s runs as a systemd service, and WSL starts systemd only when wsl.conf
# asks it to, which takes a restart of Ubuntu.
step "Checking that systemd is on"
if systemd_running; then
    echo "    systemd: running"
else
    if ! systemd_configured; then
        if ! ask "Turn on systemd in $WSL_CONF, which k0s needs (uses sudo)?"; then
            stop "Add these lines to $WSL_CONF yourself:
    [boot]
    systemd=true"
        fi
        tmp="$(mktemp)"
        wsl_conf_with_systemd > "$tmp"
        sudo cp "$tmp" "$WSL_CONF"
        rm -f "$tmp"
        echo "    Turned on systemd in $WSL_CONF."
    fi
    echo "    Ubuntu needs a restart to start systemd."
    exit "$RESTART_NEEDED"
fi

step "Copying the game into Ubuntu"
if [ -d "$CLONE_DIR/.git" ] && [ -f "$CLONE_DIR/setup.sh" ]; then
    echo "    Reusing $CLONE_DIR (run 'git pull' there to update it)"
elif [ -e "$CLONE_DIR" ]; then
    stop "$CLONE_DIR is there but isn't the game. Move it aside, or rename it."
else
    command -v git >/dev/null 2>&1 ||
        stop "Copying the game needs git. Install it in Ubuntu with:  sudo apt-get install -y git"
    clone_game
fi

cd "$CLONE_DIR"
exec bash ./setup.sh ${forward[@]+"${forward[@]}"}
