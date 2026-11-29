# Kiến trúc

Modular monolith, local-first, một tiến trình FastAPI + SQLite, phục vụ cả API và UI React.

```
┌──────────── OBS Studio ────────────┐        ┌────────── CapCut Desktop ──────────┐
│ Recording ──(obs-websocket :4455)──┼──┐     │ draft folder (JSON)  ◄── clone/patch│
│ Custom Browser Dock (CEF)          │  │     │ UI (export)          ◄── pywinauto  │
│   └─ http://127.0.0.1:8765/dock ───┼─┐│     └──────────▲──────────────▲──────────┘
└────────────────────────────────────┘ ││                │ files        │ UI (1 worker)
                                       ▼▼                │              │
        ┌───────────────── FastAPI service (127.0.0.1:8765) ───────────────────┐
        │ api/  REST + static React   services/  use-case logic                │
        │ domain/  job state machine  workers/   serialized CapCut worker      │
        │ integrations/{obs,capcut,media}  adapter boundaries                  │
        │ SQLite (SQLAlchemy+Alembic)  storage/ (ignored runtime data)         │
        └──────────────────────────────────────────────────────────────────────┘
```

## Nguyên tắc
- **OBS là giao diện chính**: dock gọi REST của cùng service; app đầy đủ (`/`) chỉ dành cho quản trị (template, lịch sử).
- **Một chiều phụ thuộc**: `api → services → (domain, integrations, models)`. Adapter ẩn thư viện ngoài (obsws-python, pyCapCut, pywinauto, ffprobe) sau Protocol; thiếu dependency/ứng dụng → trạng thái `unavailable` rõ ràng, không exception rò lên UI.
- **Nhận video ≠ job**: `RecordingService` chỉ ghi `recordings`; `JobService` (Phase 3) chỉ được gọi từ endpoint Start Editing.
- **Hai tầng automation, hai tầng fallback** (xem [CAPCUT_AUTOMATION.md](CAPCUT_AUTOMATION.md)): Draft clone (tất định) → UI automation → bàn giao thủ công.
- **Bất biến dữ liệu gốc**: video gốc và draft template chỉ đọc; mọi ghi nằm ở draft clone và `storage/`.
- **Realtime = polling** (TanStack Query `refetchInterval`) cho tới khi có nhu cầu SSE; tránh thêm hạ tầng.

## Module và trách nhiệm
| Module | Trách nhiệm | Trạng thái |
|---|---|---|
| `api/` | REST, schema, phục vụ frontend build | có (placeholder một phần) |
| `core/` | config (`OCCB_*`), logging, error handler | có |
| `domain/jobs.py` | trạng thái job + transition hợp lệ | có |
| `models.py`, `alembic/` | bảng `jobs`, `recordings` (0002); sẽ thêm `templates` | một phần |
| `integrations/obs` | kết nối WebSocket, sự kiện Stop Recording | ✅ Phase 1 (live Stop chưa kiểm chứng) |
| `integrations/media` | ffprobe/OpenCV probe | ✅ Phase 1 |
| `services/recordings.py`, `services/obs_intake.py` | đăng ký/quét/probe video; glue sự kiện OBS → recording (không tạo job) | ✅ Phase 1 |
| `integrations/capcut` | `discovery`, `draft_reader` (read-only) ✅ Phase 2; clone/patch draft Phase 3 | một phần |
| `services/templates.py` | thư viện template, snapshot, version, mapping generic, mặc định | ✅ Phase 2/2B |
| `integrations/capcut/fingerprint.py`, `services/template_suggestions.py`, `workers/draft_watcher.py` | inventory/fingerprint, đề xuất Save as Template/phiên bản, watcher polling | ✅ Phase 2B |
| `services/jobs.py`, `workers/` | tạo job từ Start Editing, runner, worker UI | Phase 3–4 |
| `frontend/src/features/*` | dock (`/dock`) + trang quản trị | ✅ dock + Recordings (Phase 1); còn lại Phase 2+ |

## Dữ liệu
SQLite `storage/database/bridge.db`. Bảng: `jobs` (có), `recordings` (P1 ✅), `templates`/`template_versions` (P2 ✅), `job_events` (P3). Đường dẫn lưu tuyệt đối, chuẩn hóa dấu `/`. Không lưu secret trong DB.
