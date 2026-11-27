"""Discover and assign Furycube on-board LED shortcut keys (firmware VIA v10.04).

On F75 Ultra firmware v10.04 the VIA lighting commands (0x07/0x08) are stubs, so the
only reliable way to control the LEDs is the keyboard's own Furycube keycodes
(0x7F06..0x7F0B, 0x7F0E, 0x7F16, ...). This module scans real layer data to list the
existing combos and finds free keys where missing functions can be assigned.
"""

from __future__ import annotations

from dataclasses import dataclass

from .keycodes import KC_NO, KC_TRNS, keycode_name
from .layout import ALL_KEYS, KEY_AT

# Ordered LED-related Furycube keycodes: (code, Vietnamese title).
LED_FUNCTIONS: list[tuple[int, str]] = [
    (0x7F0E, "Bật / Tắt đèn LED"),
    (0x7F06, "Đổi hiệu ứng LED"),
    (0x7F07, "Đổi màu LED"),
    (0x7F16, "Chế độ LED trắng"),
    (0x7F08, "Tăng độ sáng"),
    (0x7F09, "Giảm độ sáng"),
    (0x7F0A, "Tăng tốc độ hiệu ứng"),
    (0x7F0B, "Giảm tốc độ hiệu ứng"),
    (0x7F0C, "Bật/tắt Game Mode (LED)"),
    (0x7F0D, "Ghi LED Game Mode"),
]
LED_CODES: frozenset[int] = frozenset(code for code, _ in LED_FUNCTIONS)
LED_TITLES: dict[int, str] = dict(LED_FUNCTIONS)

# Layer index -> (base layer it is reached from, OS label). Odd layers are the Fn layers.
FN_LAYERS: dict[int, tuple[int, str]] = {1: (0, "Win"), 3: (2, "Mac")}
BASE_LAYERS: dict[int, str] = {0: "Win", 2: "Mac"}


@dataclass(frozen=True)
class LedShortcut:
    """One existing LED combo found in the keymap."""

    layer: int
    row: int
    col: int
    code: int
    combo: str  # e.g. "Fn + PgDn"
    title: str

    @property
    def os_label(self) -> str:
        if self.layer in FN_LAYERS:
            return FN_LAYERS[self.layer][1]
        return BASE_LAYERS.get(self.layer, f"L{self.layer}")


def key_label(row: int, col: int) -> str:
    spec = KEY_AT.get((row, col))
    return spec.default_label if spec else f"({row},{col})"


def combo_label(layer: int, row: int, col: int) -> str:
    """Human-readable physical combo for a key on a given layer."""
    label = key_label(row, col)
    if layer in FN_LAYERS:
        return f"Fn + {label}"
    return label


def find_led_shortcuts(layers: list[list[list[int]]]) -> list[LedShortcut]:
    """List every LED keycode present in the layers, ordered by LED_FUNCTIONS then layer."""
    order = {code: i for i, (code, _) in enumerate(LED_FUNCTIONS)}
    found: list[LedShortcut] = []
    for layer_idx, grid in enumerate(layers):
        for spec in ALL_KEYS:
            code = grid[spec.row][spec.col]
            if code in LED_CODES:
                found.append(
                    LedShortcut(
                        layer=layer_idx,
                        row=spec.row,
                        col=spec.col,
                        code=code,
                        combo=combo_label(layer_idx, spec.row, spec.col),
                        title=LED_TITLES[code],
                    )
                )
    found.sort(key=lambda s: (order[s.code], s.layer, s.row, s.col))
    return found


def missing_led_functions(layers: list[list[list[int]]], layer: int) -> list[int]:
    """LED codes that are not assigned anywhere on the given layer (or its base layer)."""
    present: set[int] = set()
    check = [layer]
    if layer in FN_LAYERS:
        check.append(FN_LAYERS[layer][0])
    for idx in check:
        if idx < len(layers):
            for spec in ALL_KEYS:
                present.add(layers[idx][spec.row][spec.col])
    return [code for code, _ in LED_FUNCTIONS if code not in present]


def free_keys(layers: list[list[list[int]]], target_layers: list[int]) -> list[tuple[int, int]]:
    """Physical keys that are empty (KC_NO / KC_TRNS) on every target layer.

    The Fn key itself (MO(x) on the base layer) is never returned.
    """
    result: list[tuple[int, int]] = []
    for spec in ALL_KEYS:
        ok = True
        for layer in target_layers:
            if layer >= len(layers):
                ok = False
                break
            if layers[layer][spec.row][spec.col] not in (KC_NO, KC_TRNS):
                ok = False
                break
            base = FN_LAYERS.get(layer, (layer, ""))[0]
            if base < len(layers) and keycode_name(layers[base][spec.row][spec.col]).startswith("MO("):
                ok = False
                break
        if ok:
            result.append((spec.row, spec.col))
    return result
