"""Battery and power status inspection via Linux sysfs, UPower/BlueZ, and USB mode info."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .hid_transport import HidDeviceInfo

_IGNORE_SYSFS_PREFIXES = ("AC", "BAT", "ucsi-", "ACAD", "ADP")
_KB_HINTS = ("furycube", "by tech", "258a", "f75", "keyboard", "hid-")


@dataclass(frozen=True)
class PowerStatus:
    source: str
    percent: int | None
    charging: bool | None
    connection_mode: str
    note: str

    def to_waybar_json(self) -> dict[str, str]:
        if self.percent is not None:
            icon = "⚡" if self.charging else "🔋"
            css_class = "charging" if self.charging else ("low" if self.percent <= 20 else "ok")
            return {
                "text": f"{icon} F75 {self.percent}%",
                "tooltip": f"Furycube F75 Ultra ({self.connection_mode})\nPin: {self.percent}%\n{self.note}",
                "class": css_class,
            }
        if "Ngắt kết nối" in self.connection_mode:
            return {
                "text": "⌨ F75 offline",
                "tooltip": self.note,
                "class": "disconnected",
            }
        return {
            "text": "⌨ F75 USB",
            "tooltip": f"Furycube F75 Ultra ({self.connection_mode})\n{self.note}",
            "class": "wired",
        }


def _read_uevent(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def _check_sysfs_hid_battery() -> PowerStatus | None:
    ps_dir = Path("/sys/class/power_supply")
    if not ps_dir.is_dir():
        return None

    for entry in sorted(ps_dir.iterdir(), key=lambda p: p.name):
        name = entry.name
        if name.startswith(_IGNORE_SYSFS_PREFIXES):
            continue
        uevent = _read_uevent(entry / "uevent")
        model = uevent.get("POWER_SUPPLY_MODEL_NAME", "").lower()
        mfg = uevent.get("POWER_SUPPLY_MANUFACTURER", "").lower()
        scope = uevent.get("POWER_SUPPLY_SCOPE", "").lower()
        blob = f"{name.lower()} {model} {mfg}"
        if scope == "device" or any(h in blob for h in _KB_HINTS):
            cap_str = uevent.get("POWER_SUPPLY_CAPACITY")
            if cap_str is not None and cap_str.isdigit():
                status_str = uevent.get("POWER_SUPPLY_STATUS", "").lower()
                charging = status_str == "charging"
                mode = "Bluetooth / HID" if "hid" in name.lower() else "Wireless HID"
                return PowerStatus(
                    source=f"sysfs:{name}",
                    percent=int(cap_str),
                    charging=charging,
                    connection_mode=mode,
                    note="Đọc trực tiếp từ kernel /sys/class/power_supply.",
                )
    return None


def _check_upower_keyboard_battery() -> PowerStatus | None:
    if not shutil.which("upower"):
        return None
    try:
        proc = subprocess.run(
            ["upower", "-d"],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if proc.returncode != 0 or not proc.stdout:
        return None

    blocks = proc.stdout.split("\nDevice: ")
    for block in blocks[1:]:
        low = block.lower()
        # Match keyboard / BlueZ / 258a / Furycube device blocks; skip laptop battery/line_power
        if "line_power" in low or "displaydevice" in low:
            continue
        is_kb_block = any(k in low for k in ("keyboard", "furycube", "by tech", "258a", "f75"))
        if not is_kb_block:
            continue

        pct_match = re.search(r"percentage:\s*(\d+)\s*%", block, re.IGNORECASE)
        if not pct_match:
            continue
        pct = int(pct_match.group(1))
        state_match = re.search(r"state:\s*([a-zA-Z_-]+)", block, re.IGNORECASE)
        charging = state_match.group(1).lower() == "charging" if state_match else None
        model_match = re.search(r"model:\s*(.+)", block, re.IGNORECASE)
        model = model_match.group(1).strip() if model_match else "Keyboard"
        return PowerStatus(
            source="upower",
            percent=pct,
            charging=charging,
            connection_mode=f"Bluetooth / UPower ({model})",
            note="Đọc từ UPower / BlueZ Battery Service.",
        )
    return None


def get_battery_status(device_info: HidDeviceInfo | None = None) -> PowerStatus:
    """Inspect OS battery telemetry first, then fall back to clear USB wired/offline guidance."""
    sysfs_status = _check_sysfs_hid_battery()
    if sysfs_status is not None:
        return sysfs_status

    upower_status = _check_upower_keyboard_battery()
    if upower_status is not None:
        return upower_status

    if device_info is not None:
        return PowerStatus(
            source="none",
            percent=None,
            charging=None,
            connection_mode=f"USB Có dây ({device_info.vid_pid})",
            note=(
                "Firmware VIA v10.04 không truyền % pin qua cổng USB dây. "
                "Nhấn Fn + End trên bàn phím để xem mức pin hiển thị trên hàng phím số (1–0)."
            ),
        )

    return PowerStatus(
        source="none",
        percent=None,
        charging=None,
        connection_mode="Ngắt kết nối",
        note="Không phát hiện bàn phím qua USB hay Bluetooth. Nếu dùng dongle 2.4GHz, hãy kiểm tra lsusb.",
    )
