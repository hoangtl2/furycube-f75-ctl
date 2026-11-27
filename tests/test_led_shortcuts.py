"""Unit tests for LED shortcut discovery / quick-assign helpers."""

from __future__ import annotations

import unittest

from furycube_ctl.led_shortcuts import (
    LED_CODES,
    find_led_shortcuts,
    free_keys,
    missing_led_functions,
)


def _blank(fill: int) -> list[list[int]]:
    return [[fill] * 16 for _ in range(6)]


def _sample_layers() -> list[list[list[int]]]:
    l0 = _blank(0x0004)  # every key = KC_A
    l0[5][8] = 0x5221  # Fn = MO(1)
    l1 = _blank(0x0001)  # transparent
    l1[3][14] = 0x7F06  # Fn + PgDn = RGB mode
    l1[2][14] = 0x7F07  # Fn + PgUp = RGB color
    l1[4][13] = 0x7F08  # Fn + Up = LED+
    l1[3][0] = 0x7F16  # Fn + Caps = White
    l2 = _blank(0x0004)
    l2[5][8] = 0x5223
    l3 = _blank(0x0001)
    l3[3][14] = 0x7F06
    return [l0, l1, l2, l3]


class LedShortcutTests(unittest.TestCase):
    def test_find_shortcuts_combo_labels(self) -> None:
        found = find_led_shortcuts(_sample_layers())
        combos = {(s.layer, s.combo, s.code) for s in found}
        self.assertIn((1, "Fn + PgDn", 0x7F06), combos)
        self.assertIn((1, "Fn + PgUp", 0x7F07), combos)
        self.assertIn((1, "Fn + ↑", 0x7F08), combos)
        self.assertIn((1, "Fn + Caps", 0x7F16), combos)
        self.assertIn((3, "Fn + PgDn", 0x7F06), combos)
        self.assertTrue(all(s.code in LED_CODES for s in found))
        # Ordered by LED_FUNCTIONS: RGB mode (0x7F06) before RGB color (0x7F07)
        self.assertLess(
            [s.code for s in found].index(0x7F06), [s.code for s in found].index(0x7F07)
        )

    def test_missing_functions(self) -> None:
        missing = missing_led_functions(_sample_layers(), 1)
        self.assertIn(0x7F0E, missing)  # RGB toggle not assigned
        self.assertNotIn(0x7F06, missing)
        self.assertIn(0x7F07, missing_led_functions(_sample_layers(), 3))

    def test_free_keys_excludes_used_and_fn(self) -> None:
        layers = _sample_layers()
        keys = free_keys(layers, [1])
        self.assertNotIn((3, 14), keys)  # used by RGB mode
        self.assertNotIn((5, 8), keys)  # Fn key itself
        self.assertIn((0, 1), keys)
        both = free_keys(layers, [1, 3])
        self.assertNotIn((3, 14), both)
        self.assertNotIn((2, 14), both)
        self.assertIn((0, 1), both)


if __name__ == "__main__":
    unittest.main()
