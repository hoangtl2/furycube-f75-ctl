#!/usr/bin/env bash
set -euo pipefail

rm -f "${HOME}/.local/bin/furycube-f75-gui"
rm -f "${HOME}/.local/bin/furycube-f75-ctl"
rm -f "${HOME}/.local/share/applications/furycube-f75-ctl.desktop"

echo "Đã gỡ symlink khỏi ~/.local/bin và desktop entry khỏi ~/.local/share/applications."
