# Changelog

## Unreleased (v0.2.0)

### Thay đổi
- GUI: tab **Keymap (4 Layer)** được đưa lên làm tab đầu tiên / mặc định.
- GUI: thay tab *Đèn LED RGB* (slider không tác dụng trên fw `v10.04`) bằng tab **Phím tắt LED**:
  - Tự quét Layer 0–3 thực tế để liệt kê tổ hợp chỉnh đèn hiện có (VD `Fn + PgDn` → `FC_RGB_MODE`).
  - **Gán nhanh** chức năng LED (`FC_RGB_TOG`, `FC_RGB_MODE`, `FC_RGB_COLOR`, `FC_WHITE`, …) vào phím trống trên Win Fn / Mac Fn / cả hai.
  - Gói VIA Lighting thô (`0x07`/`0x08`) chuyển vào mục *Nâng cao*, bỏ preset màu và nút lưu EEPROM.
- CLI: chạy `furycube-f75-ctl` không tham số sẽ mở GUI.
- CLI: thêm `furycube-f75-ctl led shortcuts [--json]`.
- Module mới `furycube_ctl/led_shortcuts.py` + `tests/test_led_shortcuts.py`.

## v0.1.0 (2026-11-27)

### Tính năng ban đầu
- Giao diện desktop nhẹ bằng **GTK4 + Libadwaita** (`furycube-f75-gui`) và **CLI** (`furycube-f75-ctl`) chạy thuần Python stdlib + Linux `/dev/hidraw*` + `PyGObject` hệ thống.
- Hỗ trợ đọc và chỉnh trực tiếp **Keymap 4 Layer** (`Windows`, `Windows Fn`, `macOS`, `macOS Fn`) theo ma trận thực tế `6x16` (81 phím ANSI) trên **Furycube F75 Ultra** (`258a:010c`, firmware `v10.04`, VIA v11):
  - Đọc an toàn theo chunk 24-byte thẳng hàng mỗi layer (`[0x12]`), tránh lỗi tràn ranh giới 192-byte của firmware.
  - Ghi phím qua opcode `[0x05]` (`id_dynamic_keymap_set_keycode`).
  - Đầy đủ mã phím QMK, `MO/TG/TO/DF/OSL`, `M0..M15` và toàn bộ 23 mã phím riêng của Furycube (`0x7F00..0x7F16`).
- Đọc/ghi **16 slot Macro** (512 bytes) qua `[0x0E]` / `[0x0F]`, bảo toàn chuỗi nhị phân bằng tiền tố `hex:`.
- Sao lưu và khôi phục toàn bộ cấu hình (4 layer, macro, RGB) qua file `.json`.
- Tab **Đèn LED RGB**: đọc thông số (`[0x08, 0x80..0x83]`), bộ chọn màu HSV/Color Picker, quick presets, chọn chế độ gửi (`v9`, `v11`, `both`) và nút lưu EEPROM (`[0x09]`).
- Kiểm tra pin qua Linux `sysfs` / `upower` (BlueZ Battery Service), hỗ trợ xuất JSON cho Waybar (`--waybar`), kèm hướng dẫn kiểm tra pin khi dùng dây USB (`Fn + End`).
