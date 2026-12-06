# Phase 1 — Nhận video từ OBS + Dock

Trạng thái: ✅ hoàn thành 2026-11-29; kiểm chứng live Stop Recording đạt (nguồn `obs_event`), đã hotfix tự chọn video mới + múi giờ local; còn nên quay thử lại sau khi restart backend. Chi tiết: [ROADMAP](../ROADMAP.md#phase-1--nhận-video-từ-obs--dock).

## Mục tiêu
Sau khi bấm Stop Recording trong OBS, video xuất hiện trong dock OBS; người dùng có thể chọn video khác. **Không tạo job** ở bất kỳ bước nào của phase này.

## Phạm vi
Trong: cấu hình, bảng `recordings`, probe video, `RecordingService`, API recordings, OBS gateway (obsws-python), `/obs/status` thật, route `/dock`, trang Recordings, test, tài liệu.
Ngoài: template, job/Start Editing, CapCut, export (Phase 2+). Nút Start Editing trong dock hiển thị **vô hiệu hóa** với chú thích "Available after Phase 3" — không giả chức năng.

## Quyết định thiết kế
- Bảng `recordings` (migration `0002_recordings`): `id`, `path` (unique, tuyệt đối, dấu `/`), `file_name`, `source` (`obs_event|folder_scan|manual`), `status` (`READY|MISSING`), `size_bytes`, `duration_ms?`, `width?`, `height?`, `fps?`, `probe_state` (`ok|unavailable|failed`), `probe_error?`, `recorded_at` (mtime), `discovered_at`, `created_at`, `updated_at`. **Idempotent theo `path`**: đăng ký lại cùng path → cập nhật, không nhân đôi (nếu nguồn mới là `obs_event` thì nâng `source`).
- Cấu hình mới (`OCCB_*`): `OBS_ENABLED` (mặc định true; test đặt false), `RECORDING_DIRS` (list JSON, rỗng = lấy từ profile OBS), `FFPROBE_PATH?`, `OBS_RECONNECT_MAX_SECONDS` (30), `VIDEO_EXTENSIONS` (mặc định `.mkv .mp4 .mov .flv .ts`).
- Probe: `integrations/media/probe.py` — `ffprobe` (qua `shutil.which`/cấu hình) trả duration/size/fps/streams; fallback OpenCV nếu import được; không có cả hai → `probe_state="unavailable"` (không lỗi). `subprocess` có timeout, không dùng shell.
- OBS gateway (`integrations/obs/`): giữ Protocol hiện có và mở rộng; lớp `ObsWebSocketGateway` chạy **thread giám sát** (connect → đăng ký callback `on_record_state_changed` → heartbeat `get_version()` mỗi ~5 s vì thread sự kiện của obsws-python tự dừng im lặng khi mất kết nối → reconnect backoff 1→30 s). Callback gọi `RecordingService.register(path, "obs_event")` qua hàm đồng bộ an toàn thread (session riêng). Chỉ xử lý `output_state == "OBS_WEBSOCKET_OUTPUT_STOPPED"` có `output_path`.
- **Bảo mật bắt buộc**: `obsws-python` log `password='…'` ở mức INFO → đặt logger `obsws_python` ≥ WARNING trước khi tạo client và không bao giờ đưa password/`repr(client)` vào log, status hay exception message (có test).
- Trạng thái OBS: `dependency_missing | disabled_or_unreachable | auth_failed | connected` + `recording_active`, `last_event_at`, `last_error` (đã lọc), `configured`.
- Quét thư mục: bỏ qua file đang ghi (mtime trong 5 s gần nhất), chỉ đuôi hợp lệ, không đệ quy quá 1 cấp; mặc định thư mục lấy từ `FilePath` trong `%APPDATA%\obs-studio\basic\profiles\*\basic.ini` (đọc-only, `utf-8-sig`) cộng `RECORDING_DIRS`.
- Chọn file: `POST /recordings` (đăng ký path thủ công: tồn tại, là file, đuôi hợp lệ, `resolve()`), và `POST /system/pick-video` mở hộp thoại Windows qua tkinter **trong tiến trình con** (không block event loop; trả `{path}` hoặc `{path:null}`; không có tkinter → `{status:"unavailable"}`). Dock cũng cho dán đường dẫn.
- Frontend: route `/dock` **không dùng shell sidebar**; một cột, hoạt động ở 320–480 px; TanStack Query polling 3 s cho `/obs/status` và `/recordings`; chọn video giữ trong `localStorage` (id) cho các phase sau.

## API (prefix `/api/v1`)
| Method | Path | Mô tả |
|---|---|---|
| GET | `/obs/status` | trạng thái thật (thay placeholder) |
| POST | `/obs/reconnect` | ép thử kết nối lại |
| GET | `/recordings?limit=` | mới nhất trước (`status:"ready"`, `items`) |
| POST | `/recordings` | đăng ký file thủ công `{path}` → 201 / 422 mã lỗi rõ |
| POST | `/recordings/scan` | quét thư mục, trả số mới/đã có/bỏ qua |
| POST | `/system/pick-video` | hộp thoại chọn file |
| GET | `/system/status` | (mở rộng) thêm `ffprobe`, `opencv`, `obsws_python` available |

## Task
| ID | Task | File/module | Phụ thuộc | Trạng thái |
|---|---|---|---|---|
| T1 | Config mới + migration 0002 + `RecordingRecord` | `core/config.py`, `models.py`, `alembic/versions/0002_recordings.py` | — | ✅ |
| T2 | Media probe (ffprobe → OpenCV → unavailable) | `integrations/media/{__init__,probe}.py`, test | T1 | ✅ |
| T3 | `RecordingService`: register (idempotent), scan, list, mark MISSING | `services/recordings.py`, test | T1,T2 | ✅ |
| T4 | API recordings + pick-video + system status mở rộng | `api/routes/recordings.py`, `api/schemas.py`, `router.py`, bỏ placeholder `/recordings` | T3 | ✅ |
| T5 | OBS gateway + supervisor (obsws-python), log-safe | `integrations/obs/{adapter,websocket_gateway}.py`, test với fake client | T3 | ✅ |
| T6 | `/obs/status` thật, `/obs/reconnect`, khởi động/tắt trong lifespan | `api/routes/obs.py`, `main.py` | T5 | ✅ |
| T7 | Frontend dock | `routeTree.tsx`, `features/dock/*`, `services/api.ts`, `types/` | T4,T6 | ✅ |
| T8 | Trang Recordings (dùng chung component) | `features/recordings/*` | T7 | ✅ |
| T9 | Test bất biến: Stop → 1 recording, 0 job; e2e dock (spec viết, chưa chạy) | `tests/test_recording_intake_invariants.py`, `e2e/` | T5,T7 | ✅ |
| T10 | Đồng bộ tài liệu, doctor, kiểm chứng live | `docs/*`, `scripts/{doctor,setup}.ps1`, `.env.example` | T1–T9 | 🟡 tài liệu/doctor/setup xong; kiểm chứng live Stop Recording chờ người dùng |

Thứ tự thực hiện (giao Codex theo lát ≤ ~8 phút, nghiệm thu từng lát): **A** = T1–T4 (backend dữ liệu) → **B** = T5–T6 (OBS) → **C** = T7–T9 (frontend + bất biến) → **D** = T10.

## Tiêu chí nghiệm thu
1. `scripts/test.ps1` xanh (ruff + pytest); frontend `format:check`, `lint`, `typecheck`, `test`, `build` xanh.
2. Fake gateway phát `OBS_WEBSOCKET_OUTPUT_STOPPED` + path → đúng 1 hàng `recordings` (`source=obs_event`), `jobs` vẫn 0; phát lại cùng path → vẫn 1 hàng.
3. Probe: file `.mkv` thật trên máy dev cho duration/width/height đúng ffprobe; thiếu ffprobe+OpenCV (mock) → `probe_state="unavailable"` không crash.
4. Mỗi trạng thái OBS (`dependency_missing`, `disabled_or_unreachable`, `auth_failed`, `connected`) có test; không rò password vào log/status (test bắt log).
5. `/recordings` POST từ chối: path không tồn tại, thư mục, đuôi lạ → 422 có `code`.
6. `/dock` render không có sidebar; hiển thị trạng thái OBS, video mới nhất, danh sách gần đây, nút chọn video; Start Editing vô hiệu hóa.
7. (ĐÃ đạt 2026-11-29: Stop thật → `obs_event` ≤ 1 s; hotfix chọn video/múi giờ) Kiểm chứng live (người dùng bật OBS WebSocket + đặt password trong `.env`): Stop Recording thật → video xuất hiện trong dock trong ≤ 5 s. Nếu chưa thực hiện được: ghi "chưa kiểm chứng live" trong ROADMAP, **không** đánh dấu ✅.

## Lệnh kiểm tra
```
powershell -File scripts/test.ps1
cd frontend; bun run format:check; bun run lint; bun run typecheck; bun run test; bun run build
```

## Điều kiện hoàn thành Phase
Tiêu chí 1–6 đạt + tài liệu đồng bộ; tiêu chí 7 đạt hoặc ghi nhận rõ là việc còn lại của người dùng (không chặn Phase 2 nhưng chặn nhãn "đã kiểm chứng live" của OBS integration).

## Quy tắc chọn video trong dock (sau hotfix)
- Video từ OBS event có id lớn hơn id `obs_event` đã thấy (localStorage `occb.lastSeenObsRecordingId`) được tự chọn.
- Khi `/obs/status.last_event_at` đổi sang một sự kiện OBS đã dừng quay, dock tải lại danh sách recording rồi tự chọn file mới nhất. Sự kiện dừng mới được ưu tiên hơn lựa chọn video đã lưu và watermark cũ.
- Lần quan sát đầu tiên (chưa có marker) chọn video mới nhất; id đã lưu từ code cũ không được coi là lựa chọn chủ động.
- Lựa chọn thủ công được giữ cho tới khi có video `obs_event` mới hơn; Scan folders không đổi lựa chọn; Browse/Add chọn video vừa thêm.
- Thời gian: API luôn trả UTC có múi giờ; dock hiển thị theo múi giờ local của Windows.
