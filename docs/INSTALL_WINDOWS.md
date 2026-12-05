# Cài OBS CapCut Bridge trên Windows

## Yêu cầu trên máy người dùng

- Windows 10/11 64-bit.
- OBS Studio nếu muốn dùng Custom Browser Dock và tự nhận sự kiện quay.
- CapCut Desktop nếu muốn mở project hoặc dùng luồng export CapCut.
- ffprobe/ffmpeg tùy chọn; doctor sẽ báo trạng thái nếu máy chưa cài.

Người dùng không cần cài Python, uv, Bun hoặc checkout source code.

## Tạo gói cài đặt (dành cho người build)

Trên máy phát triển đã chạy `scripts/setup.ps1`:

```powershell
./scripts/package.ps1
```

Gói được tạo tại `dist/OBS CapCut Bridge`. Không đưa `.env`, database, recording,
template riêng, export hay log vào gói phát hành.

## Cài đặt

Giải nén thư mục gói ra một vị trí tạm, sau đó chạy:

```powershell
./install.ps1
```

Mặc định ứng dụng được cài vào
`%LOCALAPPDATA%\Programs\OBS CapCut Bridge`; không cần quyền Administrator.
Script tạo cấu hình `.env`, thư mục `storage`, shortcut Start Menu và không tự bật
khởi chạy cùng Windows. Mở shortcut **OBS CapCut Bridge** để chạy ứng dụng. Log ở
`storage/logs`.

Để bật tự khởi chạy sau khi đăng nhập Windows:

```powershell
./install.ps1 -AutoStart
```

Để tắt tự khởi chạy:

```powershell
& "$env:LOCALAPPDATA\Programs\OBS CapCut Bridge\scripts\set-autostart.ps1" -Disable
```

## Thêm OBS dock

1. Mở ứng dụng bằng shortcut và chờ doctor hoặc trình duyệt xác nhận API chạy tại
   `http://127.0.0.1:8765`.
2. Trong OBS, chọn **Docks → Custom Browser Docks…**.
3. Nhập tên `OBS CapCut Bridge`, URL `http://127.0.0.1:8765/dock`, rồi chọn
   **Apply**.
4. Bật OBS WebSocket trong **Tools → WebSocket Server Settings** nếu muốn tự nhận
   video sau Stop Recording. Điền thông tin cần thiết trong `.env` rồi khởi động
   lại ứng dụng.

Ứng dụng không chỉnh sửa OBS profile hoặc WebSocket configuration. Nếu cần gỡ
rồi thêm dock lại, thao tác thủ công trong OBS.

## Doctor, dừng và gỡ

Chạy doctor từ PowerShell:

```powershell
& "$env:LOCALAPPDATA\Programs\OBS CapCut Bridge\scripts\doctor.ps1"
```

Dừng app:

```powershell
& "$env:LOCALAPPDATA\Programs\OBS CapCut Bridge\scripts\stop-installed.ps1"
```

Nâng cấp: đóng ứng dụng, giải nén phiên bản mới ở thư mục khác, rồi chạy
`install.ps1` lại. `.env` và `storage` cũ được giữ nguyên.

Gỡ ứng dụng nhưng giữ dữ liệu:

```powershell
& "$env:LOCALAPPDATA\Programs\OBS CapCut Bridge\uninstall.ps1"
```

Chỉ xóa database, templates, exports, log và `.env` nếu chủ động thêm
`-RemoveUserData` vào lệnh gỡ. Hãy sao lưu các dữ liệu cần giữ trước khi xóa.

## Giới hạn phát hành

Đây là gói thư mục per-user, chưa phải MSI/MSIX và chưa được ký số. SmartScreen,
antivirus và thay đổi UI/phiên bản của OBS hoặc CapCut cần được đánh giá trên máy
Windows đích trước khi phát hành rộng.
