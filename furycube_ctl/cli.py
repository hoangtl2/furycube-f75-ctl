"""Command-line interface for Furycube F75 Ultra (status, battery, LED, keymap, backup/restore, GUI)."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .battery import get_battery_status
from .hid_transport import HidrawTransport, TransportError, discover_via_devices
from .keycodes import keycode_label, keycode_name, parse_keycode
from .layout import LAYER_NAMES, LAYOUT_ROWS
from .led_shortcuts import find_led_shortcuts, missing_led_functions
from .via_protocol import (
    EFFECT_NAMES,
    FurycubeViaClient,
    LightingWriteMode,
    RgbState,
    qmk_hsv_to_rgb,
    rgb_to_qmk_hsv,
)


def _open_client(device_path: str | None = None) -> tuple[HidrawTransport, FurycubeViaClient]:
    transport = HidrawTransport(device_path=device_path)
    transport.open()
    return transport, FurycubeViaClient(transport)


def _parse_hex_color(value: str) -> tuple[int, int]:
    s = value.strip().lstrip("#")
    if len(s) != 6:
        raise ValueError(f"Màu hex phải có dạng #RRGGBB, nhận {value!r}")
    r = int(s[0:2], 16)
    g = int(s[2:4], 16)
    b = int(s[4:6], 16)
    h, sat, _ = rgb_to_qmk_hsv(r, g, b)
    return h, sat


def _cmd_status(args: argparse.Namespace) -> int:
    devices = discover_via_devices(only_furycube=True)
    dev_info = devices[0] if devices else None
    battery = get_battery_status(dev_info)

    via_data: dict | None = None
    err_msg: str | None = None
    try:
        t, client = _open_client(args.device)
        try:
            rgb = client.get_rgb()
            via_data = {
                "protocol_version": client.get_protocol_version(),
                "layers": client.get_layer_count(),
                "macro_count": client.get_macro_count(),
                "macro_buffer_bytes": client.get_macro_buffer_size(),
                "rgb": asdict(rgb),
            }
            dev_info = t.info or dev_info
            battery = get_battery_status(dev_info)
        finally:
            t.close()
    except (TransportError, TimeoutError) as exc:
        err_msg = str(exc)

    payload = {
        "device": asdict(dev_info) if dev_info else None,
        "via": via_data,
        "battery": asdict(battery),
        "error": err_msg,
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0 if via_data else 1

    print(f"Furycube F75 Ultra Control v{__version__}")
    if dev_info:
        print(f"  Thiết bị : {dev_info.name} ({dev_info.vid_pid}) fw v{dev_info.bcd_device or '?'}")
        print(f"  Cổng HID : {dev_info.path} (accessible={dev_info.accessible})")
    else:
        print("  Thiết bị : Không tìm thấy (258a:010c / 0xFF60)")
    if via_data:
        rgb = via_data["rgb"]
        print(
            f"  VIA      : v{via_data['protocol_version']} | {via_data['layers']} layers | "
            f"{via_data['macro_count']} macros ({via_data['macro_buffer_bytes']} B)"
        )
        print(
            f"  LED RGB  : effect={rgb['effect']} | brightness={rgb['brightness']} | "
            f"speed={rgb['speed']} | hue={rgb['hue']} sat={rgb['sat']}"
        )
    elif err_msg:
        print(f"  VIA      : Lỗi ({err_msg})")
    bat_str = f"{battery.percent}%" if battery.percent is not None else "Không báo qua USB"
    print(f"  Pin      : {bat_str} [{battery.connection_mode}]")
    print(f"  Ghi chú  : {battery.note}")
    return 0 if via_data else 1


def _cmd_battery(args: argparse.Namespace) -> int:
    devices = discover_via_devices(only_furycube=True)
    status = get_battery_status(devices[0] if devices else None)
    if args.waybar:
        print(json.dumps(status.to_waybar_json(), ensure_ascii=False))
        return 0
    if args.json:
        print(json.dumps(asdict(status), indent=2, ensure_ascii=False))
        return 0
    if status.percent is not None:
        ch = " (Đang sạc)" if status.charging else ""
        print(f"Pin: {status.percent}%{ch} [{status.connection_mode}]")
    else:
        print(f"Chế độ: {status.connection_mode}")
    print(status.note)
    return 0


def _cmd_led(args: argparse.Namespace) -> int:
    t, client = _open_client(args.device)
    try:
        if args.led_action == "get":
            rgb = client.get_rgb()
            r, g, b = qmk_hsv_to_rgb(rgb.hue, rgb.sat, 255)
            if args.json:
                print(json.dumps({**asdict(rgb), "hex": f"#{r:02x}{g:02x}{b:02x}"}, indent=2))
            else:
                eff_label = EFFECT_NAMES.get(rgb.effect, f"{rgb.effect} — Hiệu ứng #{rgb.effect}")
                print(f"Effect    : {eff_label}")
                print(f"Brightness: {rgb.brightness}/255 ({round(rgb.brightness * 100 / 255)}%)")
                print(f"Speed     : {rgb.speed}")
                print(f"Color     : hue={rgb.hue}, sat={rgb.sat} (#{r:02x}{g:02x}{b:02x})")
            return 0

        # led set
        cur = client.get_rgb()
        if args.brightness is not None:
            cur.brightness = args.brightness
        if args.effect is not None:
            cur.effect = args.effect
        if args.speed is not None:
            cur.speed = args.speed
        if args.color is not None:
            cur.hue, cur.sat = _parse_hex_color(args.color)
        if args.hue is not None:
            cur.hue = args.hue
        if args.sat is not None:
            cur.sat = args.sat

        mode: LightingWriteMode = args.mode
        client.set_rgb(cur, mode=mode)
        if args.save:
            client.save_rgb(mode=mode)
        print(
            f"Đã gửi LED ({mode}{'+save' if args.save else ''}): "
            f"eff={cur.effect} bri={cur.brightness} spd={cur.speed} hue={cur.hue} sat={cur.sat}"
        )
        return 0
    finally:
        t.close()


def _cmd_led_shortcuts(args: argparse.Namespace) -> int:
    t, client = _open_client(args.device)
    try:
        layers = client.read_all_layers(min(client.get_layer_count(), 4))
    finally:
        t.close()
    shortcuts = find_led_shortcuts(layers)
    if args.json:
        print(
            json.dumps(
                [
                    {**asdict(sc), "code": f"0x{sc.code:04X}", "name": keycode_name(sc.code), "os": sc.os_label}
                    for sc in shortcuts
                ],
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    if not shortcuts:
        print("Không tìm thấy phím LED nào trong keymap.")
        return 0
    for sc in shortcuts:
        print(f"  [{sc.os_label}] {sc.combo:<14} {sc.title:<26} {keycode_name(sc.code)} (0x{sc.code:04X})")
    for layer in (1, 3):
        missing = missing_led_functions(layers, layer)
        if missing:
            names = ", ".join(keycode_name(c) for c in missing)
            print(f"  Chưa gán trên Layer {layer}: {names}")
    return 0


def _cmd_keymap(args: argparse.Namespace) -> int:
    t, client = _open_client(args.device)
    try:
        if args.keymap_action == "dump":
            layers = (
                [args.layer]
                if args.layer is not None
                else list(range(min(client.get_layer_count(), 4)))
            )
            if args.json:
                dump = {
                    f"layer_{idx}": [
                        {
                            "row": spec.row,
                            "col": spec.col,
                            "code": f"0x{grid[spec.row][spec.col]:04X}",
                            "name": keycode_name(grid[spec.row][spec.col]),
                        }
                        for row_specs in LAYOUT_ROWS
                        for spec in row_specs
                    ]
                    for idx in layers
                    for grid in [client.read_layer(idx)]
                }
                print(json.dumps(dump, indent=2, ensure_ascii=False))
                return 0

            for idx in layers:
                grid = client.read_layer(idx)
                print(f"=== {LAYER_NAMES[idx]} ===")
                for r_idx, row_specs in enumerate(LAYOUT_ROWS):
                    items = []
                    for spec in row_specs:
                        kc = grid[spec.row][spec.col]
                        items.append(f"({spec.row},{spec.col}):{keycode_label(kc)}[{kc:04x}]")
                    print(f"  Row {r_idx}: " + "  ".join(items))
            return 0

        # keymap set
        code = parse_keycode(args.keycode)
        client.set_keycode(args.layer, args.row, args.col, code)
        print(f"Đã gán L{args.layer} ({args.row},{args.col}) -> {keycode_name(code)} (0x{code:04X})")
        return 0
    finally:
        t.close()


def _cmd_backup(args: argparse.Namespace) -> int:
    t, client = _open_client(args.device)
    try:
        cfg = client.export_config()
    finally:
        t.close()
    out_path = Path(args.file)
    out_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Đã sao lưu cấu hình ra {out_path}")
    return 0


def _cmd_restore(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.file).read_text(encoding="utf-8"))
    t, client = _open_client(args.device)
    try:
        stats = client.import_config(data, apply_rgb=not args.no_rgb, save_rgb=args.save_rgb)
    finally:
        t.close()
    print(f"Đã khôi phục cấu hình: cập nhật {stats['keys_updated']} phím, {stats['macros_bytes']} bytes macro.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="furycube-f75-ctl",
        description="Điều khiển bàn phím Furycube F75 Ultra (VIA Raw HID) trên Linux",
        epilog="Chạy không tham số để mở giao diện đồ họa GTK4.",
    )
    parser.add_argument("-d", "--device", help="Đường dẫn thiết bị /dev/hidrawX (mặc định tự nhận)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=False, metavar="command")

    p_status = sub.add_parser("status", help="Xem thông tin thiết bị, firmware, LED và pin")
    p_status.add_argument("--json", action="store_true", help="Xuất JSON")
    p_status.set_defaults(func=_cmd_status)

    p_bat = sub.add_parser("battery", help="Kiểm tra trạng thái pin")
    p_bat.add_argument("--waybar", action="store_true", help="Xuất JSON cho Waybar/niri")
    p_bat.add_argument("--json", action="store_true", help="Xuất JSON chi tiết")
    p_bat.set_defaults(func=_cmd_battery)

    p_led = sub.add_parser("led", help="Đọc hoặc chỉnh đèn LED RGB")
    led_sub = p_led.add_subparsers(dest="led_action", required=True)
    p_led_get = led_sub.add_parser("get", help="Đọc trạng thái LED hiện tại")
    p_led_get.add_argument("--json", action="store_true")
    p_led_get.set_defaults(func=_cmd_led)

    p_led_sc = led_sub.add_parser("shortcuts", help="Liệt kê tổ hợp phím LED có trong keymap thật")
    p_led_sc.add_argument("--json", action="store_true")
    p_led_sc.set_defaults(func=_cmd_led_shortcuts)

    p_led_set = led_sub.add_parser("set", help="(Thử nghiệm) Gửi gói VIA LED — không tác dụng trên fw v10.04")
    p_led_set.add_argument("--brightness", type=int, help="Độ sáng (0-255)")
    p_led_set.add_argument("--effect", type=int, help="Mã hiệu ứng (0-24)")
    p_led_set.add_argument("--speed", type=int, help="Tốc độ (0-4)")
    p_led_set.add_argument("--hue", type=int, help="Hue (0-255)")
    p_led_set.add_argument("--sat", type=int, help="Saturation (0-255)")
    p_led_set.add_argument("--color", help="Màu hex #RRGGBB")
    p_led_set.add_argument("--mode", choices=["v9", "v11", "both"], default="both")
    p_led_set.add_argument("--save", action="store_true", help="Gửi lệnh lưu EEPROM")
    p_led_set.set_defaults(func=_cmd_led)

    p_km = sub.add_parser("keymap", help="Đọc hoặc remap phím theo layer")
    km_sub = p_km.add_subparsers(dest="keymap_action", required=True)
    p_km_dump = km_sub.add_parser("dump", help="In keymap hiện tại")
    p_km_dump.add_argument("--layer", type=int, choices=[0, 1, 2, 3])
    p_km_dump.add_argument("--json", action="store_true")
    p_km_dump.set_defaults(func=_cmd_keymap)

    p_km_set = km_sub.add_parser("set", help="Đổi một phím tại (layer, row, col)")
    p_km_set.add_argument("layer", type=int, choices=[0, 1, 2, 3])
    p_km_set.add_argument("row", type=int)
    p_km_set.add_argument("col", type=int)
    p_km_set.add_argument("keycode", help="Tên QMK (VD: KC_ESC, MO(1), FC_BATTERY) hoặc mã hex 0x0029")
    p_km_set.set_defaults(func=_cmd_keymap)

    p_bk = sub.add_parser("backup", help="Sao lưu toàn bộ cấu hình ra file JSON")
    p_bk.add_argument("file")
    p_bk.set_defaults(func=_cmd_backup)

    p_rs = sub.add_parser("restore", help="Khôi phục cấu hình từ file JSON")
    p_rs.add_argument("file")
    p_rs.add_argument("--no-rgb", action="store_true", help="Chỉ khôi phục keymap và macro")
    p_rs.add_argument("--save-rgb", action="store_true", help="Lưu LED vào EEPROM sau khi khôi phục")
    p_rs.set_defaults(func=_cmd_restore)

    p_gui = sub.add_parser("gui", help="Mở giao diện đồ họa GTK4")
    p_gui.add_argument("--smoke-test", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None or args.command == "gui":
        from .gui import main as gui_main

        return gui_main(["--smoke-test"] if getattr(args, "smoke_test", False) else [])

    try:
        return int(args.func(args))
    except (TransportError, TimeoutError, ValueError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
