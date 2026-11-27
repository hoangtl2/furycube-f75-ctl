"""QMK/VIA and Furycube F75 Ultra keycode definitions and parsing helpers."""

from __future__ import annotations

from dataclasses import dataclass

KC_NO = 0x0000
KC_TRNS = 0x0001


@dataclass(frozen=True)
class KeycodeDef:
    code: int
    qmk_name: str
    short_label: str
    description: str
    category: str


_RAW_KEYCODES: list[tuple[int, str, str, str, str]] = [
    # Special
    (0x0000, "KC_NO", "No", "Không làm gì (Trống)", "Đặc biệt"),
    (0x0001, "KC_TRNS", "▽", "Trong suốt (Dùng layer dưới)", "Đặc biệt"),
    # Letters A-Z
    *[(0x0004 + i, f"KC_{chr(65 + i)}", chr(65 + i), f"Phím {chr(65 + i)}", "Chữ cái") for i in range(26)],
    # Numbers 1-0
    (0x001E, "KC_1", "1", "Số 1 / !", "Số & Ký tự"),
    (0x001F, "KC_2", "2", "Số 2 / @", "Số & Ký tự"),
    (0x0020, "KC_3", "3", "Số 3 / #", "Số & Ký tự"),
    (0x0021, "KC_4", "4", "Số 4 / $", "Số & Ký tự"),
    (0x0022, "KC_5", "5", "Số 5 / %", "Số & Ký tự"),
    (0x0023, "KC_6", "6", "Số 6 / ^", "Số & Ký tự"),
    (0x0024, "KC_7", "7", "Số 7 / &", "Số & Ký tự"),
    (0x0025, "KC_8", "8", "Số 8 / *", "Số & Ký tự"),
    (0x0026, "KC_9", "9", "Số 9 / (", "Số & Ký tự"),
    (0x0027, "KC_0", "0", "Số 0 / )", "Số & Ký tự"),
    # Main control & punctuation
    (0x0028, "KC_ENT", "Enter", "Enter / Return", "Cơ bản"),
    (0x0029, "KC_ESC", "Esc", "Escape", "Cơ bản"),
    (0x002A, "KC_BSPC", "Bksp", "Backspace", "Cơ bản"),
    (0x002B, "KC_TAB", "Tab", "Tab", "Cơ bản"),
    (0x002C, "KC_SPC", "Space", "Spacebar", "Cơ bản"),
    (0x002D, "KC_MINS", "-", "Dấu trừ - / _", "Số & Ký tự"),
    (0x002E, "KC_EQL", "=", "Dấu bằng = / +", "Số & Ký tự"),
    (0x002F, "KC_LBRC", "[", "Ngoặc vuông [ / {", "Số & Ký tự"),
    (0x0030, "KC_RBRC", "]", "Ngoặc vuông ] / }", "Số & Ký tự"),
    (0x0031, "KC_BSLS", "\\", "Gạch chéo ngược \\ / |", "Số & Ký tự"),
    (0x0032, "KC_NUHS", "#", "Non-US # / ~", "Số & Ký tự"),
    (0x0033, "KC_SCLN", ";", "Chấm phẩy ; / :", "Số & Ký tự"),
    (0x0034, "KC_QUOT", "'", "Nháy đơn ' / \"", "Số & Ký tự"),
    (0x0035, "KC_GRV", "`", "Dấu huyền ` / ~", "Số & Ký tự"),
    (0x0036, "KC_COMM", ",", "Dấu phẩy , / <", "Số & Ký tự"),
    (0x0037, "KC_DOT", ".", "Dấu chấm . / >", "Số & Ký tự"),
    (0x0038, "KC_SLSH", "/", "Gạch chéo / / ?", "Số & Ký tự"),
    (0x0039, "KC_CAPS", "Caps", "Caps Lock", "Cơ bản"),
    # Function keys F1-F12
    *[(0x003A + i, f"KC_F{i + 1}", f"F{i + 1}", f"Phím chức năng F{i + 1}", "Chức năng (F)") for i in range(12)],
    # Navigation
    (0x0046, "KC_PSCR", "PrtSc", "Print Screen", "Điều hướng"),
    (0x0047, "KC_SCRL", "ScrLk", "Scroll Lock", "Điều hướng"),
    (0x0048, "KC_PAUS", "Pause", "Pause / Break", "Điều hướng"),
    (0x0049, "KC_INS", "Ins", "Insert", "Điều hướng"),
    (0x004A, "KC_HOME", "Home", "Home", "Điều hướng"),
    (0x004B, "KC_PGUP", "PgUp", "Page Up", "Điều hướng"),
    (0x004C, "KC_DEL", "Del", "Delete", "Điều hướng"),
    (0x004D, "KC_END", "End", "End", "Điều hướng"),
    (0x004E, "KC_PGDN", "PgDn", "Page Down", "Điều hướng"),
    (0x004F, "KC_RGHT", "→", "Mũi tên Phải", "Điều hướng"),
    (0x0050, "KC_LEFT", "←", "Mũi tên Trái", "Điều hướng"),
    (0x0051, "KC_DOWN", "↓", "Mũi tên Xuống", "Điều hướng"),
    (0x0052, "KC_UP", "↑", "Mũi tên Lên", "Điều hướng"),
    # Numpad & Extra
    (0x0053, "KC_NUM", "Num", "Num Lock", "Numpad"),
    (0x0054, "KC_PSLS", "KP/", "Numpad /", "Numpad"),
    (0x0055, "KC_PAST", "KP*", "Numpad *", "Numpad"),
    (0x0056, "KC_PMNS", "KP-", "Numpad -", "Numpad"),
    (0x0057, "KC_PPLS", "KP+", "Numpad +", "Numpad"),
    (0x0058, "KC_PENT", "KPEnt", "Numpad Enter", "Numpad"),
    (0x0059, "KC_P1", "KP1", "Numpad 1", "Numpad"),
    (0x005A, "KC_P2", "KP2", "Numpad 2", "Numpad"),
    (0x005B, "KC_P3", "KP3", "Numpad 3", "Numpad"),
    (0x005C, "KC_P4", "KP4", "Numpad 4", "Numpad"),
    (0x005D, "KC_P5", "KP5", "Numpad 5", "Numpad"),
    (0x005E, "KC_P6", "KP6", "Numpad 6", "Numpad"),
    (0x005F, "KC_P7", "KP7", "Numpad 7", "Numpad"),
    (0x0060, "KC_P8", "KP8", "Numpad 8", "Numpad"),
    (0x0061, "KC_P9", "KP9", "Numpad 9", "Numpad"),
    (0x0062, "KC_P0", "KP0", "Numpad 0", "Numpad"),
    (0x0063, "KC_PDOT", "KP.", "Numpad .", "Numpad"),
    (0x0064, "KC_NUBS", "NUBS", "Non-US \\ / |", "Số & Ký tự"),
    (0x0065, "KC_APP", "Menu", "Application / Context Menu", "Cơ bản"),
    *[(0x0068 + i, f"KC_F{13 + i}", f"F{13 + i}", f"Phím chức năng F{13 + i}", "Chức năng (F)") for i in range(12)],
    # Modifiers
    (0x00E0, "KC_LCTL", "LCtrl", "Left Control", "Modifier"),
    (0x00E1, "KC_LSFT", "LShift", "Left Shift", "Modifier"),
    (0x00E2, "KC_LALT", "LAlt", "Left Alt / Option", "Modifier"),
    (0x00E3, "KC_LGUI", "LWin", "Left Super / Win / Cmd", "Modifier"),
    (0x00E4, "KC_RCTL", "RCtrl", "Right Control", "Modifier"),
    (0x00E5, "KC_RSFT", "RShift", "Right Shift", "Modifier"),
    (0x00E6, "KC_RALT", "RAlt", "Right Alt / Option", "Modifier"),
    (0x00E7, "KC_RGUI", "RWin", "Right Super / Win / Cmd", "Modifier"),
    # System & Media (QMK VIA consumer keycodes)
    (0x00A5, "KC_PWR", "Power", "Tắt nguồn hệ thống", "Media & Hệ thống"),
    (0x00A6, "KC_SLEP", "Sleep", "Ngủ (Sleep)", "Media & Hệ thống"),
    (0x00A7, "KC_WAKE", "Wake", "Đánh thức (Wake)", "Media & Hệ thống"),
    (0x00A8, "KC_MUTE", "Mute", "Tắt tiếng (Mute)", "Media & Hệ thống"),
    (0x00A9, "KC_VOLU", "Vol+", "Tăng âm lượng", "Media & Hệ thống"),
    (0x00AA, "KC_VOLD", "Vol-", "Giảm âm lượng", "Media & Hệ thống"),
    (0x00AB, "KC_MNXT", "Next", "Bài tiếp theo", "Media & Hệ thống"),
    (0x00AC, "KC_MPRV", "Prev", "Bài trước", "Media & Hệ thống"),
    (0x00AD, "KC_MSTP", "Stop", "Dừng phát nhạc", "Media & Hệ thống"),
    (0x00AE, "KC_MPLY", "Play", "Phát / Tạm dừng", "Media & Hệ thống"),
    (0x00AF, "KC_MSEL", "Media", "Mở trình phát nhạc", "Media & Hệ thống"),
    (0x00B0, "KC_EJCT", "Eject", "Đẩy đĩa / Eject", "Media & Hệ thống"),
    (0x00B1, "KC_MAIL", "Mail", "Mở Email", "Media & Hệ thống"),
    (0x00B2, "KC_CALC", "Calc", "Mở Máy tính", "Media & Hệ thống"),
    (0x00B3, "KC_MYCM", "Files", "Mở File Manager", "Media & Hệ thống"),
    (0x00B4, "KC_WSCH", "Search", "Tìm kiếm trình duyệt", "Media & Hệ thống"),
    (0x00B5, "KC_WHOM", "WebHome", "Trang chủ trình duyệt", "Media & Hệ thống"),
    (0x00B6, "KC_WBAK", "Back", "Trình duyệt Quay lại", "Media & Hệ thống"),
    (0x00B7, "KC_WFWD", "Fwd", "Trình duyệt Tiến tới", "Media & Hệ thống"),
    (0x00B8, "KC_WSTP", "WebStop", "Dừng tải trang", "Media & Hệ thống"),
    (0x00B9, "KC_WREF", "Refresh", "Tải lại trang", "Media & Hệ thống"),
    (0x00BA, "KC_WFAV", "Fav", "Trang yêu thích", "Media & Hệ thống"),
    (0x00BB, "KC_MFFD", "FFwd", "Tua nhanh", "Media & Hệ thống"),
    (0x00BC, "KC_MRWD", "Rewind", "Tua lùi", "Media & Hệ thống"),
    (0x00BD, "KC_BRIU", "Scr+", "Tăng độ sáng màn hình", "Media & Hệ thống"),
    (0x00BE, "KC_BRID", "Scr-", "Giảm độ sáng màn hình", "Media & Hệ thống"),
    # Layers (0..3)
    *[(0x5220 + i, f"MO({i})", f"Fn/MO{i}", f"Giữ để chuyển sang Layer {i}", "Layer") for i in range(4)],
    *[(0x5260 + i, f"TG({i})", f"TG({i})", f"Bật/tắt Layer {i}", "Layer") for i in range(4)],
    *[(0x5200 + i, f"TO({i})", f"TO({i})", f"Chuyển hẳn sang Layer {i}", "Layer") for i in range(4)],
    *[(0x5240 + i, f"DF({i})", f"DF({i})", f"Đặt Layer {i} làm mặc định", "Layer") for i in range(4)],
    *[(0x5280 + i, f"OSL({i})", f"OSL({i})", f"One-shot Layer {i}", "Layer") for i in range(4)],
    # Macros M0..M15
    *[(0x7700 + i, f"MACRO({i})", f"M{i}", f"Chạy Macro {i}", "Macro") for i in range(16)],
    # Furycube custom keycodes (0x7F00..0x7F16 from official JSON & F75 Ultra firmware)
    (0x7F00, "FC_USB", "USB", "Chuyển sang chế độ dây USB", "Furycube Riêng"),
    (0x7F01, "FC_24G", "2.4G", "Chuyển sang chế độ 2.4GHz", "Furycube Riêng"),
    (0x7F02, "FC_BT1", "BT1", "Kết nối Bluetooth 1", "Furycube Riêng"),
    (0x7F03, "FC_BT2", "BT2", "Kết nối Bluetooth 2", "Furycube Riêng"),
    (0x7F04, "FC_BT3", "BT3", "Kết nối Bluetooth 3", "Furycube Riêng"),
    (0x7F05, "FC_LOCK_WIN", "LockWin", "Khóa / Mở khóa phím Win", "Furycube Riêng"),
    (0x7F06, "FC_RGB_MODE", "RGBMode", "Đổi hiệu ứng LED RGB", "Furycube Riêng"),
    (0x7F07, "FC_RGB_COLOR", "RGBCol", "Đổi màu LED RGB", "Furycube Riêng"),
    (0x7F08, "FC_BRI_INC", "LED+", "Tăng độ sáng LED phím", "Furycube Riêng"),
    (0x7F09, "FC_BRI_DEC", "LED-", "Giảm độ sáng LED phím", "Furycube Riêng"),
    (0x7F0A, "FC_SPD_INC", "Spd+", "Tăng tốc độ hiệu ứng LED", "Furycube Riêng"),
    (0x7F0B, "FC_SPD_DEC", "Spd-", "Giảm tốc độ hiệu ứng LED", "Furycube Riêng"),
    (0x7F0C, "FC_GAME_MODE", "Game", "Bật/tắt Game Mode", "Furycube Riêng"),
    (0x7F0D, "FC_GAME_REC", "Rec", "Ghi LED Game Mode", "Furycube Riêng"),
    (0x7F0E, "FC_RGB_TOG", "LED On/Off", "Bật / Tắt đèn LED", "Furycube Riêng"),
    (0x7F0F, "FC_RESET", "Reset", "Khôi phục cài đặt gốc bàn phím", "Furycube Riêng"),
    (0x7F10, "FC_EMI", "EMI", "Chế độ kiểm tra EMI", "Furycube Riêng"),
    (0x7F11, "FC_BATTERY", "Pin%", "Hiển thị % pin trên dãy phím số", "Furycube Riêng"),
    (0x7F12, "FC_WIN_MAC", "Win/Mac", "Đảo chế độ Windows / macOS", "Furycube Riêng"),
    (0x7F13, "FC_WIN", "WinMode", "Chuyển sang chế độ Windows", "Furycube Riêng"),
    (0x7F14, "FC_MAC", "MacMode", "Chuyển sang chế độ macOS", "Furycube Riêng"),
    (0x7F15, "FC_NKRO", "NKRO", "Bật/tắt N-Key Rollover", "Furycube Riêng"),
    (0x7F16, "FC_WHITE", "White", "Chế độ LED trắng", "Furycube Riêng"),
]

