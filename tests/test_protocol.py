"""Unit tests for Furycube F75 Ultra VIA protocol, layout, keycodes, macros, and battery."""

from __future__ import annotations

import struct
import unittest

from furycube_ctl.keycodes import (
    KEYCODE_BY_CODE,
    keycode_kind,
    keycode_label,
    keycode_name,
    parse_keycode,
)
from furycube_ctl.layout import ALL_KEYS, KEY_AT, MATRIX_COLS, MATRIX_ROWS
from furycube_ctl.via_protocol import (
    CMD_CUSTOM_GET_VALUE,
    CMD_CUSTOM_SAVE,
    CMD_CUSTOM_SET_VALUE,
    CMD_DYNAMIC_KEYMAP_GET_BUFFER,
    CMD_DYNAMIC_KEYMAP_SET_KEYCODE,
    CMD_GET_LAYER_COUNT,
    CMD_GET_PROTOCOL_VERSION,
    CMD_MACRO_GET_BUFFER,
    CMD_MACRO_GET_BUFFER_SIZE,
    CMD_MACRO_GET_COUNT,
    CMD_MACRO_SET_BUFFER,
    LAYER_BYTES,
    FurycubeViaClient,
    RgbState,
    decode_macros,
    encode_macros,
    qmk_hsv_to_rgb,
    rgb_to_qmk_hsv,
)


class MockViaTransport:
    """In-memory VIA firmware simulator verifying packet boundaries and commands."""

    def __init__(self) -> None:
        self.sent: list[bytes] = []
        self.info = None
        self.keymap = bytearray(4 * LAYER_BYTES)
        # Seed recognizable keys per layer
        struct.pack_into(">H", self.keymap, 0, 0x0029)  # L0(0,0) = Esc
        struct.pack_into(">H", self.keymap, LAYER_BYTES + 0, 0x7F0F)  # L1(0,0) = FC_RESET
        struct.pack_into(">H", self.keymap, 2 * LAYER_BYTES + 0, 0x0029)
        struct.pack_into(">H", self.keymap, 3 * LAYER_BYTES + 0, 0x7F0F)
        self.macros = bytearray(512)
        self.v9_rgb = {0x80: [255], 0x81: [18], 0x82: [2], 0x83: [170, 239]}
        self.v11_rgb = {1: [255], 2: [18], 3: [2], 4: [170, 239]}
        self.saved_v9 = 0
        self.saved_v11 = 0

    def close(self) -> None:
        pass

    def xfer(self, payload: bytes, timeout: float = 0.35) -> bytes:
        assert 1 <= len(payload) <= 32
        padded = bytes(payload).ljust(32, b"\x00")
        self.sent.append(padded)
        cmd = padded[0]
        resp = bytearray(padded)

        if cmd == CMD_GET_PROTOCOL_VERSION:
            resp[1], resp[2] = 0x00, 0x0B
        elif cmd == CMD_GET_LAYER_COUNT:
            resp[1] = 4
        elif cmd == CMD_MACRO_GET_COUNT:
            resp[1] = 16
        elif cmd == CMD_MACRO_GET_BUFFER_SIZE:
            resp[1], resp[2] = 0x02, 0x00
        elif cmd == CMD_CUSTOM_GET_VALUE:
            vid = padded[1]
            if vid in self.v9_rgb:
                for i, b in enumerate(self.v9_rgb[vid]):
                    resp[2 + i] = b
        elif cmd == CMD_CUSTOM_SET_VALUE:
            if padded[1] == 0x03:
                vid = padded[2]
                self.v11_rgb[vid] = list(padded[3 : 5 if vid == 4 else 4])
            elif padded[1] in self.v9_rgb:
                vid = padded[1]
                self.v9_rgb[vid] = list(padded[2 : 4 if vid == 0x83 else 3])
        elif cmd == CMD_CUSTOM_SAVE:
            if padded[1] == 0x03:
                self.saved_v11 += 1
            else:
                self.saved_v9 += 1
        elif cmd == CMD_DYNAMIC_KEYMAP_GET_BUFFER:
            off = (padded[1] << 8) | padded[2]
            sz = padded[3]
            # Assert read never crosses a 192-byte layer boundary!
            assert (off // LAYER_BYTES) == ((off + sz - 1) // LAYER_BYTES), (
                f"Cross-layer read detected: off={off}, sz={sz}"
            )
            resp[4 : 4 + sz] = self.keymap[off : off + sz]
        elif cmd == CMD_DYNAMIC_KEYMAP_SET_KEYCODE:
            layer, row, col = padded[1], padded[2], padded[3]
            off = layer * LAYER_BYTES + (row * MATRIX_COLS + col) * 2
            self.keymap[off] = padded[4]
            self.keymap[off + 1] = padded[5]
        elif cmd == CMD_MACRO_GET_BUFFER:
            off = (padded[1] << 8) | padded[2]
            sz = padded[3]
            resp[4 : 4 + sz] = self.macros[off : off + sz]
        elif cmd == CMD_MACRO_SET_BUFFER:
            off = (padded[1] << 8) | padded[2]
            sz = padded[3]
            self.macros[off : off + sz] = padded[4 : 4 + sz]
        else:
            raise AssertionError(f"Unexpected VIA command 0x{cmd:02x}")

        return bytes(resp)


