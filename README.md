# Furycube F75 Ultra Control (`furycube-f75-ctl`)

Ứng dụng giao diện nhẹ (**GTK4 + Libadwaita**) và công cụ dòng lệnh (**CLI**) chạy thuần trên Linux (Wayland / X11) cho bàn phím cơ **Furycube F75 Ultra** (`258a:010c`, firmware `v10.04` / VIA v11), **không cần cài thêm thư viện `pip` ngoài**.

## Tính năng chính
- **Keymap 4 Layer (81 phím ANSI 75%):** Đọc và sửa trực tiếp từng phím qua VIA Raw HID (`[0x12]` & `[0x05]`), hỗ trợ đầy đủ mã QMK, `MO/TG/TO/DF/OSL`, `M0–M15` và toàn bộ 23 mã riêng của Furycube (`0x7F00..0x7F16`).
- **Sao lưu / Khôi phục JSON:** Xuất và nạp lại toàn bộ cấu hình 4 layer, macro và RGB.
- **Macro 16 slot (512 bytes):** Đọc và ghi trực tiếp vào bộ nhớ macro trên phím (`[0x0E]` / `[0x0F]`).
- **Đèn LED RGB:** Đọc trạng thái (`[0x08, 0x80..0x83]`), chọn màu/độ sáng/tốc độ/hiệu ứng, gửi lệnh VIA v9 & v11 và lưu EEPROM (`[0x09]`).
- **Theo dõi Pin & Thiết bị:** Tự đọc % pin qua `sysfs` / `upower` (BlueZ Battery Service khi dùng Bluetooth) và hỗ trợ xuất JSON cho Waybar (`niri` / Sway / Hyprland).

## Yêu cầu hệ thống
- Linux với `/dev/hidraw*` và Python `>= 3.11`
- Gói hệ thống **GTK4 + Libadwaita (`PyGObject`)**:
  - **Fedora:** `sudo dnf install python3-gobject gtk4 libadwaita`
  - **Arch:** `sudo pacman -S python-gobject gtk4 libadwaita`
  - **Ubuntu / Debian:** `sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1`

## Cài đặt

```bash
git clone https://github.com/<username>/furycube-f75-ctl.git
cd furycube-f75-ctl
./scripts/install.sh
```

Cấp quyền `hidraw` để chạy không cần `sudo`:
```bash
sudo cp packaging/99-furycube-f75.rules /etc/udev/rules.d/99-furycube-f75.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
```

## Sử dụng

Mở giao diện đồ họa:
```bash
furycube-f75-gui
```

Hoặc dùng CLI:
```bash
furycube-f75-ctl status
furycube-f75-ctl led get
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
- **Ghi LED RGB:** Trên bản firmware `v10.04`, các lệnh ghi `[0x07]` được firmware phản hồi lại nhưng giá trị đọc `[0x08]` không thay đổi khi thử nghiệm tự động — có thể kiểm tra trực tiếp trên đèn vật lý trong tab **Đèn LED RGB** hoặc dùng phím tắt trên phím (`Fn + PgUp/PgDn/↑/↓/←/→`).
- **Dongle 2.4GHz (TODO):** Hiện hỗ trợ sẵn cổng USB dây `258a:010c` và tự ưu tiên mọi interface VIA (`0xFF60:0x61`) thuộc VID `0x258A`; có thể bổ sung thêm rule `udev` / kênh riêng nếu dongle 2.4GHz dùng PID khác.

## Phát triển & Kiểm thử

```bash
python3 -m unittest discover -s tests -v
./furycube-f75-gui --smoke-test
```

## License
[MIT](LICENSE)
