"""Native GTK4 + Libadwaita lightweight desktop GUI for Furycube F75 Ultra."""

from __future__ import annotations

import json
import sys
import threading
from pathlib import Path
from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import APP_ID, APP_NAME, __version__
from .battery import PowerStatus, get_battery_status
from .hid_transport import HidDeviceInfo, HidrawTransport, TransportError, discover_via_devices
from .keycodes import (
    KEYCODE_CATEGORIES,
    KEYCODE_DEFS,
    KeycodeDef,
    keycode_description,
    keycode_kind,
    keycode_label,
    keycode_name,
    parse_keycode,
)
from .layout import LAYER_NAMES, LAYOUT_ROWS, KeySpec
from .via_protocol import (
    EFFECT_NAMES,
    MAX_EFFECT_ID,
    MAX_SPEED_ID,
    FurycubeViaClient,
    LightingWriteMode,
    ProtocolError,
    RgbState,
    qmk_hsv_to_rgb,
    rgb_to_qmk_hsv,
)

CSS_STYLES = """
.status-pill-ok {
    background-color: alpha(@success_color, 0.16);
    color: @success_color;
    border-radius: 999px;
    padding: 3px 10px;
    font-weight: 700;
    font-size: 0.85em;
}
.status-pill-err {
    background-color: alpha(@error_color, 0.16);
    color: @error_color;
    border-radius: 999px;
    padding: 3px 10px;
    font-weight: 700;
    font-size: 0.85em;
}
.kb-board {
    background-color: alpha(@card_bg_color, 0.85);
    border: 1px solid alpha(@borders, 0.9);
    border-radius: 14px;
    padding: 12px;
}
button.keycap {
    min-height: 40px;
    min-width: 0px;
    padding: 2px 3px;
    border-radius: 7px;
    font-size: 0.80em;
    font-weight: 600;
    border: 1px solid alpha(@borders, 0.95);
    background-image: none;
    background-color: alpha(@window_bg_color, 0.9);
}
button.keycap:hover {
    border-color: @accent_bg_color;
    background-color: alpha(@accent_bg_color, 0.15);
}
button.keycap.keycap-selected {
    border: 2px solid @accent_bg_color;
    background-color: alpha(@accent_bg_color, 0.24);
}
button.keycap.keycap-mod {
    background-color: alpha(@card_shade_color, 0.35);
}
button.keycap.keycap-furycube {
    background-color: alpha(@accent_bg_color, 0.16);
    color: @accent_color;
}
button.keycap.keycap-layer {
    background-color: alpha(@warning_color, 0.18);
}
button.keycap.keycap-macro {
    background-color: alpha(@success_color, 0.18);
}
button.keycap.keycap-trns,
button.keycap.keycap-empty {
    opacity: 0.55;
}
.rgb-swatch {
    border-radius: 999px;
    border: 1px solid alpha(@borders, 1.0);
    min-width: 24px;
    min-height: 24px;
}
.mono {
    font-family: monospace;
}
"""