KEYCODE_DEFS: list[KeycodeDef] = [KeycodeDef(*item) for item in _RAW_KEYCODES]
KEYCODE_BY_CODE: dict[int, KeycodeDef] = {k.code: k for k in KEYCODE_DEFS}
KEYCODE_BY_NAME: dict[str, KeycodeDef] = {}
for _k in KEYCODE_DEFS:
    KEYCODE_BY_NAME[_k.qmk_name.upper()] = _k
    KEYCODE_BY_NAME[_k.short_label.upper()] = _k

# Friendly aliases for CLI parsing
_ALIASES: dict[str, int] = {
    "NO": 0x0000,
    "TRNS": 0x0001,
    "ESC": 0x0029,
    "ENTER": 0x0028,
    "RETURN": 0x0028,
    "BKSP": 0x002A,
    "BACKSPACE": 0x002A,
    "TAB": 0x002B,
    "SPACE": 0x002C,
    "CAPS": 0x0039,
    "DEL": 0x004C,
    "DELETE": 0x004C,
    "INS": 0x0049,
    "HOME": 0x004A,
    "END": 0x004D,
    "PGUP": 0x004B,
    "PGDN": 0x004E,
    "UP": 0x0052,
    "DOWN": 0x0051,
    "LEFT": 0x0050,
    "RIGHT": 0x004F,
    "LCTRL": 0x00E0,
    "LSHIFT": 0x00E1,
    "LALT": 0x00E2,
    "LWIN": 0x00E3,
    "RCTRL": 0x00E4,
    "RSHIFT": 0x00E5,
    "RALT": 0x00E6,
    "RWIN": 0x00E7,
}

