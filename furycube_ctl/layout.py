"""Exact 81-key ANSI physical layout for Furycube F75 Ultra (6x16 matrix, no knob)."""

from __future__ import annotations

from dataclasses import dataclass

MATRIX_ROWS = 6
MATRIX_COLS = 16


@dataclass(frozen=True)
class KeySpec:
    """One physical key slot mapped to its (row, col) matrix coordinate."""

    row: int
    col: int
    width: float
    x_gap: float
    default_label: str


# Verified directly against live Furycube F75 Ultra (258a:010c v10.04) Layer 0 & Layer 1 matrix dumps.
# Total width per row: 16.25u (15.0u main cluster + 0.25u gap + 1.0u right nav column).
LAYOUT_ROWS: list[list[KeySpec]] = [
    # Row 0 (15 keys): Esc, F1-F4, F5-F8, F9-F12, Del, Home
    [
        KeySpec(0, 0, 1.00, 0.00, "Esc"),
        KeySpec(0, 1, 1.00, 0.50, "F1"),
        KeySpec(0, 2, 1.00, 0.00, "F2"),
        KeySpec(0, 3, 1.00, 0.00, "F3"),
        KeySpec(0, 4, 1.00, 0.00, "F4"),
        KeySpec(0, 5, 1.00, 0.25, "F5"),
        KeySpec(0, 6, 1.00, 0.00, "F6"),
        KeySpec(0, 7, 1.00, 0.00, "F7"),
        KeySpec(0, 8, 1.00, 0.00, "F8"),
        KeySpec(0, 9, 1.00, 0.25, "F9"),
        KeySpec(0, 10, 1.00, 0.00, "F10"),
        KeySpec(0, 11, 1.00, 0.00, "F11"),
        KeySpec(0, 12, 1.00, 0.00, "F12"),
        KeySpec(0, 13, 1.00, 0.25, "Del"),
        KeySpec(0, 14, 1.00, 0.00, "Home"),
    ],
    # Row 1 (15 keys): `, 1..0, -, =, Bksp (2u), End
    [
        KeySpec(1, 0, 1.00, 0.00, "`"),
        KeySpec(1, 1, 1.00, 0.00, "1"),
        KeySpec(1, 2, 1.00, 0.00, "2"),
        KeySpec(1, 3, 1.00, 0.00, "3"),
        KeySpec(1, 4, 1.00, 0.00, "4"),
        KeySpec(1, 5, 1.00, 0.00, "5"),
        KeySpec(1, 6, 1.00, 0.00, "6"),
        KeySpec(1, 7, 1.00, 0.00, "7"),
        KeySpec(1, 8, 1.00, 0.00, "8"),
        KeySpec(1, 9, 1.00, 0.00, "9"),
        KeySpec(1, 10, 1.00, 0.00, "0"),
        KeySpec(1, 11, 1.00, 0.00, "-"),
        KeySpec(1, 12, 1.00, 0.00, "="),
        KeySpec(1, 13, 2.00, 0.00, "Bksp"),
        KeySpec(1, 14, 1.00, 0.25, "End"),
    ],
    # Row 2 (15 keys): Tab (1.5u), Q..], \ (1.5u), PgUp
    [
        KeySpec(2, 0, 1.50, 0.00, "Tab"),
        KeySpec(2, 1, 1.00, 0.00, "Q"),
        KeySpec(2, 2, 1.00, 0.00, "W"),
        KeySpec(2, 3, 1.00, 0.00, "E"),
        KeySpec(2, 4, 1.00, 0.00, "R"),
        KeySpec(2, 5, 1.00, 0.00, "T"),
        KeySpec(2, 6, 1.00, 0.00, "Y"),
        KeySpec(2, 7, 1.00, 0.00, "U"),
        KeySpec(2, 8, 1.00, 0.00, "I"),
        KeySpec(2, 9, 1.00, 0.00, "O"),
        KeySpec(2, 10, 1.00, 0.00, "P"),
        KeySpec(2, 11, 1.00, 0.00, "["),
        KeySpec(2, 12, 1.00, 0.00, "]"),
        KeySpec(2, 13, 1.50, 0.00, "\\"),
        KeySpec(2, 14, 1.00, 0.25, "PgUp"),
    ],
    # Row 3 (14 keys): Caps (1.75u), A..', Enter (2.25u), PgDn (col 12 unused ISO)
    [
        KeySpec(3, 0, 1.75, 0.00, "Caps"),
        KeySpec(3, 1, 1.00, 0.00, "A"),
        KeySpec(3, 2, 1.00, 0.00, "S"),
        KeySpec(3, 3, 1.00, 0.00, "D"),
        KeySpec(3, 4, 1.00, 0.00, "F"),
        KeySpec(3, 5, 1.00, 0.00, "G"),
        KeySpec(3, 6, 1.00, 0.00, "H"),
        KeySpec(3, 7, 1.00, 0.00, "J"),
        KeySpec(3, 8, 1.00, 0.00, "K"),
        KeySpec(3, 9, 1.00, 0.00, "L"),
        KeySpec(3, 10, 1.00, 0.00, ";"),
        KeySpec(3, 11, 1.00, 0.00, "'"),
        KeySpec(3, 13, 2.25, 0.00, "Enter"),
        KeySpec(3, 14, 1.00, 0.25, "PgDn"),
    ],
    # Row 4 (13 keys): LShift (2.25u), Z../, RShift (1.75u), Up (col 12 unused ISO)
    [
        KeySpec(4, 0, 2.25, 0.00, "LShift"),
        KeySpec(4, 1, 1.00, 0.00, "Z"),
        KeySpec(4, 2, 1.00, 0.00, "X"),
        KeySpec(4, 3, 1.00, 0.00, "C"),
        KeySpec(4, 4, 1.00, 0.00, "V"),
        KeySpec(4, 5, 1.00, 0.00, "B"),
        KeySpec(4, 6, 1.00, 0.00, "N"),
        KeySpec(4, 7, 1.00, 0.00, "M"),
        KeySpec(4, 8, 1.00, 0.00, ","),
        KeySpec(4, 9, 1.00, 0.00, "."),
        KeySpec(4, 10, 1.00, 0.00, "/"),
        KeySpec(4, 11, 1.75, 0.00, "RShift"),
        KeySpec(4, 13, 1.00, 0.25, "↑"),
    ],
    # Row 5 (9 keys): LCtrl, LWin, LAlt, Space (6.25u), Fn, RCtrl, Left, Down, Right
    [
        KeySpec(5, 0, 1.25, 0.00, "LCtrl"),
        KeySpec(5, 1, 1.25, 0.00, "LWin"),
        KeySpec(5, 2, 1.25, 0.00, "LAlt"),
        KeySpec(5, 5, 6.25, 0.00, "Space"),
        KeySpec(5, 8, 1.00, 0.00, "Fn"),
        KeySpec(5, 9, 1.00, 0.00, "RCtrl"),
        KeySpec(5, 10, 1.00, 1.25, "←"),
        KeySpec(5, 13, 1.00, 0.00, "↓"),
        KeySpec(5, 14, 1.00, 0.00, "→"),
    ],
]

ALL_KEYS: list[KeySpec] = [spec for row in LAYOUT_ROWS for spec in row]
KEY_AT: dict[tuple[int, int], KeySpec] = {(k.row, k.col): k for k in ALL_KEYS}

LAYER_NAMES: list[str] = [
    "Layer 0 — Windows",
    "Layer 1 — Windows Fn",
    "Layer 2 — macOS",
    "Layer 3 — macOS Fn",
]