class FurycubeWindow(Adw.ApplicationWindow):
    """Main Libadwaita window with LED RGB, 4-Layer Keymap, and Macro/Device tabs."""

    def __init__(self, app: Adw.Application, smoke_test: bool = False) -> None:
        super().__init__(application=app, title=APP_NAME)
        self.set_default_size(980, 690)
        self.set_size_request(760, 560)

        self._smoke_test = smoke_test
        self._transport = HidrawTransport()
        self._client = FurycubeViaClient(self._transport)
        self._device_info: HidDeviceInfo | None = None
        self._proto_version: int = 0
        self._layer_count: int = 4
        self._macro_count: int = 16
        self._macro_buf_size: int = 512

        self._rgb_state = RgbState()
        self._layers: list[list[list[int]]] = [[[0] * 16 for _ in range(6)] for _ in range(4)]
        self._macros: list[str] = [""] * 16
        self._current_layer = 0
        self._selected_coord: tuple[int, int] = (0, 0)
        self._key_buttons: dict[tuple[int, int], Gtk.Button] = {}

        self._suppress_rgb_signals = False
        self._rgb_debounce_id: int = 0
        self._write_mode: LightingWriteMode = "both"

        self._build_ui()
        self.refresh_all_async(initial=True)

        if self._smoke_test:
            GLib.timeout_add(1400, self._on_smoke_timeout)

    def _on_smoke_timeout(self) -> bool:
        app = self.get_application()
        if app is not None:
            app.quit()
        return GLib.SOURCE_REMOVE

    # ---------------- UI Construction ----------------

    def _build_ui(self) -> None:
        self._toast_overlay = Adw.ToastOverlay()
        self.set_content(self._toast_overlay)

        root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self._toast_overlay.set_child(root_box)

        header = Adw.HeaderBar()
        root_box.append(header)

        self._stack = Adw.ViewStack()
        self._stack.set_vexpand(True)

        switcher = Adw.ViewSwitcher()
        switcher.set_stack(self._stack)
        switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        self._status_label = Gtk.Label(label="Đang kiểm tra...")
        self._status_label.add_css_class("status-pill-err")
        header.pack_start(self._status_label)

        refresh_btn = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Kết nối lại & Đọc lại dữ liệu")
        refresh_btn.connect("clicked", lambda *_: self.refresh_all_async(initial=False))
        header.pack_end(refresh_btn)

        # Tabs
        rgb_page = self._build_rgb_tab()
        keymap_page = self._build_keymap_tab()
        device_page = self._build_device_macro_tab()

        self._stack.add_titled_with_icon(rgb_page, "rgb", "Đèn LED RGB", "weather-clear-symbolic")
        self._stack.add_titled_with_icon(keymap_page, "keymap", "Keymap (4 Layer)", "input-keyboard-symbolic")
        self._stack.add_titled_with_icon(device_page, "device", "Macro & Thiết bị", "battery-good-symbolic")

        root_box.append(self._stack)

    def _build_rgb_tab(self) -> Gtk.Widget:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        banner = Adw.Banner(
            title=(
                "Lưu ý firmware VIA v10.04: probe tự động ghi nhận lệnh 0x07 không làm thay đổi "
                "giá trị đọc về 0x08. Hãy thử chỉnh để kiểm tra đèn vật lý, hoặc nhấn Fn + ↑/↓/PgDn rồi bấm Đọc lại."
            )
        )
        banner.set_revealed(True)
        outer.append(banner)

        clamp = Adw.Clamp(maximum_size=760)
        clamp.set_margin_top(16)
        clamp.set_margin_bottom(18)
        clamp.set_margin_start(18)
        clamp.set_margin_end(18)

        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_child(clamp)
        outer.append(scroll)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        clamp.set_child(content)

        # Preview card
        preview_group = Adw.PreferencesGroup(title="Trạng thái LED hiện tại")
        content.append(preview_group)

        preview_row = Adw.ActionRow(title="Màu &amp; Chế độ đang chọn", subtitle="Cập nhật trực tiếp lên RAM bàn phím")
        self._rgb_swatch_css = Gtk.CssProvider()
        self._rgb_swatch = Gtk.Box()
        self._rgb_swatch.add_css_class("rgb-swatch")
        self._rgb_swatch.get_style_context().add_provider(
            self._rgb_swatch_css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self._rgb_swatch.set_valign(Gtk.Align.CENTER)
        self._rgb_summary_lbl = Gtk.Label(label="--")
        self._rgb_summary_lbl.add_css_class("dim-label")
        self._rgb_summary_lbl.add_css_class("mono")
        preview_row.add_suffix(self._rgb_summary_lbl)
        preview_row.add_suffix(self._rgb_swatch)
        preview_group.add(preview_row)

        # Controls group
        ctrl_group = Adw.PreferencesGroup(title="Điều khiển ánh sáng")
        content.append(ctrl_group)

        # Effect dropdown
        effect_names = [EFFECT_NAMES.get(i, f"{i} — Hiệu ứng #{i}") for i in range(MAX_EFFECT_ID + 1)]
        self._effect_row = Adw.ComboRow(title="Hiệu ứng LED (Effect)")
        self._effect_row.set_model(Gtk.StringList.new(effect_names))
        self._effect_row.connect("notify::selected", self._on_rgb_control_changed)
        ctrl_group.add(self._effect_row)

        # Brightness slider
        self._bri_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 255, 1)
        self._bri_scale.set_hexpand(True)
        self._bri_scale.set_size_request(240, -1)
        self._bri_scale.set_draw_value(False)
        self._bri_val_lbl = Gtk.Label(label="100%")
        self._bri_val_lbl.set_width_chars(9)
        self._bri_val_lbl.add_css_class("mono")
        self._bri_scale.connect("value-changed", self._on_rgb_control_changed)
        bri_row = Adw.ActionRow(title="Độ sáng (Brightness)")
        bri_row.add_suffix(self._bri_scale)
        bri_row.add_suffix(self._bri_val_lbl)
        ctrl_group.add(bri_row)

        # Speed slider
        self._spd_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, MAX_SPEED_ID, 1)
        self._spd_scale.set_hexpand(True)
        self._spd_scale.set_size_request(240, -1)
        self._spd_scale.set_draw_value(False)
        self._spd_scale.set_round_digits(0)
        for mark in range(MAX_SPEED_ID + 1):
            self._spd_scale.add_mark(mark, Gtk.PositionType.BOTTOM, None)
        self._spd_val_lbl = Gtk.Label(label="2")
        self._spd_val_lbl.set_width_chars(9)
        self._spd_val_lbl.add_css_class("mono")
        self._spd_scale.connect("value-changed", self._on_rgb_control_changed)
        spd_row = Adw.ActionRow(title="Tốc độ hiệu ứng (Speed)")
        spd_row.add_suffix(self._spd_scale)
        spd_row.add_suffix(self._spd_val_lbl)
        ctrl_group.add(spd_row)

        # Color picker + Hue / Sat
        color_row = Adw.ActionRow(title="Bộ chọn màu (Color Picker)")
        dialog = Gtk.ColorDialog(title="Chọn màu LED RGB", with_alpha=False)
        self._color_btn = Gtk.ColorDialogButton(dialog=dialog)
        self._color_btn.set_valign(Gtk.Align.CENTER)
        self._color_btn.connect("notify::rgba", self._on_color_dialog_picked)
        color_row.add_suffix(self._color_btn)
        ctrl_group.add(color_row)

        self._hue_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 255, 1)
        self._hue_scale.set_hexpand(True)
        self._hue_scale.set_size_request(240, -1)
        self._hue_scale.set_draw_value(False)
        self._hue_val_lbl = Gtk.Label(label="170")
        self._hue_val_lbl.set_width_chars(9)
        self._hue_val_lbl.add_css_class("mono")
        self._hue_scale.connect("value-changed", self._on_rgb_control_changed)
        hue_row = Adw.ActionRow(title="Sắc độ (Hue 0–255)")
        hue_row.add_suffix(self._hue_scale)
        hue_row.add_suffix(self._hue_val_lbl)
        ctrl_group.add(hue_row)

        self._sat_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 255, 1)
        self._sat_scale.set_hexpand(True)
        self._sat_scale.set_size_request(240, -1)
        self._sat_scale.set_draw_value(False)
        self._sat_val_lbl = Gtk.Label(label="239")
        self._sat_val_lbl.set_width_chars(9)
        self._sat_val_lbl.add_css_class("mono")
        self._sat_scale.connect("value-changed", self._on_rgb_control_changed)
        sat_row = Adw.ActionRow(title="Độ bão hòa (Saturation 0–255)")
        sat_row.add_suffix(self._sat_scale)
        sat_row.add_suffix(self._sat_val_lbl)
        ctrl_group.add(sat_row)

        # Quick presets
        preset_group = Adw.PreferencesGroup(title="Màu nhanh (Presets)")
        content.append(preset_group)
        preset_flow = Gtk.FlowBox()
        preset_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        preset_flow.set_column_spacing(6)
        preset_flow.set_row_spacing(6)
        presets = [
            ("Trắng", 255, 0, 255),
            ("Đỏ", 0, 255, 255),
            ("Cam", 21, 255, 255),
            ("Vàng", 43, 255, 255),
            ("Xanh lá", 85, 255, 255),
            ("Cyan", 128, 255, 255),
            ("Xanh dương", 170, 255, 255),
            ("Tím", 195, 255, 255),
            ("Hồng", 230, 255, 255),
            ("Tắt LED", 0, 0, 0),
        ]
        for label, h, s, b in presets:
            btn = Gtk.Button(label=label)
            btn.connect("clicked", lambda _w, hue=h, sat=s, bri=b: self._apply_preset(hue, sat, bri))
            preset_flow.append(btn)
        preset_group.add(preset_flow)

        # Advanced protocol mode expander
        adv_group = Adw.PreferencesGroup()
        content.append(adv_group)
        exp = Adw.ExpanderRow(title="Tùy chọn giao thức ghi (Nâng cao)")
        mode_row = Adw.ComboRow(title="Định dạng gói VIA gửi đi")
        mode_row.set_model(
            Gtk.StringList.new(
                [
                    "Cả hai (VIA v9 + VIA v11)",
                    "Chỉ VIA v9 (0x80..0x83)",
                    "Chỉ VIA v11 (Channel 3)",
                ]
            )
        )
        mode_row.connect("notify::selected", self._on_write_mode_changed)
        exp.add_row(mode_row)
        adv_group.add(exp)

        # Bottom buttons
        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_box.set_halign(Gtk.Align.END)
        read_btn = Gtk.Button(label="Đọc lại từ phím")
        read_btn.connect("clicked", lambda *_: self._reload_rgb_async())
        save_btn = Gtk.Button(label="Lưu vào phím (EEPROM)")
        save_btn.add_css_class("suggested-action")
        save_btn.connect("clicked", lambda *_: self._save_rgb_async())
        btn_box.append(read_btn)
        btn_box.append(save_btn)
        content.append(btn_box)

        return outer

    def _build_keymap_tab(self) -> Gtk.Widget:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        outer.set_margin_top(12)
        outer.set_margin_bottom(12)
        outer.set_margin_start(14)
        outer.set_margin_end(14)

        # Top toolbar: Layer buttons + Backup/Restore
        top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        outer.append(top_bar)

        layer_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        layer_box.add_css_class("linked")
        self._layer_btns: list[Gtk.ToggleButton] = []
        short_layers = ["L0: Win", "L1: Win Fn", "L2: Mac", "L3: Mac Fn"]
        first_btn: Gtk.ToggleButton | None = None
        for idx, title in enumerate(short_layers):
            btn = Gtk.ToggleButton(label=title)
            if first_btn is None:
                first_btn = btn
                btn.set_active(True)
            else:
                btn.set_group(first_btn)
            btn.connect("toggled", self._on_layer_toggled, idx)
            layer_box.append(btn)
            self._layer_btns.append(btn)
        top_bar.append(layer_box)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        top_bar.append(spacer)

        backup_btn = Gtk.Button(label="Sao lưu JSON", icon_name="document-save-symbolic")
        backup_btn.connect("clicked", lambda *_: self._on_backup_clicked())
        restore_btn = Gtk.Button(label="Khôi phục JSON", icon_name="document-open-symbolic")
        restore_btn.connect("clicked", lambda *_: self._on_restore_clicked())
        top_bar.append(backup_btn)
        top_bar.append(restore_btn)

        # Visual 81-key keyboard board
        board_scroll = Gtk.ScrolledWindow()
        board_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        board_scroll.set_hexpand(True)
        outer.append(board_scroll)

        board_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        board_box.add_css_class("kb-board")
        board_box.set_halign(Gtk.Align.CENTER)
        board_scroll.set_child(board_box)

        unit_px = 46
        gap_px = 4
        for row_specs in LAYOUT_ROWS:
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=gap_px)
            board_box.append(row_box)
            for spec in row_specs:
                w_px = round(spec.width * unit_px + max(0.0, spec.width - 1.0) * gap_px)
                btn = Gtk.Button(label=spec.default_label)
                btn.add_css_class("keycap")
                btn.set_size_request(w_px, 40)
                if spec.x_gap > 0:
                    btn.set_margin_start(round(spec.x_gap * (unit_px + gap_px)))
                lbl_widget = btn.get_child()
                if isinstance(lbl_widget, Gtk.Label):
                    lbl_widget.set_ellipsize(Pango.EllipsizeMode.END)
                    lbl_widget.set_max_width_chars(8)
                btn.connect("clicked", self._on_key_clicked, spec.row, spec.col)
                row_box.append(btn)
                self._key_buttons[(spec.row, spec.col)] = btn

        # Bottom Inspector + Searchable Keycode Picker
        inspector_frame = Gtk.Frame()
        inspector_frame.set_vexpand(True)
        outer.append(inspector_frame)

        insp_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        insp_box.set_margin_top(10)
        insp_box.set_margin_bottom(10)
        insp_box.set_margin_start(12)
        insp_box.set_margin_end(12)
        inspector_frame.set_child(insp_box)

        # Selected key summary + raw entry + Apply
        sel_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        insp_box.append(sel_row)

        self._sel_info_lbl = Gtk.Label(label="Chọn một phím trên sơ đồ để đổi chức năng")
        self._sel_info_lbl.set_xalign(0.0)
        self._sel_info_lbl.set_hexpand(True)
        sel_row.append(self._sel_info_lbl)

        self._raw_kc_entry = Gtk.Entry()
        self._raw_kc_entry.set_placeholder_text("VD: KC_ESC, MO(1), FC_BATTERY, 0x0029")
        self._raw_kc_entry.set_width_chars(24)
        self._raw_kc_entry.add_css_class("mono")
        self._raw_kc_entry.connect("activate", lambda *_: self._apply_selected_keycode())
        sel_row.append(self._raw_kc_entry)

        apply_btn = Gtk.Button(label="Áp dụng phím")
        apply_btn.add_css_class("suggested-action")
        apply_btn.connect("clicked", lambda *_: self._apply_selected_keycode())
        sel_row.append(apply_btn)

        # Filter bar
        filter_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        insp_box.append(filter_row)

        self._kc_search = Gtk.SearchEntry(placeholder_text="Tìm kiếm phím (VD: Vol+, BT1, F12, Space, Pin...)...")
        self._kc_search.set_hexpand(True)
        self._kc_search.connect("search-changed", lambda *_: self._populate_keycode_picker())
        filter_row.append(self._kc_search)

        cats = ["Tất cả"] + list(KEYCODE_CATEGORIES.keys())
        self._kc_cat_dropdown = Gtk.DropDown.new_from_strings(cats)
        self._kc_cat_dropdown.connect("notify::selected", lambda *_: self._populate_keycode_picker())
        filter_row.append(self._kc_cat_dropdown)

        # Keycode picker grid inside scrolled window
        picker_scroll = Gtk.ScrolledWindow()
        picker_scroll.set_vexpand(True)
        picker_scroll.set_min_content_height(130)
        insp_box.append(picker_scroll)

        self._kc_flow = Gtk.FlowBox()
        self._kc_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self._kc_flow.set_column_spacing(6)
        self._kc_flow.set_row_spacing(6)
        self._kc_flow.set_valign(Gtk.Align.START)
        picker_scroll.set_child(self._kc_flow)

        self._populate_keycode_picker()
        self._select_key(0, 0)
        return outer

    def _build_device_macro_tab(self) -> Gtk.Widget:
        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)

        clamp = Adw.Clamp(maximum_size=780)
        clamp.set_margin_top(16)
        clamp.set_margin_bottom(18)
        clamp.set_margin_start(18)
        clamp.set_margin_end(18)
        scroll.set_child(clamp)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        clamp.set_child(content)

        # Device & Battery section
        dev_group = Adw.PreferencesGroup(title="Thông tin thiết bị &amp; Pin")
        content.append(dev_group)

        self._dev_model_row = Adw.ActionRow(title="Thiết bị &amp; VID:PID", subtitle="Đang tìm...")
        self._dev_fw_row = Adw.ActionRow(title="Firmware &amp; Giao thức VIA", subtitle="--")
        self._dev_hid_row = Adw.ActionRow(title="Cổng HID Linux", subtitle="--")
        self._bat_row = Adw.ActionRow(title="Trạng thái Pin", subtitle="--")
        for row in (self._dev_model_row, self._dev_fw_row, self._dev_hid_row, self._bat_row):
            row.set_use_markup(False)
        self._dev_model_row.set_title("Thiết bị & VID:PID")
        self._dev_fw_row.set_title("Firmware & Giao thức VIA")

        bat_refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Kiểm tra lại pin")
        bat_refresh.set_valign(Gtk.Align.CENTER)
        bat_refresh.connect("clicked", lambda *_: self._refresh_battery_only())
        self._bat_row.add_suffix(bat_refresh)

        dev_group.add(self._dev_model_row)
        dev_group.add(self._dev_fw_row)
        dev_group.add(self._dev_hid_row)
        dev_group.add(self._bat_row)

        # Macro editor section
        macro_group = Adw.PreferencesGroup(
            title="Quản lý Macro (16 slot / 512 bytes)",
            description="Gán M0–M15 cho phím trong tab Keymap rồi nhập chuỗi ký tự hoặc hex:... tại đây.",
        )
        content.append(macro_group)

        usage_row = Adw.ActionRow(title="Dung lượng bộ nhớ Macro đã dùng")
        self._macro_prog = Gtk.ProgressBar()
        self._macro_prog.set_valign(Gtk.Align.CENTER)
        self._macro_prog.set_size_request(200, -1)
        self._macro_bytes_lbl = Gtk.Label(label="0 / 512 B")
        self._macro_bytes_lbl.add_css_class("mono")
        usage_row.add_suffix(self._macro_prog)
        usage_row.add_suffix(self._macro_bytes_lbl)
        macro_group.add(usage_row)

        self._macro_entries: list[Gtk.Entry] = []
        for i in range(16):
            row = Adw.ActionRow(title=f"Macro M{i}")
            entry = Gtk.Entry(placeholder_text="Chuỗi text (hoặc hex:...)")
            entry.set_hexpand(True)
            entry.set_valign(Gtk.Align.CENTER)
            entry.set_width_chars(34)
            entry.connect("changed", lambda *_: self._update_macro_usage())
            row.add_suffix(entry)
            macro_group.add(row)
            self._macro_entries.append(entry)

        macro_btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        macro_btn_box.set_halign(Gtk.Align.END)
        m_reload = Gtk.Button(label="Đọc lại Macro")
        m_reload.connect("clicked", lambda *_: self._reload_macros_async())
        m_save = Gtk.Button(label="Ghi Macro vào phím")
        m_save.add_css_class("suggested-action")
        m_save.connect("clicked", lambda *_: self._save_macros_async())
        macro_btn_box.append(m_reload)
        macro_btn_box.append(m_save)
        content.append(macro_btn_box)

        return scroll

    # ---------------- Background Worker & Toast ----------------

    def _run_bg(self, fn: Callable[[], object], on_done: Callable[[object], None]) -> None:
        def worker() -> None:
            try:
                res = fn()
                GLib.idle_add(lambda r=res: on_done(r) or False)
            except Exception as exc:  # noqa: BLE001
                GLib.idle_add(lambda e=exc: self._handle_error(e) or False)

        threading.Thread(target=worker, daemon=True).start()

    def _toast(self, msg: str) -> None:
        self._toast_overlay.add_toast(Adw.Toast.new(msg))

    def _handle_error(self, exc: Exception) -> None:
        if isinstance(exc, (TransportError, TimeoutError)):
            self._set_connected_status(False, None)
        self._toast(f"Lỗi: {exc}")

    def _set_connected_status(self, connected: bool, info: HidDeviceInfo | None) -> None:
        self._status_label.remove_css_class("status-pill-ok")
        self._status_label.remove_css_class("status-pill-err")
        if connected and info is not None:
            self._status_label.set_label(f"Đã kết nối • {info.vid_pid}")
            self._status_label.add_css_class("status-pill-ok")
        else:
            self._status_label.set_label("Chưa kết nối")
            self._status_label.add_css_class("status-pill-err")

    # ---------------- Full Refresh ----------------

    def refresh_all_async(self, initial: bool = False) -> None:
        def task() -> dict:
            info = self._transport.reconnect()
            proto = self._client.get_protocol_version()
            layer_cnt = self._client.get_layer_count()
            macro_cnt = self._client.get_macro_count()
            macro_buf_sz = self._client.get_macro_buffer_size()
            rgb = self._client.get_rgb()
            layers = self._client.read_all_layers(min(layer_cnt, 4))
            macros = self._client.read_macros()
            bat = get_battery_status(info)
            return {
                "info": info,
                "proto": proto,
                "layer_cnt": layer_cnt,
                "macro_cnt": macro_cnt,
                "macro_buf_sz": macro_buf_sz,
                "rgb": rgb,
                "layers": layers,
                "macros": macros,
                "bat": bat,
            }

        def done(res: dict) -> None:
            self._device_info = res["info"]
            self._proto_version = res["proto"]
            self._layer_count = res["layer_cnt"]
            self._macro_count = res["macro_cnt"]
            self._macro_buf_size = res["macro_buf_sz"]
            self._rgb_state = res["rgb"]
            self._layers = res["layers"]
            self._macros = res["macros"]

            self._set_connected_status(True, self._device_info)
            self._apply_rgb_to_widgets(self._rgb_state)
            self._refresh_keymap_buttons()
            self._update_selected_key_inspector()
            self._apply_device_info_widgets(res["bat"])
            self._apply_macros_to_widgets()
            if not initial:
                self._toast("Đã tải lại toàn bộ cấu hình từ bàn phím")

        def worker() -> None:
            try:
                res = task()
                GLib.idle_add(lambda r=res: done(r) or False)
            except Exception as exc:  # noqa: BLE001
                devices = discover_via_devices(only_furycube=True)
                bat = get_battery_status(None)
                GLib.idle_add(lambda e=exc, d=devices, b=bat: self._on_connect_failed(e, d, b) or False)

        threading.Thread(target=worker, daemon=True).start()

    def _on_connect_failed(self, exc: Exception, devices: list[HidDeviceInfo], bat: PowerStatus) -> None:
        self._set_connected_status(False, None)
        self._dev_model_row.set_subtitle("Không tìm thấy Furycube F75 Ultra (258a:010c)")
        if devices and not devices[0].accessible:
            self._dev_hid_row.set_subtitle(
                f"{devices[0].path} thiếu quyền ({devices[0].error}). Hãy kiểm tra /etc/udev/rules.d/99-furycube-f75.rules"
            )
        else:
            self._dev_hid_row.set_subtitle(str(exc))
        self._dev_fw_row.set_subtitle("--")
        self._update_battery_row(bat)
        self._toast(f"Chưa kết nối được bàn phím: {exc}")

    # ---------------- RGB Handlers ----------------

    def _apply_rgb_to_widgets(self, state: RgbState) -> None:
        self._suppress_rgb_signals = True
        try:
            eff_idx = max(0, min(MAX_EFFECT_ID, state.effect))
            self._effect_row.set_selected(eff_idx)
            self._bri_scale.set_value(state.brightness)
            self._spd_scale.set_value(min(MAX_SPEED_ID, state.speed))
            self._hue_scale.set_value(state.hue)
            self._sat_scale.set_value(state.sat)

            r, g, b = qmk_hsv_to_rgb(state.hue, state.sat, 255)
            rgba = Gdk.RGBA()
            rgba.red, rgba.green, rgba.blue, rgba.alpha = r / 255.0, g / 255.0, b / 255.0, 1.0
            self._color_btn.set_rgba(rgba)
            self._update_rgb_labels(state)
        finally:
            self._suppress_rgb_signals = False

    def _update_rgb_labels(self, state: RgbState) -> None:
        pct = round(state.brightness * 100 / 255)
        self._bri_val_lbl.set_text(f"{state.brightness:3d} ({pct}%)")
        self._spd_val_lbl.set_text(f"{state.speed}")
        self._hue_val_lbl.set_text(f"{state.hue}")
        self._sat_val_lbl.set_text(f"{state.sat}")

        r, g, b = qmk_hsv_to_rgb(state.hue, state.sat, max(40, state.brightness))
        self._rgb_swatch_css.load_from_string(
            f".rgb-swatch {{ background-color: rgb({r}, {g}, {b}); }}"
        )
        self._rgb_summary_lbl.set_text(
            f"Eff={state.effect} | Bri={state.brightness} | Spd={state.speed} | HSV=({state.hue},{state.sat})"
        )

    def _read_rgb_from_widgets(self) -> RgbState:
        return RgbState(
            effect=int(self._effect_row.get_selected()),
            brightness=int(round(self._bri_scale.get_value())),
            speed=int(round(self._spd_scale.get_value())),
            hue=int(round(self._hue_scale.get_value())),
            sat=int(round(self._sat_scale.get_value())),
        ).clamp()

    def _on_color_dialog_picked(self, *_args: object) -> None:
        if self._suppress_rgb_signals:
            return
        rgba = self._color_btn.get_rgba()
        h, s, _ = rgb_to_qmk_hsv(
            round(rgba.red * 255),
            round(rgba.green * 255),
            round(rgba.blue * 255),
        )
        self._suppress_rgb_signals = True
        try:
            self._hue_scale.set_value(h)
            self._sat_scale.set_value(s)
        finally:
            self._suppress_rgb_signals = False
        self._on_rgb_control_changed()

    def _on_rgb_control_changed(self, *_args: object) -> None:
        if self._suppress_rgb_signals:
            return
        state = self._read_rgb_from_widgets()
        self._rgb_state = state

        r, g, b = qmk_hsv_to_rgb(state.hue, state.sat, 255)
        rgba = Gdk.RGBA()
        rgba.red, rgba.green, rgba.blue, rgba.alpha = r / 255.0, g / 255.0, b / 255.0, 1.0
        self._suppress_rgb_signals = True
        try:
            self._color_btn.set_rgba(rgba)
        finally:
            self._suppress_rgb_signals = False
        self._update_rgb_labels(state)

        if self._rgb_debounce_id:
            GLib.source_remove(self._rgb_debounce_id)
        self._rgb_debounce_id = GLib.timeout_add(70, self._flush_rgb_debounced)

    def _flush_rgb_debounced(self) -> bool:
        self._rgb_debounce_id = 0
        state = self._rgb_state
        mode = self._write_mode
        if not self._transport.is_open:
            return GLib.SOURCE_REMOVE
        self._run_bg(lambda: self._client.set_rgb(state, mode=mode), lambda _r: None)
        return GLib.SOURCE_REMOVE

    def _apply_preset(self, hue: int, sat: int, bri: int) -> None:
        cur = self._read_rgb_from_widgets()
        cur.hue = hue
        cur.sat = sat
        cur.brightness = bri
        self._rgb_state = cur
        self._apply_rgb_to_widgets(cur)
        mode = self._write_mode
        self._run_bg(
            lambda: self._client.set_rgb(cur, mode=mode),
            lambda _r: self._toast("Đã gửi màu LED xuống RAM bàn phím"),
        )

    def _on_write_mode_changed(self, combo: Adw.ComboRow, _pspec: object) -> None:
        idx = combo.get_selected()
        self._write_mode = ("both", "v9", "v11")[idx] if idx < 3 else "both"

    def _reload_rgb_async(self) -> None:
        self._run_bg(
            self._client.get_rgb,
            lambda rgb: (
                setattr(self, "_rgb_state", rgb),
                self._apply_rgb_to_widgets(rgb),
                self._toast("Đã đọc lại thông số LED từ bàn phím"),
            ),
        )

    def _save_rgb_async(self) -> None:
        state = self._read_rgb_from_widgets()
        mode = self._write_mode

        def work() -> None:
            self._client.set_rgb(state, mode=mode)
            self._client.save_rgb(mode=mode)

        self._run_bg(work, lambda _r: self._toast("Đã gửi lệnh lưu LED vào EEPROM bàn phím"))

    # ---------------- Keymap Handlers ----------------

    def _on_layer_toggled(self, btn: Gtk.ToggleButton, layer_idx: int) -> None:
        if btn.get_active():
            self._current_layer = layer_idx
            self._refresh_keymap_buttons()
            self._update_selected_key_inspector()

    def _refresh_keymap_buttons(self) -> None:
        if self._current_layer >= len(self._layers):
            return
        grid = self._layers[self._current_layer]
        kind_classes = ("keycap-normal", "keycap-mod", "keycap-furycube", "keycap-layer", "keycap-macro", "keycap-trns", "keycap-empty")
        for (r, c), btn in self._key_buttons.items():
            code = grid[r][c]
            btn.set_label(keycode_label(code))
            btn.set_tooltip_text(f"L{self._current_layer} ({r},{c}) • {keycode_name(code)} (0x{code:04X})\n{keycode_description(code)}")
            for cls in kind_classes:
                btn.remove_css_class(cls)
            btn.add_css_class(f"keycap-{keycode_kind(code)}")
            if (r, c) == self._selected_coord:
                btn.add_css_class("keycap-selected")
            else:
                btn.remove_css_class("keycap-selected")

    def _on_key_clicked(self, _btn: Gtk.Button, row: int, col: int) -> None:
        self._select_key(row, col)

    def _select_key(self, row: int, col: int) -> None:
        self._selected_coord = (row, col)
        for coord, btn in self._key_buttons.items():
            if coord == self._selected_coord:
                btn.add_css_class("keycap-selected")
            else:
                btn.remove_css_class("keycap-selected")
        self._update_selected_key_inspector()

    def _update_selected_key_inspector(self) -> None:
        r, c = self._selected_coord
        code = 0
        if self._current_layer < len(self._layers):
            code = self._layers[self._current_layer][r][c]
        name = keycode_name(code)
        desc = keycode_description(code)
        self._sel_info_lbl.set_markup(
            f"<b>{LAYER_NAMES[self._current_layer]}</b> • Vị trí <b>({r}, {c})</b> — "
            f"Hiện tại: <tt>{name}</tt> (<tt>0x{code:04X}</tt>) — {GLib.markup_escape_text(desc)}"
        )
        self._raw_kc_entry.set_text(name)

    def _populate_keycode_picker(self) -> None:
        child = self._kc_flow.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self._kc_flow.remove(child)
            child = nxt

        query = self._kc_search.get_text().strip().lower()
        cat_idx = self._kc_cat_dropdown.get_selected()
        cats = ["Tất cả"] + list(KEYCODE_CATEGORIES.keys())
        sel_cat = cats[cat_idx] if cat_idx < len(cats) else "Tất cả"

        items: list[KeycodeDef] = (
            KEYCODE_DEFS if sel_cat == "Tất cả" else KEYCODE_CATEGORIES.get(sel_cat, [])
        )
        shown = 0
        for kc in items:
            if query:
                hay = f"{kc.qmk_name} {kc.short_label} {kc.description} 0x{kc.code:04x}".lower()
                if query not in hay:
                    continue
            b = Gtk.Button(label=kc.short_label)
            b.set_tooltip_text(f"{kc.qmk_name} (0x{kc.code:04X})\n{kc.description}")
            b.connect("clicked", lambda _w, c=kc: self._on_picker_keycode_clicked(c))
            self._kc_flow.append(b)
            shown += 1
            if shown >= 120:
                break

    def _on_picker_keycode_clicked(self, kc: KeycodeDef) -> None:
        self._raw_kc_entry.set_text(kc.qmk_name)
        self._apply_keycode_value(kc.code)

    def _apply_selected_keycode(self) -> None:
        text = self._raw_kc_entry.get_text().strip()
        try:
            code = parse_keycode(text)
        except ValueError as exc:
            self._toast(str(exc))
            return
        self._apply_keycode_value(code)

    def _apply_keycode_value(self, code: int) -> None:
        layer = self._current_layer
        r, c = self._selected_coord

        def work() -> None:
            self._client.set_keycode(layer, r, c, code)

        def done(_res: object) -> None:
            self._layers[layer][r][c] = code
            self._refresh_keymap_buttons()
            self._update_selected_key_inspector()
            self._toast(f"Đã gán L{layer} ({r},{c}) → {keycode_name(code)}")

        self._run_bg(work, done)

    # ---------------- Backup / Restore JSON ----------------

    def _on_backup_clicked(self) -> None:
        dialog = Gtk.FileDialog(title="Lưu bản sao lưu cấu hình Furycube F75 Ultra")
        dialog.set_initial_name("furycube-f75-ultra-backup.json")
        dialog.save(self, None, self._on_backup_file_chosen)

    def _on_backup_file_chosen(self, dialog: Gtk.FileDialog, result: Gio.AsyncResult) -> None:
        try:
            gfile = dialog.save_finish(result)
        except GLib.Error:
            return
        path = Path(gfile.get_path())

        def work() -> Path:
            cfg = self._client.export_config()
            path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
            return path

        self._run_bg(work, lambda p: self._toast(f"Đã sao lưu cấu hình ra {p.name}"))

    def _on_restore_clicked(self) -> None:
        dialog = Gtk.FileDialog(title="Chọn file JSON sao lưu để khôi phục")
        flt = Gtk.FileFilter()
        flt.set_name("JSON files")
        flt.add_pattern("*.json")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(flt)
        dialog.set_filters(filters)
        dialog.open(self, None, self._on_restore_file_chosen)

    def _on_restore_file_chosen(self, dialog: Gtk.FileDialog, result: Gio.AsyncResult) -> None:
        try:
            gfile = dialog.open_finish(result)
        except GLib.Error:
            return
        path = Path(gfile.get_path())

        def work() -> dict:
            data = json.loads(path.read_text(encoding="utf-8"))
            stats = self._client.import_config(data)
            layers = self._client.read_all_layers(min(self._layer_count, 4))
            rgb = self._client.get_rgb()
            macros = self._client.read_macros()
            return {"stats": stats, "layers": layers, "rgb": rgb, "macros": macros}

        def done(res: dict) -> None:
            self._layers = res["layers"]
            self._rgb_state = res["rgb"]
            self._macros = res["macros"]
            self._refresh_keymap_buttons()
            self._update_selected_key_inspector()
            self._apply_rgb_to_widgets(self._rgb_state)
            self._apply_macros_to_widgets()
            st = res["stats"]
            self._toast(f"Đã khôi phục: cập nhật {st['keys_updated']} phím")

        self._run_bg(work, done)

    # ---------------- Device, Battery & Macros ----------------

    def _apply_device_info_widgets(self, bat: PowerStatus) -> None:
        info = self._device_info
        if info is not None:
            self._dev_model_row.set_subtitle(f"{info.name} ({info.vid_pid})")
            fw = info.bcd_device or "N/A"
            self._dev_fw_row.set_subtitle(
                f"Firmware v{fw} • VIA Protocol v{self._proto_version} • "
                f"{self._layer_count} Layers • {self._macro_count} Macros ({self._macro_buf_size} B)"
            )
            self._dev_hid_row.set_subtitle(f"{info.path} ({info.phys})")
        self._update_battery_row(bat)

    def _update_battery_row(self, bat: PowerStatus) -> None:
        if bat.percent is not None:
            ch = " (Đang sạc)" if bat.charging else ""
            self._bat_row.set_subtitle(f"{bat.percent}%{ch} — {bat.connection_mode}\n{bat.note}")
        else:
            self._bat_row.set_subtitle(f"{bat.connection_mode}\n{bat.note}")

    def _refresh_battery_only(self) -> None:
        info = self._device_info
        self._run_bg(lambda: get_battery_status(info), self._update_battery_row)

    def _apply_macros_to_widgets(self) -> None:
        for i, entry in enumerate(self._macro_entries):
            text = self._macros[i] if i < len(self._macros) else ""
            entry.set_text(text)
        self._update_macro_usage()

    def _update_macro_usage(self) -> None:
        used = 0
        for entry in self._macro_entries:
            txt = entry.get_text()
            if txt.startswith("hex:"):
                try:
                    used += len(bytes.fromhex(txt[4:].strip()))
                except ValueError:
                    used += len(txt.encode("utf-8"))
            else:
                used += len(txt.encode("utf-8"))
            used += 1  # null terminator
        limit = max(1, self._macro_buf_size)
        self._macro_prog.set_fraction(min(1.0, used / limit))
        self._macro_bytes_lbl.set_text(f"{used} / {self._macro_buf_size} B")

    def _reload_macros_async(self) -> None:
        self._run_bg(
            self._client.read_macros,
            lambda m: (
                setattr(self, "_macros", m),
                self._apply_macros_to_widgets(),
                self._toast("Đã đọc lại Macro từ bàn phím"),
            ),
        )

    def _save_macros_async(self) -> None:
        values = [e.get_text() for e in self._macro_entries]

        def work() -> int:
            return self._client.write_macros(values)

        def done(nbytes: int) -> None:
            self._macros = values
            self._toast(f"Đã ghi {len(values)} macro ({nbytes} bytes) vào bàn phím")

        self._run_bg(work, done)


class FurycubeApp(Adw.Application):
    """Libadwaita application wrapper."""

    def __init__(self, smoke_test: bool = False) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)
        self._smoke_test = smoke_test
        self._window: FurycubeWindow | None = None

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        provider = Gtk.CssProvider()
        provider.load_from_string(CSS_STYLES)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def do_activate(self) -> None:
        if self._window is None:
            self._window = FurycubeWindow(self, smoke_test=self._smoke_test)
        self._window.present()


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    smoke_test = "--smoke-test" in args
    if "--version" in args:
        print(f"furycube-f75-gui {__version__}")
        return 0
    filtered = [a for a in args if a != "--smoke-test"]
    app = FurycubeApp(smoke_test=smoke_test)
    return app.run([sys.argv[0], *filtered])


if __name__ == "__main__":
    raise SystemExit(main())
