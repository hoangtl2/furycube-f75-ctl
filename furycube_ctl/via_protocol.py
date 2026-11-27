"""QMK/VIA protocol client calibrated for Furycube F75 Ultra (258a:010c v10.04)."""

from __future__ import annotations

import colorsys
import struct
from dataclasses import asdict, dataclass
from typing import Literal

from . import __version__
from .hid_transport import HidDeviceInfo, RawHidTransport
from .layout import ALL_KEYS, KEY_AT, MATRIX_COLS, MATRIX_ROWS

LAYER_COUNT_DEFAULT = 4
LAYER_BYTES = MATRIX_ROWS * MATRIX_COLS * 2  # 6 * 16 * 2 = 192 bytes per layer
KEYMAP_READ_CHUNK = 24  # 192 % 24 == 0, <= 28 max payload, never crosses layer boundaries
MACRO_CHUNK = 28

# VIA command opcodes
CMD_GET_PROTOCOL_VERSION = 0x01
CMD_DYNAMIC_KEYMAP_SET_KEYCODE = 0x05
CMD_CUSTOM_SET_VALUE = 0x07
CMD_CUSTOM_GET_VALUE = 0x08
CMD_CUSTOM_SAVE = 0x09
CMD_MACRO_GET_COUNT = 0x0C
CMD_MACRO_GET_BUFFER_SIZE = 0x0D
CMD_MACRO_GET_BUFFER = 0x0E
CMD_MACRO_SET_BUFFER = 0x0F
CMD_GET_LAYER_COUNT = 0x11
CMD_DYNAMIC_KEYMAP_GET_BUFFER = 0x12

# VIA v9 RGBLight value IDs (returned by [0x08, 0x80..0x83] on F75 Ultra v10.04)
VAL_RGB_BRIGHTNESS = 0x80
VAL_RGB_EFFECT = 0x81
VAL_RGB_SPEED = 0x82
VAL_RGB_COLOR = 0x83

# VIA v11 RGB Matrix channel & value IDs
VIA_CHANNEL_RGB_MATRIX = 0x03
V11_RGB_BRIGHTNESS = 0x01
V11_RGB_EFFECT = 0x02
V11_RGB_SPEED = 0x03
V11_RGB_COLOR = 0x04

LightingWriteMode = Literal["v9", "v11", "both"]

MAX_EFFECT_ID = 24
MAX_SPEED_ID = 4

EFFECT_NAMES: dict[int, str] = {
    0: "0 — Tắt LED (Off)",
    1: "1 — Đơn sắc tĩnh (Static)",
    2: "2 — Sóng màu ngang (Wave)",
    3: "3 — Thở đơn sắc (Breathing)",
    4: "4 — Chuyển màu cầu vồng (Spectrum)",
    5: "5 — Vệt sáng ngang (Gradient)",
    6: "6 — Phản hồi từng phím (Reactive)",
    7: "7 — Lan tỏa gợn sóng (Ripple)",
    8: "8 — Chớp tắt ngẫu nhiên (Twinkle)",
    9: "9 — Mưa rơi (Raindrop)",
    10: "10 — Xoáy cầu vồng (Pinwheel)",
    11: "11 — Tia chéo (Diagonal Wave)",
    12: "12 — Dải sao băng (Comet)",
    13: "13 — Nhịp tim (Pulse)",
    14: "14 — Đốm lửa (Ember)",
    15: "15 — Chuyển sắc dọc (Vertical Cycle)",
    16: "16 — Sóng phản hồi (Splash)",
    17: "17 — Hiệu ứng #17",
    18: "18 — Hiệu ứng mặc định (#18)",
    19: "19 — Hiệu ứng #19",
    20: "20 — Hiệu ứng #20",
    21: "21 — Hiệu ứng #21",
    22: "22 — Hiệu ứng #22",
    23: "23 — Hiệu ứng #23",
    24: "24 — Hiệu ứng #24",
}