KEYCODE_CATEGORIES: dict[str, list[KeycodeDef]] = {}
for _k in KEYCODE_DEFS:
    KEYCODE_CATEGORIES.setdefault(_k.category, []).append(_k)


def _decode_dynamic_qmk(code: int) -> tuple[str, str] | None:
    if 0x5200 <= code <= 0x520F:
        n = code & 0x0F
        return f"TO({n})", f"TO({n})"
    if 0x5220 <= code <= 0x522F:
        n = code & 0x0F
        return f"MO({n})", f"MO{n}"
    if 0x5240 <= code <= 0x524F:
        n = code & 0x0F
        return f"DF({n})", f"DF({n})"
    if 0x5260 <= code <= 0x526F:
        n = code & 0x0F
        return f"TG({n})", f"TG({n})"
    if 0x5280 <= code <= 0x528F:
        n = code & 0x0F
        return f"OSL({n})", f"OSL{n}"
    if 0x7700 <= code <= 0x773F:
        n = code & 0x3F
        return f"MACRO({n})", f"M{n}"
    return None


def keycode_label(code: int) -> str:
    """Return compact label suitable for rendering inside a visual keycap."""
    if code in KEYCODE_BY_CODE:
        return KEYCODE_BY_CODE[code].short_label
    dyn = _decode_dynamic_qmk(code)
    if dyn:
        return dyn[1]
    return f"0x{code:04X}"


