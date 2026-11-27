#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_DIR="${HOME}/.local/bin"
APP_DIR="${HOME}/.local/share/applications"
UDEV_RULE_DST="/etc/udev/rules.d/99-furycube-f75.rules"

mkdir -p "$BIN_DIR" "$APP_DIR"

ln -sf "$REPO_DIR/furycube-f75-gui" "$BIN_DIR/furycube-f75-gui"
ln -sf "$REPO_DIR/furycube-f75-ctl" "$BIN_DIR/furycube-f75-ctl"
cp "$REPO_DIR/packaging/furycube-f75-ctl.desktop" "$APP_DIR/furycube-f75-ctl.desktop"

echo "Đã cài đặt symlink vào $BIN_DIR và launcher vào $APP_DIR."
case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "Lưu ý: Hãy thêm $BIN_DIR vào PATH để gọi lệnh trực tiếp." ;;
esac

if [ ! -f "$UDEV_RULE_DST" ]; then
  echo ""
  echo "Chưa phát hiện udev rule tại $UDEV_RULE_DST."
  echo "Để dùng không cần root, hãy chạy:"
  echo "  sudo cp \"$REPO_DIR/packaging/99-furycube-f75.rules\" \"$UDEV_RULE_DST\""
  echo "  sudo udevadm control --reload-rules && sudo udevadm trigger"
else
  echo "Đã phát hiện udev rule: $UDEV_RULE_DST"
fi
