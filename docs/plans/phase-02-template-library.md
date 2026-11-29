# Phase 2 — Template Library (read-only)

Trạng thái: ✅ hoàn thành 2026-11-29 (kiểm chứng trên 74 draft thật; e2e Playwright chưa chạy). Phụ thuộc: Phase 1 (commit `088e933`). Nền tảng nghiệp vụ: [TEMPLATE_MANAGEMENT.md](../TEMPLATE_MANAGEMENT.md).

## Mục tiêu
Biến project CapCut đã lưu thành **template tái sử dụng**: tự phát hiện, import, phân tích (vai trò từng thành phần + độ tin cậy), lưu mapping một lần, hiển thị/chọn trong dock. **Không ghi gì vào draft gốc, không clone, không job** (Phase 3).

## Phạm vi
Trong: phát hiện CapCut + drafts root, đọc draft read-only, phân tích, bảng `templates`/`template_versions`, snapshot JSON nhẹ (không copy media), mapping rules, API, UI thư viện + chọn template trong dock.
Ngoài: clone/patch draft, Start Editing, UI automation, materialize template cloud (chỉ gắn trạng thái `needs_materialization`, không làm).

## Dữ liệu thật đã khảo sát (nền cho phân tích)
`draft_content.json` (JSON thuần, CapCut 4.6.0, `new_version 119.0.0`): khóa gốc `canvas_config, duration, fps, materials, tracks, new_version, platform{app_version}, …`. `tracks[]` có `type` (`video|text|audio`) và `segments[]` (`material_id`, `target_timerange{start,duration}`, `source_timerange`, `speed`, `extra_material_refs`, `common_keyframes`). `materials` gồm `videos[]` (`path`, `duration`, `width`, `height`, `material_name`, `category_name:"local"`), `texts[]` (`content` là chuỗi JSON chứa `text`), `audios[]` (`type:"music"`, `path` trỏ cache CapCut, `duration`), `speeds[]` (`speed`), `material_animations`, … Catalog: `…\CapCut\User Data\Projects\com.lveditor.draft\root_meta_info.json` có `all_draft_store[]`; **drafts root thật là `draft_root_path` của các mục này** (`root_path` chỉ là thư mục catalog — giả định ban đầu sai, đã sửa sau khi chạy thật). `draft_meta_info.json` có `draft_name`, `tm_duration`, `draft_cover`, `draft_cloud_template_id`, `draft_deeplink_url`. Thư mục draft chứa thêm `draft_cover.jpg`, `.bak`, `template*.tmp`; thư mục `.recycle_bin` không phải project. 74/74 project mẫu: 1 video (speed 30) + 1 text (`Day N` + dòng cố định) + 1 audio music, canvas 1920×1080 @30.

