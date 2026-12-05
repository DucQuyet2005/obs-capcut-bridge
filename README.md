# OBS CapCut Bridge

Tiện ích chạy local trên Windows, **gắn trực tiếp vào OBS Studio** (Custom Browser Dock) để tự động hóa việc dựng video bằng **CapCut Desktop**.
Quay xong trong OBS → chọn template CapCut → bấm **Start Editing** → nhận file MP4 đã export. CapCut vẫn là engine edit và render duy nhất.

## Vấn đề giải quyết

Người dùng quay video học tiếng Anh (~10 phút, OBS, `.mkv`) rồi dựng bằng CapCut theo cùng một template mỗi ngày
(video timelapse 30x + tiêu đề `Day N` + nhạc nền). Quy trình lặp lại hoàn toàn nên cần tự động hóa, nhưng
**không** xây lại trình edit và **không** tái tạo template bằng FFmpeg/Remotion — template phải đến từ chính CapCut.

## Cách dùng (đích đến của MVP)

1. Mở OBS, quay như bình thường. Bấm **Stop Recording** → tiện ích chỉ *ghi nhận* video (không tự edit).
2. Trong dock **OBS CapCut Bridge** (ngay trong OBS): thấy video vừa quay, hoặc chọn video khác trên máy.
3. Chọn template CapCut (mặc định: project gần nhất) và tùy chọn nếu cần.
4. Bấm **Start Editing** → hệ thống clone template, thay media, cập nhật timeline, mở CapCut, export MP4.
5. Xem tiến trình/kết quả trong dock; mở video, mở project CapCut để chỉnh thêm, hoặc đăng TikTok (sau này).

Ràng buộc nghiệp vụ cố định: **Stop Recording không bao giờ tự kích hoạt edit**; chỉ nút Start Editing do người dùng bấm mới tạo job.

## Trạng thái hiện tại

Xem bảng tiến độ tại [docs/ROADMAP.md](docs/ROADMAP.md) (nguồn sự thật duy nhất về tiến độ).
Tóm tắt: Phase 0–2B đã hoàn thành; Phase 3 tạo draft từ template; Phase 4 có worker CapCut tuần tự, UIA fail-closed, fallback export thủ công, xác minh MP4, cancel/retry và khôi phục job sau restart. Kiểm thử tự động và nghiệm thu live CapCut Phase 4 chưa chạy; theo dõi tại [docs/ROADMAP.md](docs/ROADMAP.md).

## Bộ tài liệu (đọc theo thứ tự)

| File | Nội dung |
|---|---|
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Mục tiêu, nghiệp vụ bắt buộc, phạm vi |
| [docs/MVP_FLOW.md](docs/MVP_FLOW.md) | Flow chính xác + máy trạng thái job |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Kiến trúc, module, luồng dữ liệu |
| [docs/TECH_STACK.md](docs/TECH_STACK.md) | Công nghệ và vai trò |
| [docs/PROJECT_STRUCTURE.md](docs/PROJECT_STRUCTURE.md) | Cấu trúc repo, trách nhiệm module |
| [docs/OBS_INTEGRATION.md](docs/OBS_INTEGRATION.md) | OBS WebSocket + Custom Browser Dock |
| [docs/TEMPLATE_MANAGEMENT.md](docs/TEMPLATE_MANAGEMENT.md) | Nguồn template, import, mapping, thời lượng |
| [docs/CAPCUT_AUTOMATION.md](docs/CAPCUT_AUTOMATION.md) | Draft clone, UI automation, export, fallback |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Phase, tiến độ, task |
| [docs/plans/](docs/plans/) | Implementation plan từng phase |
| [CLAUDE.md](CLAUDE.md), [AGENTS.md](AGENTS.md) | Quy tắc cho AI agent |

## Chạy dự án

Yêu cầu: Windows x64, CPython 3.11, uv, Bun 1.3+, Git. OBS, FFmpeg/ffprobe, CapCut là tích hợp tùy chọn (báo trạng thái rõ ràng khi thiếu).

- `scripts/setup.ps1` rồi `scripts/doctor.ps1` (doctor báo cả trạng thái OBS WebSocket).
- Bật OBS WebSocket + đặt `OCCB_OBS_PASSWORD` trong `.env` (sao chép từ `.env.example`).
- `scripts/dev.ps1`: hai server hot-reload (API 8765, Vite 5173).
- `scripts/build.ps1` rồi `scripts/start.ps1`: app local do FastAPI phục vụ tại http://127.0.0.1:8765 (API docs ở `/docs`).
- `scripts/package.ps1`: tạo gói Windows per-user trong `dist/OBS CapCut Bridge`; cài đặt, OBS dock, nâng cấp và gỡ xem [hướng dẫn Windows](docs/INSTALL_WINDOWS.md).
- Thêm vào OBS: **Docks → Custom Browser Docks** → URL `http://127.0.0.1:8765/dock` (chi tiết ở [docs/OBS_INTEGRATION.md](docs/OBS_INTEGRATION.md)).