class ProtocolError(RuntimeError):
    """Raised on malformed or unexpected VIA firmware responses."""


@dataclass
class RgbState:
    """Current keyboard RGB lighting settings (QMK 0..255 HSV convention)."""

    brightness: int = 255
    effect: int = 18
    speed: int = 2
    hue: int = 170
    sat: int = 239

    def clamp(self) -> RgbState:
        return RgbState(
            brightness=max(0, min(255, int(self.brightness))),
            effect=max(0, min(255, int(self.effect))),
            speed=max(0, min(255, int(self.speed))),
            hue=max(0, min(255, int(self.hue))),
            sat=max(0, min(255, int(self.sat))),
        )


def qmk_hsv_to_rgb(hue: int, sat: int, val: int = 255) -> tuple[int, int, int]:
    """Convert QMK 0..255 HSV values to 0..255 RGB tuple."""
    r, g, b = colorsys.hsv_to_rgb(
        (hue & 0xFF) / 255.0,
        max(0, min(255, sat)) / 255.0,
        max(0, min(255, val)) / 255.0,
    )
    return round(r * 255), round(g * 255), round(b * 255)


def rgb_to_qmk_hsv(r: int, g: int, b: int) -> tuple[int, int, int]:
    """Convert 0..255 RGB values to QMK 0..255 (hue, sat, val) tuple."""
    h, s, v = colorsys.rgb_to_hsv(
        max(0, min(255, r)) / 255.0,
        max(0, min(255, g)) / 255.0,
        max(0, min(255, b)) / 255.0,
    )
    return round(h * 255) & 0xFF, round(s * 255), round(v * 255)


def decode_macros(buf: bytes, count: int) -> list[str]:
    """Decode VIA null-separated macro buffer into up to `count` macro strings."""
    macros: list[str] = []
    pos = 0
    for _ in range(count):
        if pos >= len(buf):
            macros.append("")
            continue
        end = buf.find(b"\x00", pos)
        if end == -1:
            chunk = buf[pos:]
            pos = len(buf)
        else:
            chunk = buf[pos:end]
            pos = end + 1

        if not chunk:
            macros.append("")
            continue

        # Preserve binary VIA macro opcodes cleanly as hex prefix if non-printable bytes appear
        if all(32 <= b <= 126 or b in (9, 10, 13) for b in chunk):
            macros.append(chunk.decode("ascii"))
        else:
            macros.append(f"hex:{chunk.hex()}")
    return macros


def encode_macros(macros: list[str], count: int, buf_size: int) -> bytes:
    """Encode `count` macro strings into null-terminated VIA buffer within `buf_size`."""
    padded = list(macros[:count]) + [""] * max(0, count - len(macros))
    out = bytearray()
    for idx, item in enumerate(padded):
        if item.startswith("hex:"):
            raw = bytes.fromhex(item[4:].strip())
        else:
            raw = item.encode("utf-8")
        if b"\x00" in raw:
            raise ValueError(f"Macro {idx} không được chứa byte 0x00")
        out.extend(raw)
        out.append(0x00)

    if len(out) > buf_size:
        raise ValueError(
            f"Tổng dung lượng macro ({len(out)} bytes) vượt quá bộ nhớ phím ({buf_size} bytes)"
        )
    return bytes(out).ljust(buf_size, b"\x00")


