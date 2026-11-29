# Tích hợp OBS

## Cơ chế
1. **Hiển thị**: OBS **Custom Browser Dock** (CEF) tải `http://127.0.0.1:8765/dock` — UI gọn, cùng origin với API. Đây là nơi người dùng chọn video/template và bấm Start Editing.
2. **Sự kiện**: backend kết nối **obs-websocket 5.x** (OBS ≥ 28 có sẵn) bằng `obsws-python`, nghe `RecordStateChanged`. Dock không tự nghe OBS; nó đọc trạng thái từ backend (polling).
3. **Dự phòng**: quét thư mục quay + chọn file thủ công (không phụ thuộc WebSocket).

## Bật WebSocket (một lần, do người dùng)
OBS → Tools → **WebSocket Server Settings** → Enable, đặt password → ghi vào `.env`:
```
OCCB_OBS_HOST=127.0.0.1
OCCB_OBS_PORT=4455
OCCB_OBS_PASSWORD=<password>
```
Trên máy phát triển (OBS 31.0) server đang **tắt** (`server_enabled: false`); trạng thái này phải hiển thị đúng trong dock là "OBS WebSocket unreachable/disabled", không phải lỗi mơ hồ.

## Thêm dock
OBS → Docks → **Custom Browser Docks…** → Dock Name `OBS CapCut Bridge`, URL `http://127.0.0.1:8765/dock` → Apply. Cần chạy `scripts/start.ps1` trước (hoặc `dev.ps1` và dùng URL `http://127.0.0.1:5173/dock`). Kích thước panel nhỏ → bố cục một cột, ~320–480 px.

## Trạng thái kết nối (backend báo, dock hiển thị)
| state | Ý nghĩa | Gợi ý cho người dùng |
|---|---|---|
| `dependency_missing` | thiếu `obsws-python` | chạy `scripts/setup.ps1` |
| `disabled_or_unreachable` | không kết nối được tới host:port | bật WebSocket Server trong OBS |
| `auth_failed` | sai password | sửa `OCCB_OBS_PASSWORD` |
| `connected` | đã kết nối | — |
| `disabled` | tích hợp bị tắt bằng `OCCB_OBS_ENABLED=false` | bật lại trong `.env` |
Kèm: `recording_active`, `last_event_at`, `last_error` (đã lọc, không chứa password). Tự reconnect với backoff (1 → 30 s); có nút "Reconnect".

## Sự kiện Stop Recording
`RecordStateChanged` với `outputState = OBS_WEBSOCKET_OUTPUT_STOPPED` và `outputPath` → `RecordingService.register(path, source="obs_event")`: kiểm tra file tồn tại, chuẩn hóa đường dẫn, probe, lưu `recordings`. **Idempotent theo đường dẫn** (không trùng khi sự kiện/quét cùng thấy một file). **Không tạo job.**

## Thư mục quay
Mặc định đọc từ profile OBS (`%APPDATA%\obs-studio\basic\profiles\*\basic.ini`, chỉ đọc, `utf-8-sig`) **theo chế độ output của profile**: `Mode=Simple` → `[SimpleOutput] FilePath`; `Mode=Advanced` → `[AdvOut] RecFilePath` (và `FFFilePath` nếu `RecType=FFmpeg`). Máy dev dùng Advanced → `E:/User/CapCut_OBS/English/English_OBS` (`FilePath` của Simple trỏ thư mục không tồn tại — đã gây bug khi đọc nhầm khóa, đã sửa + có test). Thêm thư mục khác qua `OCCB_RECORDING_DIRS`. File đang ghi (mtime < 5 s) bị bỏ qua khi quét.

## Rủi ro/kiểm chứng còn lại
- Sự kiện thật với OBS 31 đã kiểm chứng; Custom Browser Dock gọi được API cùng origin.
- Custom Browser Dock cho phép gọi `http://127.0.0.1`; nếu OBS chặn mixed-content/CORS thì dùng cùng origin (đã vậy) — cần xác nhận khi chạy thật.

## Trạng thái triển khai
Phase 1 (code hoàn thành): gateway obsws-python, heartbeat + reconnect, `/obs/status`, `/obs/reconnect`, dock `/dock`. Đã kiểm chứng với OBS 31 thật ở trạng thái WebSocket **tắt** (`disabled_or_unreachable`, không rò password). **Đã kiểm chứng sự kiện Stop Recording thật** (2026-11-29): video vào DB với `source=obs_event` ~1 s sau Stop, không tạo job. Dock tự chọn video mới, giờ hiển thị theo múi giờ local — xem [ROADMAP](ROADMAP.md).