def keycode_name(code: int) -> str:
    """Return full QMK/Furycube keycode identifier."""
    if code in KEYCODE_BY_CODE:
        return KEYCODE_BY_CODE[code].qmk_name
    dyn = _decode_dynamic_qmk(code)
    if dyn:
        return dyn[0]
    return f"0x{code:04X}"


def keycode_description(code: int) -> str:
    """Return human-readable Vietnamese description for a keycode."""
    if code in KEYCODE_BY_CODE:
        return KEYCODE_BY_CODE[code].description
    dyn = _decode_dynamic_qmk(code)
    if dyn:
        return dyn[0]
    return f"Mã QMK/VIA tùy chỉnh (0x{code:04X})"


def keycode_kind(code: int) -> str:
    """Classify a keycode for UI color coding."""
    if code == 0x0000:
        return "empty"
    if code == 0x0001:
        return "trns"
    if 0x7F00 <= code <= 0x7FFF:
        return "furycube"
    if 0x5200 <= code <= 0x52FF:
        return "layer"
    if 0x7700 <= code <= 0x77FF:
        return "macro"
    if 0x00E0 <= code <= 0x00E7:
        return "mod"
    return "normal"


def parse_keycode(text: str) -> int:
    """Parse hex ('0x0029', '7f11') or QMK/alias key name ('KC_ESC', 'MO(1)', 'FC_BATTERY')."""
    s = text.strip()
    if not s:
        raise ValueError("Mã phím trống")

    up = s.upper()
    if up in _ALIASES:
        return _ALIASES[up]
    if up in KEYCODE_BY_NAME:
        return KEYCODE_BY_NAME[up].code
    if f"KC_{up}" in KEYCODE_BY_NAME:
        return KEYCODE_BY_NAME[f"KC_{up}"].code

    # Parse hex formats: 0x1234 or 4-digit hex with A-F or leading 0x
    if up.startswith("0X"):
        val = int(up, 16)
        if not (0 <= val <= 0xFFFF):
            raise ValueError(f"Keycode ngoài phạm vi 16-bit: {text}")
        return val
    if len(up) == 4 and all(c in "0123456789ABCDEF" for c in up):
        return int(up, 16)

    # Parse dynamic layer/macro expressions like MO(2), M5
    for prefix, base in (("TO(", 0x5200), ("MO(", 0x5220), ("DF(", 0x5240), ("TG(", 0x5260), ("OSL(", 0x5280)):
        if up.startswith(prefix) and up.endswith(")"):
            n = int(up[len(prefix) : -1])
            if 0 <= n <= 15:
                return base + n
    if up.startswith("MACRO(") and up.endswith(")"):
        n = int(up[6:-1])
        if 0 <= n <= 63:
            return 0x7700 + n
    if up.startswith("M") and up[1:].isdigit():
        n = int(up[1:])
        if 0 <= n <= 63:
            return 0x7700 + n

    raise ValueError(f"Không hiểu mã phím: {text!r}")