## Quyết định thiết kế
- **Snapshot nhẹ**: `storage/templates/<template_id>/v<N>/` chứa bản sao `draft_content.json`, `draft_meta_info.json`, `draft_cover.jpg` (không media). Phiên bản mới khi `sha256(draft_content.json)` đổi. Thêm `storage/templates/*` vào `.gitignore` (+ `.gitkeep`).
- **Bảng** (migration `0003_templates`): `templates(id, name, kind[draft_project|library_template|shared_link|preset], source_path, status[ready|needs_mapping|needs_materialization|incompatible|missing_source], follow_latest bool, current_version_id, last_used_at, created_at, updated_at)`; `template_versions(id, template_id, version, content_hash, snapshot_path, format_version, app_version, analysis_json, mapping_json, created_at)`. `source_path` duy nhất cho `draft_project` (idempotent).
- **"Latest project"**: template đặc biệt `follow_latest=true` — nguồn là project mới nhất trong drafts root (không phải project do chính tool tạo: bỏ qua tên có tiền tố cấu hình `OCCB_GENERATED_DRAFT_PREFIX`, mặc định `OCCB-`). Hàm `resolve_latest_draft()` dùng ở Phase 3; Phase 2 chỉ hiển thị draft nào đang được resolve.
- **Phân tích** (`integrations/capcut/draft_reader.py`, thuần hàm, không I/O ghi): trả `DraftAnalysis` gồm `canvas`, `fps`, `duration_us`, `format_version`, `app_version`, danh sách `slots` mỗi cái `{role, track_type, segment_id/material_id, confidence 0..1, detail}` với role ∈ `main_video | title_text | background_music | original_audio | overlay | intro | outro | other`; `warnings[]` mã hóa (`unverified_format_version`, `missing_media:<role>`, `multiple_video_candidates`, `no_video_track`, `cloud_template_not_materialized`…). Quy tắc: main_video = segment video dài nhất trên track video có `materials.videos[].category_name=="local"`; speed lấy từ `segment.speed` (đối chiếu `materials.speeds`); title_text = text có mẫu `\bDay\s*\d+\b` → token `{day}` (nếu không khớp, text đầu tiên với confidence thấp); background_music = `audios[].type=="music"`; `extract_music` = original_audio; kiểm tra file media tồn tại (nhạc cache CapCut) → warning. Status: không có main_video → `incompatible`; main_video confidence < 0.8 → `needs_mapping`; ngược lại `ready`. `format_version` ngoài tập đã kiểm chứng (`OCCB_VERIFIED_FORMAT_VERSIONS`, mặc định `["119.0.0"]`) → chỉ thêm warning, không đổi status.
- **Mapping rules** (pydantic, lưu `mapping_json`, mặc định suy ra từ phân tích): `main_video{replace:true}`, `title{pattern:"Day {day}", day_source:"auto_increment|manual", keep_other_lines:true}`, `background_music{policy:"trim|loop|stop"}` (mặc định `trim`), `fit_to_template{policy:"fail|trim|speed_adjust"}` (mặc định `fail`), `export{resolution, fps, output_dir}` (mặc định theo canvas của draft). Cập nhật qua API validate chặt; không đổi `source`.
- **Bất biến an toàn**: mọi đọc draft gốc read-only; test băm toàn bộ file draft trước/sau import/refresh phải giống hệt. Đường dẫn do client đưa vào phải nằm trong drafts root hoặc được người dùng chọn tường minh, phải chứa `draft_content.json`, và `resolve()` chống `..`.
- **CapCut detection** (`integrations/capcut/discovery.py`): `OCCB_CAPCUT_EXE` → registry uninstall/`App Paths` → tiến trình đang chạy (PowerShell `Get-Process CapCut`, timeout, không shell injection) → đường dẫn thường gặp. Trả `{installed, exe_path, version, drafts_root, draft_count, running}` hoặc trạng thái rõ ràng; không giả định.

## API (prefix `/api/v1`)
| Method | Path | Mô tả |
|---|---|---|
| GET | `/capcut/status` | cài đặt, phiên bản, drafts root, số draft, đang chạy |
| GET | `/templates` | thư viện (kèm cover URL, status, warnings, version hiện tại); thay placeholder |
| POST | `/templates/discover` | liệt kê draft chưa import (tên, thời lượng, cover, status dự kiến), mới nhất trước |
| POST | `/templates/import` | `{draft_path, name?, follow_latest?}` → tạo template + version 1 (idempotent theo path) |
| GET | `/templates/{id}` | chi tiết + analysis + mapping |
| PUT | `/templates/{id}/mapping` | cập nhật mapping rules (validate) |
| POST | `/templates/{id}/refresh` | đọc lại nguồn; hash đổi → version mới; nguồn mất → `missing_source` |
| DELETE | `/templates/{id}` | chỉ xóa mục thư viện + snapshot, **không** đụng draft gốc |
| GET | `/templates/{id}/cover` | ảnh preview từ snapshot |
| GET | `/templates/latest` | draft đang được "Latest project" resolve |

