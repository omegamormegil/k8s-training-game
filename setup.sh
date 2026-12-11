#!/usr/bin/env bash
# One-command setup for k8s-quest: installs what's missing, starts a practice
# k0s cluster, and gets the game ready to play. Safe to re-run.
#
#     ./setup.sh               set everything up (asks before each install)
#     ./setup.sh --yes         same, without asking
#     ./setup.sh --uninstall   undo what setup did
set -euo pipefail

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scripts"

case "$(uname -s)" in
    Darwin)
        exec bash "$SCRIPTS_DIR/setup_macos.sh" "$@"
        ;;
    Linux)
        exec bash "$SCRIPTS_DIR/setup_linux.sh" "$@"
        ;;
    MINGW*|MSYS*|CYGWIN*)
        echo "On Windows the game runs in Ubuntu under WSL. Set it up from PowerShell with:"
        echo '    powershell -ExecutionPolicy Bypass -File .\setup.ps1'
        exit 1
        ;;
    *)
        echo "This installer doesn't support $(uname -s) yet."
        echo "Follow the manual steps under Installation in README.md instead."
        exit 1
        ;;
esac
