"""Linux /dev/hidraw discovery and thread-safe 32-byte VIA Raw HID transport."""

from __future__ import annotations

import os
import select
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from . import VENDOR_ID, VIA_USAGE, VIA_USAGE_PAGE

REPORT_SIZE = 32
_VIA_DESCRIPTOR_SIG = bytes(
    [
        0x06,
        VIA_USAGE_PAGE & 0xFF,
        (VIA_USAGE_PAGE >> 8) & 0xFF,
        0x09,
        VIA_USAGE & 0xFF,
    ]
)


class TransportError(OSError):
    """Raised when opening or communicating with the HID device fails."""


class RawHidTransport(Protocol):
    """Protocol implemented by HidrawTransport and mock transports in tests."""

    def xfer(self, payload: bytes, timeout: float = 0.35) -> bytes:
        ...

    def close(self) -> None:
        ...


@dataclass(frozen=True)
class HidDeviceInfo:
    """Metadata describing a discovered hidraw VIA interface."""

    path: str
    vid: int
    pid: int
    name: str
    bcd_device: str
    phys: str
    usage_page: int | None
    usage: int | None
    accessible: bool
    error: str = ""

    @property
    def vid_pid(self) -> str:
        return f"{self.vid:04x}:{self.pid:04x}"

    @property
    def is_furycube(self) -> bool:
        return self.vid == VENDOR_ID


def _parse_report_descriptor_usage(desc: bytes) -> tuple[int | None, int | None]:
    """Extract top-level (usage_page, usage) if descriptor matches 16-bit vendor page."""
    if _VIA_DESCRIPTOR_SIG in desc:
        return VIA_USAGE_PAGE, VIA_USAGE

    usage_page: int | None = None
    usage: int | None = None
    i = 0
    while i < len(desc):
        b = desc[i]
        if b == 0xFE:  # Long item
            if i + 1 >= len(desc):
                break
            i += 3 + desc[i + 1]
            continue
        size_code = b & 0x03
        size = 4 if size_code == 3 else size_code
        tag_type = b & 0xFC
        if i + 1 + size > len(desc):
            break
        val = int.from_bytes(desc[i + 1 : i + 1 + size], "little")
        if tag_type == 0x04 and usage_page is None:  # Usage Page
            usage_page = val
        elif tag_type == 0x08 and usage is None:  # Usage
            usage = val
            if usage_page is not None:
                break
        i += 1 + size
    return usage_page, usage


def _read_usb_bcd_device(sys_device_dir: Path) -> str:
    """Walk up sysfs parent hierarchy to read USB bcdDevice (e.g. '10.04')."""
    cur = sys_device_dir.resolve()
    for _ in range(6):
        bcd_file = cur / "bcdDevice"
        if bcd_file.is_file():
            raw = bcd_file.read_text(encoding="utf-8", errors="ignore").strip()
            if len(raw) == 4:
                return f"{raw[:2]}.{raw[2:]}"
            return raw
        if cur.parent == cur:
            break
        cur = cur.parent
    return ""