## Task
| ID | Task | File/module | Phụ thuộc | Trạng thái |
|---|---|---|---|---|
| T1 | Config (`CAPCUT_EXE`, `CAPCUT_DRAFTS_ROOT`, `GENERATED_DRAFT_PREFIX`, `VERIFIED_FORMAT_VERSIONS`) + discovery CapCut/drafts root + liệt kê draft hợp lệ | `core/config.py`, `integrations/capcut/discovery.py`, test | — | ✅ |
| T2 | Draft reader + phân tích vai trò/confidence/warnings (+ fixture tổng hợp ẩn danh) | `integrations/capcut/draft_reader.py`, `tests/fixtures/capcut_draft/**`, test | T1 | ✅ |
| T3 | Migration 0003 + models + `.gitignore`/`storage/templates` | `alembic/versions/0003_templates.py`, `models.py` | — | ✅ |
| T4 | `TemplateService`: import/refresh/version/snapshot/hash/mapping/latest/delete | `services/templates.py`, test (bất biến hash nguồn) | T2,T3 | ✅ |
| T5 | API templates + `/capcut/status`, thay placeholder | `api/routes/{templates,capcut}.py`, `schemas.py`, `router.py` | T4 | ✅ |
| T6 | Test live tùy chọn trên drafts thật (skip nếu không có) | `tests/test_live_capcut_drafts.py` | T2 | ✅ |
| T7 | Frontend: types/client + trang Templates (discover, import, chi tiết, mapping editor, refresh/delete) | `features/templates/*`, `types/api.ts`, `services/api.ts` | T5 | ✅ |
| T8 | Dock: chọn template (danh sách + "Latest project", cover, status, warnings), lưu lựa chọn; Start Editing vẫn vô hiệu | `features/dock/*` | T7 | ✅ |
| T9 | Kiểm UI thật bằng `playwright-cli` + e2e spec + rà soát `code-review` | `e2e/`, ảnh chụp | T8 | 🟡 spec e2e viết, chưa chạy; UI chụp bằng Chrome thật |
| T10 | Đồng bộ tài liệu, ROADMAP, doctor nhận CapCut | `docs/*`, `scripts/doctor.ps1` | T1–T9 | ✅ |

Thứ tự giao Codex (lát ≤ ~10 phút, nghiệm thu từng lát): **A** = T1,T2,T6 → **B** = T3,T4,T5 → **C** = T7,T8,T9 → **D** = T10 (Claude).

## Tiêu chí nghiệm thu
1. `scripts/test.ps1` + frontend `format:check/lint/typecheck/test/build` xanh.
2. Fixture tổng hợp: phân tích ra đúng `main_video` (speed 30), `title_text` (token `{day}`), `background_music`; status `ready`; thiếu video → `incompatible`; nhiều ứng viên video → `needs_mapping`.
3. **Bất biến**: băm toàn bộ file của draft nguồn (cả thư mục) trước/sau import, refresh, delete giống hệt (test).
4. Import cùng path hai lần → một template; sửa nội dung nguồn + refresh → version 2, version 1 còn nguyên; xóa nguồn + refresh → `missing_source`.
5. Path ngoài hợp lệ (không có `draft_content.json`, traversal) → 422 có `code`.
6. Live (tôi chạy): cả 74 project thật `ready`, vai trò đúng; `/capcut/status` nhận CapCut 4.6.0 và drafts root thật; `.recycle_bin` và project rỗng (`1129`) bị loại/đánh dấu.
7. Dock hiển thị template + cover + status; Start Editing vẫn vô hiệu và không gọi API; ảnh chụp ở 400 px.

## Điều kiện hoàn thành Phase
Tiêu chí 1–7 đạt + tài liệu đồng bộ. Không sang Phase 3 trước khi spike CapCut (nhận draft tiêm vào `root_meta_info.json`) được lập thành task đầu Phase 3.