class TestFurycubeProtocol(unittest.TestCase):
    def setUp(self) -> None:
        self.transport = MockViaTransport()
        self.client = FurycubeViaClient(self.transport)

    def test_layout_81_unique_keys_within_6x16(self) -> None:
        self.assertEqual(len(ALL_KEYS), 81)
        self.assertEqual(len(KEY_AT), 81)
        for spec in ALL_KEYS:
            self.assertTrue(0 <= spec.row < MATRIX_ROWS)
            self.assertTrue(0 <= spec.col < MATRIX_COLS)

    def test_all_23_furycube_custom_keycodes(self) -> None:
        for code in range(0x7F00, 0x7F17):
            self.assertIn(code, KEYCODE_BY_CODE)
            self.assertEqual(keycode_kind(code), "furycube")
            name = keycode_name(code)
            self.assertEqual(parse_keycode(name), code)
        self.assertEqual(parse_keycode("MO(1)"), 0x5221)
        self.assertEqual(parse_keycode("KC_ESC"), 0x0029)
        self.assertEqual(parse_keycode("0x7F11"), 0x7F11)
        self.assertEqual(keycode_label(0x7F11), "Pin%")

    def test_rgb_get_set_save_and_hsv_roundtrip(self) -> None:
        rgb = self.client.get_rgb()
        self.assertEqual(rgb, RgbState(255, 18, 2, 170, 239))

        new_state = RgbState(brightness=120, effect=5, speed=3, hue=85, sat=255)
        self.client.set_rgb(new_state, mode="both")
        self.assertEqual(self.transport.v9_rgb[0x80], [120])
        self.assertEqual(self.transport.v9_rgb[0x81], [5])
        self.assertEqual(self.transport.v9_rgb[0x82], [3])
        self.assertEqual(self.transport.v9_rgb[0x83], [85, 255])
        self.assertEqual(self.transport.v11_rgb[1], [120])
        self.assertEqual(self.transport.v11_rgb[4], [85, 255])
        self.assertEqual(self.transport.saved_v9, 0)
        self.assertEqual(self.transport.saved_v11, 0)

        self.client.save_rgb(mode="both")
        self.assertEqual(self.transport.saved_v9, 1)
        self.assertEqual(self.transport.saved_v11, 1)

        r, g, b = qmk_hsv_to_rgb(85, 255, 255)
        h2, s2, _ = rgb_to_qmk_hsv(r, g, b)
        self.assertLessEqual(abs(h2 - 85), 1)
        self.assertEqual(s2, 255)

    def test_read_all_layers_never_crosses_boundary(self) -> None:
        layers = self.client.read_all_layers(4)
        self.assertEqual(len(layers), 4)
        self.assertEqual(layers[0][0][0], 0x0029)
        self.assertEqual(layers[1][0][0], 0x7F0F)

    def test_set_keycode_and_write_layer_diff(self) -> None:
        self.client.set_keycode(0, 0, 1, 0x003B)
        layers = self.client.read_all_layers(1)
        self.assertEqual(layers[0][0][1], 0x003B)

        grid = [row[:] for row in layers[0]]
        grid[1][14] = 0x7F11
        written = self.client.write_layer(0, grid, existing=layers[0], active_only=True)
        self.assertEqual(written, 1)
        self.assertEqual(self.client.read_layer(0)[1][14], 0x7F11)

    def test_macros_encode_decode_and_roundtrip(self) -> None:
        sample = ["hello", "world", "hex:010203"] + [""] * 13
        buf = encode_macros(sample, 16, 512)
        self.assertEqual(len(buf), 512)
        self.assertEqual(decode_macros(buf, 16), sample)

        self.client.write_macros(sample)
        self.assertEqual(self.client.read_macros(), sample)

        with self.assertRaises(ValueError):
            encode_macros(["a" * 510], 16, 512)

    def test_export_and_import_config(self) -> None:
        self.client.set_keycode(0, 0, 0, 0x0035)
        self.client.write_macros(["abc"] + [""] * 15)
        cfg = self.client.export_config()

        # Reset simulated keymap & macros then restore
        self.transport.keymap = bytearray(4 * LAYER_BYTES)
        self.transport.macros = bytearray(512)
        stats = self.client.import_config(cfg)
        self.assertGreaterEqual(stats["keys_updated"], 1)
        self.assertEqual(self.client.read_layer(0)[0][0], 0x0035)
        self.assertEqual(self.client.read_macros()[0], "abc")


if __name__ == "__main__":
    unittest.main()
