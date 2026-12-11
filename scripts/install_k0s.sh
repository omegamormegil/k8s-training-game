#!/usr/bin/env bash
# Installs and starts a single-node k0s cluster (controller+worker combined),
# suitable for running the k8s-quest learning game against. Safe to re-run:
# it reuses an existing k0s install and starts it if it's stopped.
#
# Tested on Ubuntu/Debian-family Linux, and used by ./setup.sh on Fedora/RHEL
# too. Run as a regular user with sudo, or as root.
#
# k0s has no native macOS build, so on Darwin this delegates to
# install_k0s_macos.sh, which runs k0s inside a lightweight Lima Linux VM.
set -euo pipefail

if [ "$(uname -s)" = "Darwin" ]; then
    echo "Detected macOS — k0s doesn't ship a native macOS binary."
    echo "Running it inside a lightweight Linux VM via Lima instead..."
    echo ""
    exec "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/install_k0s_macos.sh"
fi

SUDO=sudo
[ "$(id -u)" = 0 ] && SUDO=""

if command -v k0s >/dev/null 2>&1; then
    echo "==> k0s is already installed."
else
    echo "==> Downloading and installing k0s..."
    curl -sSLf https://get.k0s.sh | $SUDO sh
fi
# sudo's secure_path on Fedora and RHEL leaves out /usr/local/bin, where k0s
# lives, so sudo gets its full path.
K0S="$(command -v k0s || echo /usr/local/bin/k0s)"

if systemctl cat k0scontroller.service >/dev/null 2>&1; then
    echo "==> k0s is already installed as a single-node controller+worker."
else
    echo "==> Installing k0s as a single-node controller+worker..."
    $SUDO "$K0S" install controller --single
fi

if $SUDO "$K0S" status >/dev/null 2>&1; then
    echo "==> k0s is running."
else
    echo "==> Starting k0s..."
    $SUDO "$K0S" start
fi

echo "==> Waiting for the API server to become ready..."
for i in $(seq 1 30); do
    if $SUDO "$K0S" kubectl get --raw='/readyz' >/dev/null 2>&1; then
        echo "    API server is ready."
        break
    fi
    sleep 2
done

echo "==> Writing kubeconfig to ~/.kube/k8s-quest.config..."
mkdir -p "$HOME/.kube"
$SUDO "$K0S" kubeconfig admin > "$HOME/.kube/k8s-quest.config"
chmod 600 "$HOME/.kube/k8s-quest.config"

# ./setup.sh points kubectl at the cluster itself, so it skips this summary.
if [ -n "${K0S_INSTALL_NO_SUMMARY:-}" ]; then
    exit 0
fi

echo ""
echo "============================================================"
echo " k0s is installed and running."
echo ""
echo " To use kubectl (and the learning game) against it, export:"
echo ""
echo "     export KUBECONFIG=\$HOME/.kube/k8s-quest.config"
echo ""
echo " Add that line to your ~/.bashrc or ~/.zshrc to make it permanent."
echo ""
echo " Then verify with:"
echo "     kubectl get nodes"
echo "============================================================"