def _parse_uevent(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _check_rw_access(dev_path: str) -> tuple[bool, str]:
    try:
        fd = os.open(dev_path, os.O_RDWR | os.O_NONBLOCK)
        os.close(fd)
        return True, ""
    except OSError as exc:
        return False, exc.strerror or str(exc)


def discover_via_devices(only_furycube: bool = True) -> list[HidDeviceInfo]:
    """Scan /sys/class/hidraw for VIA Raw HID (0xFF60:0x61) interfaces."""
    sys_root = Path("/sys/class/hidraw")
    if not sys_root.is_dir():
        return []

    found: list[HidDeviceInfo] = []
    for entry in sorted(sys_root.iterdir(), key=lambda p: p.name):
        dev_dir = entry / "device"
        uevent_path = dev_dir / "uevent"
        desc_path = dev_dir / "report_descriptor"
        if not uevent_path.is_file() or not desc_path.is_file():
            continue

        uevent = _parse_uevent(uevent_path.read_text(encoding="utf-8", errors="ignore"))
        hid_id = uevent.get("HID_ID", "")
        parts = hid_id.split(":")
        if len(parts) != 3:
            continue
        try:
            vid = int(parts[1], 16)
            pid = int(parts[2], 16)
        except ValueError:
            continue

        try:
            desc = desc_path.read_bytes()
        except OSError:
            continue

        usage_page, usage = _parse_report_descriptor_usage(desc)
        if usage_page != VIA_USAGE_PAGE or usage != VIA_USAGE:
            continue

        if only_furycube and vid != VENDOR_ID:
            continue

        dev_path = f"/dev/{entry.name}"
        accessible, err = _check_rw_access(dev_path)
        found.append(
            HidDeviceInfo(
                path=dev_path,
                vid=vid,
                pid=pid,
                name=uevent.get("HID_NAME", "Unknown HID Keyboard"),
                bcd_device=_read_usb_bcd_device(dev_dir),
                phys=uevent.get("HID_PHYS", ""),
                usage_page=usage_page,
                usage=usage,
                accessible=accessible,
                error=err,
            )
        )

    found.sort(key=lambda d: (not d.is_furycube, not d.accessible, d.path))
    return found


class HidrawTransport:
    """Thread-safe Linux /dev/hidrawX packet transport for 32-byte VIA reports."""

    def __init__(self, device_path: str | None = None) -> None:
        self._requested_path = device_path
        self._info: HidDeviceInfo | None = None
        self._fd: int | None = None
        self._lock = threading.Lock()

    @property
    def info(self) -> HidDeviceInfo | None:
        return self._info

    @property
    def is_open(self) -> bool:
        return self._fd is not None

    def open(self) -> HidDeviceInfo:
        with self._lock:
            return self._open_locked()

    def _open_locked(self) -> HidDeviceInfo:
        if self._fd is not None:
            return self._info  # type: ignore[return-value]

        devices = discover_via_devices(only_furycube=True)
        if not devices:
            devices = discover_via_devices(only_furycube=False)

        target: HidDeviceInfo | None = None
        if self._requested_path:
            for d in devices:
                if d.path == self._requested_path:
                    target = d
                    break
            if target is None:
                if not Path(self._requested_path).exists():
                    raise TransportError(f"Không tìm thấy thiết bị {self._requested_path}")
                target = HidDeviceInfo(
                    path=self._requested_path,
                    vid=0,
                    pid=0,
                    name=Path(self._requested_path).name,
                    bcd_device="",
                    phys="",
                    usage_page=VIA_USAGE_PAGE,
                    usage=VIA_USAGE,
                    accessible=True,
                )
        else:
            if not devices:
                raise TransportError(
                    "Không tìm thấy bàn phím VIA (258a:010c / 0xFF60). "
                    "Hãy kiểm tra cáp USB hoặc công tắc chế độ trên bàn phím."
                )
            fury_devices = [d for d in devices if d.is_furycube]
            target = fury_devices[0] if fury_devices else devices[0]

        if not target.accessible and target.error:
            raise TransportError(
                f"Không có quyền truy cập {target.path} ({target.error}). "
                "Cần udev rule cho 258a:010c."
            )

        try:
            fd = os.open(target.path, os.O_RDWR | os.O_NONBLOCK)
        except OSError as exc:
            raise TransportError(f"Không thể mở {target.path}: {exc}") from exc

        self._fd = fd
        self._info = target
        return target

    def close(self) -> None:
        with self._lock:
            self._close_locked()

    def _close_locked(self) -> None:
        if self._fd is not None:
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = None

    def reconnect(self) -> HidDeviceInfo:
        with self._lock:
            self._close_locked()
            return self._open_locked()

    def xfer(self, payload: bytes, timeout: float = 0.35) -> bytes:
        """Send a 32-byte VIA command (prefixed with report ID 0x00) and read 32 bytes."""
        if len(payload) > REPORT_SIZE:
            raise ValueError(f"Payload tối đa {REPORT_SIZE} bytes, nhận {len(payload)}")
        pkt = bytes([0x00]) + bytes(payload).ljust(REPORT_SIZE, b"\x00")

        with self._lock:
            if self._fd is None:
                self._open_locked()
            assert self._fd is not None

            try:
                # Drain any stale buffered packets from prior interrupted reads.
                while select.select([self._fd], [], [], 0.0)[0]:
                    os.read(self._fd, REPORT_SIZE)

                written = os.write(self._fd, pkt)
                if written != len(pkt):
                    raise TransportError(
                        f"Ghi HID không đủ byte ({written}/{len(pkt)})"
                    )

                ready, _, _ = select.select([self._fd], [], [], timeout)
                if not ready:
                    raise TimeoutError(
                        f"Hết thời gian chờ phản hồi từ {self._info.path if self._info else 'HID'}"
                    )

                resp = os.read(self._fd, REPORT_SIZE)
                if len(resp) < REPORT_SIZE:
                    resp = resp.ljust(REPORT_SIZE, b"\x00")
                return resp
            except OSError as exc:
                self._close_locked()
                raise TransportError(f"Lỗi giao tiếp HID: {exc}") from exc
