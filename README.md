# Furycube F75 Ultra Control (`furycube-f75-ctl`)

Ứng dụng giao diện nhẹ (**GTK4 + Libadwaita**) và công cụ dòng lệnh (**CLI**) chạy thuần trên Linux (Wayland / X11) cho bàn phím cơ **Furycube F75 Ultra** (`258a:010c`, firmware `v10.04` / VIA v11), **không cần cài thêm thư viện `pip` ngoài**.

## Tính năng chính
- **Keymap 4 Layer (81 phím ANSI 75%):** Đọc và sửa trực tiếp từng phím qua VIA Raw HID (`[0x12]` & `[0x05]`), hỗ trợ đầy đủ mã QMK, `MO/TG/TO/DF/OSL`, `M0–M15` và toàn bộ 23 mã riêng của Furycube (`0x7F00..0x7F16`).
- **Sao lưu / Khôi phục JSON:** Xuất và nạp lại toàn bộ cấu hình 4 layer, macro và RGB.
- **Macro 16 slot (512 bytes):** Đọc và ghi trực tiếp vào bộ nhớ macro trên phím (`[0x0E]` / `[0x0F]`).
- **Phím tắt LED:** Tự quét keymap thật để liệt kê các tổ hợp chỉnh đèn hiện có (`Fn + PgDn` đổi hiệu ứng, `Fn + PgUp` đổi màu, `Fn + ↑/↓` độ sáng, …) và **gán nhanh** chức năng LED còn thiếu (VD: `FC_RGB_TOG` Bật/Tắt LED) vào phím trống trên layer Fn. Gói VIA Lighting thô được giữ trong mục *Nâng cao* (không có tác dụng trên fw `v10.04`).
- **Theo dõi Pin & Thiết bị:** Tự đọc % pin qua `sysfs` / `upower` (BlueZ Battery Service khi dùng Bluetooth) và hỗ trợ xuất JSON cho Waybar (`niri` / Sway / Hyprland).

## Yêu cầu hệ thống
- Linux với `/dev/hidraw*` và Python `>= 3.11`
- Gói hệ thống **GTK4 + Libadwaita (`PyGObject`)**:
  - **Fedora:** `sudo dnf install python3-gobject gtk4 libadwaita`
  - **Arch:** `sudo pacman -S python-gobject gtk4 libadwaita`
  - **Ubuntu / Debian:** `sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1`

## Cài đặt

```bash
git clone https://github.com/hoangtl2/furycube-f75-ctl.git
cd furycube-f75-ctl
./scripts/install.sh
```

Cấp quyền `hidraw` để chạy không cần `sudo`:
```bash
sudo cp packaging/99-furycube-f75.rules /etc/udev/rules.d/99-furycube-f75.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
```

## Sử dụng

Mở giao diện đồ họa (tab mặc định: **Keymap**):
```bash
furycube-f75-gui
# hoặc đơn giản
furycube-f75-ctl
```

Hoặc dùng CLI:
```bash
furycube-f75-ctl status
furycube-f75-ctl led shortcuts
furycube-f75-ctl keymap dump --layer 0
furycube-f75-ctl keymap set 0 0 0 KC_ESC
furycube-f75-ctl backup my-f75-backup.json
furycube-f75-ctl battery --waybar
```

Tích hợp Waybar (tùy chọn cho `niri` / Wayland):
```jsonc
"custom/furycube": {
  "exec": "furycube-f75-ctl battery --waybar",
  "return-type": "json",
  "interval": 30
}
```

## Lưu ý phần cứng đã kiểm chứng (`258a:010c`, fw `v10.04`)
- **Ma trận VIA thực tế là `6x16` (192 bytes/layer):** Không đọc tràn qua ranh giới 192 bytes để tránh dữ liệu sai; client tự động chia nhỏ theo block 24 bytes và ghi phím bằng opcode `[0x05]`.
- **Pin khi cắm dây USB:** Firmware VIA `v10.04` không xuất % pin qua cổng USB dây; bấm **`Fn + End`** trên bàn phím để xem mức pin hiển thị trên dãy phím số `1–0`.
- **LED RGB qua USB không hoạt động:** Trên firmware `v10.04`, `[0x08]` trả hằng số giả và `[0x07]` chỉ echo lại, không đổi đèn vật lý. Cách duy nhất là phím tắt cứng của Furycube (`0x7F06..0x7F0B`, `0x7F0E`, `0x7F16`) — xem tab **Phím tắt LED** hoặc `furycube-f75-ctl led shortcuts`.
- **Dongle 2.4GHz (TODO):** Hiện hỗ trợ sẵn cổng USB dây `258a:010c` và tự ưu tiên mọi interface VIA (`0xFF60:0x61`) thuộc VID `0x258A`; có thể bổ sung thêm rule `udev` / kênh riêng nếu dongle 2.4GHz dùng PID khác.

## Phát triển & Kiểm thử

```bash
python3 -m unittest discover -s tests -v
./furycube-f75-gui --smoke-test
```

## License
[MIT](LICENSE)
