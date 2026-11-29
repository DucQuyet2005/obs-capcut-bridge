# Technology Stack

Không mở rộng stack khi chưa có lý do ghi tại đây. Cột "Trạng thái" phân biệt đã dùng thật và dự kiến.

| Lớp | Công nghệ | Vai trò | Trạng thái |
|---|---|---|---|
| Frontend | React 19, TypeScript 5.7, Vite 6 | UI dock + trang quản trị | có |
| Frontend | TanStack Router/Query | routing, polling dữ liệu | có |
| Frontend | Tailwind CSS v4 (đã cài), CSS thuần hiện dùng | styling; shadcn/ui chưa thêm | có |
| Frontend tooling | Bun 1.3.14, ESLint 9, Prettier 3, Vitest 2, Playwright 1.65 | build/lint/test | có |
| Backend | CPython 3.11.18 (uv), FastAPI, Uvicorn, Pydantic Settings | API + phục vụ UI | có |
| Backend | SQLAlchemy 2 + Alembic + SQLite | persistence/migration | có |
| Backend | Structlog | log JSON | có |
| OBS | `obsws-python` 1.8.1 (extra `obs`) | WebSocket 5.x: trạng thái + sự kiện record | dùng từ Phase 1 |
| Media | `ffprobe` (FFmpeg, tùy chọn trên PATH) | probe thời lượng/độ phân giải/verify output | dùng từ Phase 1 |
| Media | OpenCV 4.14 (extra `video`) | fallback probe khi thiếu ffprobe | Phase 1 (fallback) |
| CapCut | JSON draft patcher tự viết (stdlib `json`) | clone/thay media/retime draft — quyết định chính, xem bên dưới | Phase 3 |
| CapCut | `pycapcut` 0.0.4 (extra `capcut`) | tham chiếu/spike; chỉ dùng nếu qua kiểm thử với CapCut 4.6 | spike Phase 3 |
| CapCut UI | `pywinauto` 0.6.9, `pyautogui` 0.9.54 | điều khiển UI export | Phase 4 |
| Đóng gói | PyInstaller (extra `dev`) | bản chạy Windows | Phase 6 |

## Quyết định kỹ thuật
- **Draft patcher tự viết thay vì phụ thuộc pyCapCut**: draft CapCut 4.6 (`new_version 119.0.0`) là JSON thuần, cấu trúc template quan sát được đơn giản (video+text+audio). pyCapCut 0.0.4 nhắm phiên bản draft cũ hơn/JianYing; chỉ dùng khi spike chứng minh tương thích. Patcher chỉ sửa trường cần thiết, giữ nguyên phần còn lại (an toàn hơn re-serialize bằng model ngoài).
- **ffprobe là đường chính, OpenCV là fallback**: ffprobe có trên máy phát triển; thiếu cả hai → `probe_state=unavailable`, UI hiển thị rõ.
- **obsws-python là thư viện đồng bộ**: chạy trong thread giám sát riêng với reconnect/backoff; cầu nối sang asyncio qua service, không block event loop.
- **Polling thay SSE/WebSocket nội bộ** cho tới khi cần.
- **Ngôn ngữ UI**: tiếng Anh (hiện tại); i18n ngoài phạm vi.

## Phiên bản đã kiểm chứng
CPython 3.11.18 (cài đặt/import đã chạy). Phiên bản 3.10/3.11.0/3.13 chỉ kiểm tra phân giải dependency. CapCut Desktop 4.6.0 và OBS 31.0 là môi trường phát triển. Python giới hạn `>=3.11,<3.13`.