class FurycubeViaClient:
    """High-level VIA client for Furycube F75 Ultra."""

    def __init__(self, transport: RawHidTransport) -> None:
        self.transport = transport

    @property
    def device_info(self) -> HidDeviceInfo | None:
        return getattr(self.transport, "info", None)

    def _cmd(self, payload: bytes, timeout: float = 0.35) -> bytes:
        resp = self.transport.xfer(payload, timeout=timeout)
        if not resp:
            raise ProtocolError("Phản hồi rỗng từ thiết bị")
        if resp[0] == 0xFF:
            raise ProtocolError(f"Firmware từ chối lệnh 0x{payload[0]:02x}")
        return resp

    def get_protocol_version(self) -> int:
        resp = self._cmd(bytes([CMD_GET_PROTOCOL_VERSION]))
        return (resp[1] << 8) | resp[2]

    def get_layer_count(self) -> int:
        resp = self._cmd(bytes([CMD_GET_LAYER_COUNT]))
        return resp[1]

    def get_macro_count(self) -> int:
        resp = self._cmd(bytes([CMD_MACRO_GET_COUNT]))
        return resp[1]

    def get_macro_buffer_size(self) -> int:
        resp = self._cmd(bytes([CMD_MACRO_GET_BUFFER_SIZE]))
        return (resp[1] << 8) | resp[2]

    # ---- RGB Lighting ----

    def get_rgb(self) -> RgbState:
        b = self._cmd(bytes([CMD_CUSTOM_GET_VALUE, VAL_RGB_BRIGHTNESS]))
        e = self._cmd(bytes([CMD_CUSTOM_GET_VALUE, VAL_RGB_EFFECT]))
        s = self._cmd(bytes([CMD_CUSTOM_GET_VALUE, VAL_RGB_SPEED]))
        c = self._cmd(bytes([CMD_CUSTOM_GET_VALUE, VAL_RGB_COLOR]))
        return RgbState(
            brightness=b[2],
            effect=e[2],
            speed=s[2],
            hue=c[2],
            sat=c[3],
        )

    def _send_rgb_value(
        self,
        v9_id: int,
        v11_id: int,
        data: list[int],
        mode: LightingWriteMode = "both",
    ) -> None:
        if mode in ("v9", "both"):
            self._cmd(bytes([CMD_CUSTOM_SET_VALUE, v9_id, *data]))
        if mode in ("v11", "both"):
            self._cmd(bytes([CMD_CUSTOM_SET_VALUE, VIA_CHANNEL_RGB_MATRIX, v11_id, *data]))

    def set_brightness(self, val: int, mode: LightingWriteMode = "both") -> None:
        v = max(0, min(255, int(val)))
        self._send_rgb_value(VAL_RGB_BRIGHTNESS, V11_RGB_BRIGHTNESS, [v], mode=mode)

    def set_effect(self, val: int, mode: LightingWriteMode = "both") -> None:
        v = max(0, min(255, int(val)))
        self._send_rgb_value(VAL_RGB_EFFECT, V11_RGB_EFFECT, [v], mode=mode)

    def set_speed(self, val: int, mode: LightingWriteMode = "both") -> None:
        v = max(0, min(255, int(val)))
        self._send_rgb_value(VAL_RGB_SPEED, V11_RGB_SPEED, [v], mode=mode)

    def set_color(self, hue: int, sat: int, mode: LightingWriteMode = "both") -> None:
        h = max(0, min(255, int(hue)))
        s = max(0, min(255, int(sat)))
        self._send_rgb_value(VAL_RGB_COLOR, V11_RGB_COLOR, [h, s], mode=mode)

    def set_rgb(self, state: RgbState, mode: LightingWriteMode = "both") -> None:
        s = state.clamp()
        self.set_effect(s.effect, mode=mode)
        self.set_brightness(s.brightness, mode=mode)
        self.set_speed(s.speed, mode=mode)
        self.set_color(s.hue, s.sat, mode=mode)

    def save_rgb(self, mode: LightingWriteMode = "both") -> None:
        """Explicitly persist RGB settings to EEPROM (do not spam on slider moves)."""
        if mode in ("v9", "both"):
            self._cmd(bytes([CMD_CUSTOM_SAVE]))
        if mode in ("v11", "both"):
            self._cmd(bytes([CMD_CUSTOM_SAVE, VIA_CHANNEL_RGB_MATRIX]))

    # ---- Dynamic Keymap (6x16 per layer, 192 bytes/layer, [0x05] writes) ----

    def read_layer(self, layer: int) -> list[list[int]]:
        if not (0 <= layer < LAYER_COUNT_DEFAULT):
            raise ValueError(f"Layer không hợp lệ: {layer}")
        base = layer * LAYER_BYTES
        raw = bytearray()
        # CRITICAL: stay strictly within [base, base + LAYER_BYTES) using 24-byte chunks
        for rel in range(0, LAYER_BYTES, KEYMAP_READ_CHUNK):
            off = base + rel
            resp = self._cmd(
                bytes(
                    [
                        CMD_DYNAMIC_KEYMAP_GET_BUFFER,
                        (off >> 8) & 0xFF,
                        off & 0xFF,
                        KEYMAP_READ_CHUNK,
                    ]
                )
            )
            if resp[0] != CMD_DYNAMIC_KEYMAP_GET_BUFFER:
                raise ProtocolError(f"Phản hồi sai khi đọc keymap layer {layer}: {resp[:6].hex(' ')}")
            raw.extend(resp[4 : 4 + KEYMAP_READ_CHUNK])

        values = struct.unpack(f">{MATRIX_ROWS * MATRIX_COLS}H", raw)
        return [
            list(values[r * MATRIX_COLS : (r + 1) * MATRIX_COLS])
            for r in range(MATRIX_ROWS)
        ]

    def read_all_layers(self, layer_count: int | None = None) -> list[list[list[int]]]:
        count = layer_count if layer_count is not None else min(self.get_layer_count(), LAYER_COUNT_DEFAULT)
        return [self.read_layer(i) for i in range(count)]

    def set_keycode(self, layer: int, row: int, col: int, keycode: int) -> None:
        if not (0 <= layer < LAYER_COUNT_DEFAULT):
            raise ValueError(f"Layer không hợp lệ: {layer}")
        if not (0 <= row < MATRIX_ROWS and 0 <= col < MATRIX_COLS):
            raise ValueError(f"Tọa độ ma trận không hợp lệ: ({row}, {col})")
        if not (0 <= keycode <= 0xFFFF):
            raise ValueError(f"Keycode ngoài phạm vi 16-bit: 0x{keycode:x}")

        kc = int(keycode)
        resp = self._cmd(
            bytes(
                [
                    CMD_DYNAMIC_KEYMAP_SET_KEYCODE,
                    layer,
                    row,
                    col,
                    (kc >> 8) & 0xFF,
                    kc & 0xFF,
                ]
            )
        )
        if resp[0] != CMD_DYNAMIC_KEYMAP_SET_KEYCODE:
            raise ProtocolError(f"Ghi phím thất bại tại L{layer}({row},{col})")

    def write_layer(
        self,
        layer: int,
        grid: list[list[int]],
        existing: list[list[int]] | None = None,
        active_only: bool = True,
    ) -> int:
        """Write keymap grid to `layer` using per-key [0x05] commands. Returns number of keys written."""
        if len(grid) != MATRIX_ROWS or any(len(r) != MATRIX_COLS for r in grid):
            raise ValueError(f"Ma trận layer phải là {MATRIX_ROWS}x{MATRIX_COLS}")

        coords = (
            [(k.row, k.col) for k in ALL_KEYS]
            if active_only
            else [(r, c) for r in range(MATRIX_ROWS) for c in range(MATRIX_COLS)]
        )
        written = 0
        for r, c in coords:
            kc = grid[r][c]
            if existing is not None and existing[r][c] == kc:
                continue
            self.set_keycode(layer, r, c, kc)
            written += 1
        return written

    # ---- Macros ----

    def read_macro_buffer(self) -> bytes:
        buf_size = self.get_macro_buffer_size()
        out = bytearray()
        for off in range(0, buf_size, MACRO_CHUNK):
            sz = min(MACRO_CHUNK, buf_size - off)
            resp = self._cmd(
                bytes([CMD_MACRO_GET_BUFFER, (off >> 8) & 0xFF, off & 0xFF, sz])
            )
            if resp[0] != CMD_MACRO_GET_BUFFER:
                raise ProtocolError(f"Đọc macro thất bại tại offset {off}")
            out.extend(resp[4 : 4 + sz])
        return bytes(out)

    def read_macros(self) -> list[str]:
        count = self.get_macro_count()
        buf = self.read_macro_buffer()
        return decode_macros(buf, count)

    def write_macros(self, macros: list[str]) -> int:
        count = self.get_macro_count()
        buf_size = self.get_macro_buffer_size()
        encoded = encode_macros(macros, count=count, buf_size=buf_size)

        # Find minimal prefix ending with trailing zeros cleared cleanly
        used_end = len(encoded.rstrip(b"\x00"))
        # Add 1 extra byte if needed for final null terminator and clear previous tail
        current = self.read_macro_buffer()
        old_end = len(current.rstrip(b"\x00"))
        write_len = min(buf_size, max(used_end + count, old_end, 2))

        for off in range(0, write_len, MACRO_CHUNK):
            sz = min(MACRO_CHUNK, write_len - off)
            chunk = encoded[off : off + sz]
            resp = self._cmd(
                bytes([CMD_MACRO_SET_BUFFER, (off >> 8) & 0xFF, off & 0xFF, sz]) + chunk
            )
            if resp[0] != CMD_MACRO_SET_BUFFER:
                raise ProtocolError(f"Ghi macro thất bại tại offset {off}")
        return write_len

    # ---- Backup / Restore ----

    def export_config(self) -> dict:
        info = self.device_info
        layers = self.read_all_layers()
        rgb = self.get_rgb()
        macros = self.read_macros()
        return {
            "app": "furycube-f75-ctl",
            "version": __version__,
            "device": {
                "name": info.name if info else "Furycube F75 Ultra",
                "vid_pid": info.vid_pid if info else "258a:010c",
                "bcd_device": info.bcd_device if info else "",
                "via_protocol": self.get_protocol_version(),
            },
            "rgb": asdict(rgb),
            "layers": [
                [[f"0x{kc:04X}" for kc in row] for row in layer]
                for layer in layers
            ],
            "macros": macros,
        }

    def import_config(self, data: dict, apply_rgb: bool = True, save_rgb: bool = False) -> dict[str, int]:
        layers_raw = data.get("layers", [])
        if not isinstance(layers_raw, list) or not layers_raw:
            raise ValueError("File JSON không có dữ liệu 'layers'")

        existing_layers = self.read_all_layers(len(layers_raw))
        keys_updated = 0
        for layer_idx, layer_data in enumerate(layers_raw):
            if layer_idx >= LAYER_COUNT_DEFAULT:
                break
            grid = [
                [int(cell, 16) if isinstance(cell, str) else int(cell) for cell in row]
                for row in layer_data
            ]
            keys_updated += self.write_layer(
                layer_idx,
                grid,
                existing=existing_layers[layer_idx],
                active_only=True,
            )

        macros_written = 0
        if isinstance(data.get("macros"), list):
            macros_written = self.write_macros([str(m) for m in data["macros"]])

        if apply_rgb and isinstance(data.get("rgb"), dict):
            rgb_dict = data["rgb"]
            state = RgbState(
                brightness=int(rgb_dict.get("brightness", 255)),
                effect=int(rgb_dict.get("effect", 18)),
                speed=int(rgb_dict.get("speed", 2)),
                hue=int(rgb_dict.get("hue", 170)),
                sat=int(rgb_dict.get("sat", 239)),
            )
            self.set_rgb(state)
            if save_rgb:
                self.save_rgb()

        return {"keys_updated": keys_updated, "macros_bytes": macros_written}


def is_valid_active_coord(row: int, col: int) -> bool:
    return (row, col) in KEY_AT
