# Phase 2B — Dynamic Template Management

Trạng thái: ✅ hoàn thành 2026-11-29 (kiểm chứng live trên 74 draft thật + Chrome; e2e Playwright chưa chạy; spike preset chờ file mẫu). Chèn giữa Phase 2 và Phase 3 vì Phase 3 (clone/áp mapping) phải chạy trên mô hình template **generic**, không phụ thuộc quy luật của một loại video. Phụ thuộc: Phase 2 (commit `f97acc4`). Nền tảng: [TEMPLATE_MANAGEMENT.md](../TEMPLATE_MANAGEMENT.md).

## Mục tiêu
Từ "import thủ công + quy tắc gắn cứng cho video 30x/`Day N`" tới: **edit trong CapCut → tool tự phát hiện → phân tích → so fingerprint → đề xuất lưu/cập nhật → người dùng xác nhận → template xuất hiện trong thư viện và chọn được trong dock**. Core không chứa hằng số của một loại video.

## Đánh giá Phase 2 (khoảng cách)
| Điểm | Hiện trạng | Xử lý ở 2B |
|---|---|---|
| Hardcode | mẫu `Day {day}` trong `draft_reader`; mapping `title{day_source}`/`background_music` cố định | detector counter generic + `variables[]`/`audio[]` suy ra từ phân tích; chuyển đổi mapping cũ |
| Độ phủ | chỉ video/text/audio | **inventory** mọi track/segment + tham chiếu vật liệu mọi loại, giữ nguyên khi clone |
| Nhận diện phong cách | không có | fingerprint + similarity |
| Phát hiện chủ động | không có (import thủ công) | watcher polling + `template_suggestions` |
| Lưu/cập nhật | import tay, version theo hash | Save as Template, phiên bản mới từ biến thể, template mặc định |
| Preset | không | liệt kê preset (định dạng chưa biết), dự phòng `needs_mapping` |

## Quyết định thiết kế
- **Inventory/fingerprint** ở `integrations/capcut/fingerprint.py` (hàm thuần, không I/O): `build_inventory(content)`, `style_features(inventory, canvas, fps)`, `fingerprint(features)`, `similarity(a, b)` (Jaccard). Features không chứa path/text/duration/uuid. Ngưỡng cấu hình: `OCCB_STYLE_SIMILARITY_THRESHOLD` (0.75).
- **Tra ngược vật liệu**: với mỗi `extra_material_refs` id, tìm trong *tất cả* `materials.<category>[]`; token `ref:<category>` + định danh bền (`resource_id`/`effect_id`/`name`/`type` nếu có). Loại chưa biết vẫn được ghi nhận theo category.
- **Detector counter**: regex generic `\b([^\W\d_]+)\s*(\d+)\b` → pattern `"<từ> {n}"`; thay `Day {day}`. Role `title_text` giữ tên (đại diện "text chính") để không đổi hợp đồng API.
- **Mapping**: `variables[]` + `audio[]` (xem TEMPLATE_MANAGEMENT §5); `_validated_mapping` tự chuyển mapping cũ (`title`, `background_music`).
- **DB** (migration `0004`): `template_versions.fingerprint/features_json`, `templates.is_default`, bảng `draft_observations`, `template_suggestions`.
- **Watcher** `workers/draft_watcher.py`: thread polling (`OCCB_DRAFT_WATCH_SECONDS`, 0 = tắt; test tắt), session riêng, lỗi không giết thread, chỉ phân tích khi `draft_content.json` đổi và ổn định ≥ `OCCB_DRAFT_STABLE_SECONDS` (5). Logic ở `services/template_suggestions.py` (gọi được trực tiếp trong test, không cần thread).
- **Không tự lưu**: suggestion chỉ đổi sang template khi `accept`. `dismiss` theo fingerprint.
- **Preset**: `GET /capcut/presets` chỉ liệt kê, `format:"unknown"`.

## API mới/đổi (prefix `/api/v1`)
| Method | Path | Mô tả |
|---|---|---|
| GET | `/template-suggestions?status=pending` | danh sách đề xuất (tên, loại, member_count, similarity, template khớp, cover_url) |
| POST | `/template-suggestions/scan` | quét ngay (đồng bộ), trả số mới/đã biết/bỏ qua |
| POST | `/template-suggestions/{id}/accept` | `{name?, set_default?}` → tạo template hoặc phiên bản mới |
| POST | `/template-suggestions/{id}/dismiss` | bỏ qua theo fingerprint |
| GET | `/template-suggestions/{id}/cover` | ảnh bìa project đại diện (chỉ đọc) |
| POST | `/templates/{id}/default` | đặt template mặc định |
| GET | `/capcut/presets` | liệt kê preset CapCut (không phân tích) |
| (đổi) | `/templates*` | thêm `is_default`, `fingerprint`; `analysis.inventory`; mapping mới |

## Task
| ID | Task | File/module | Trạng thái |
|---|---|---|---|
| B1 | Fingerprint/inventory/similarity + test (cùng phong cách khác nội dung → cùng fingerprint; đổi font/hiệu ứng/tốc độ → khác; biến thể ≥ ngưỡng) | `integrations/capcut/fingerprint.py`, test | ✅ |
| B2 | Reader generic: detector counter, inventory trong `DraftAnalysis`, cảnh báo compound; cập nhật test/fixture/UI summary | `draft_reader.py`, `models.py`, test | ✅ |
| B3 | Mapping generic + chuyển đổi mapping cũ + mặc định suy ra từ phân tích | `services/templates.py`, test | ✅ |
| B4 | Migration 0004 + models + fingerprint lưu theo version + `is_default` + add-version-from-draft + API default | `alembic`, `models.py`, `services/templates.py`, `routes/templates.py` | ✅ |
| B5 | `TemplateSuggestionService` (scan/cluster/classify/accept/dismiss) + test hermetic | `services/template_suggestions.py`, test | ✅ |
| B6 | Watcher thread + lifespan + config + API suggestions + `/capcut/presets` | `workers/draft_watcher.py`, `main.py`, `routes/*`, `discovery.py` | ✅ |
| B7 | Frontend: panel "Detected styles" (Templates), nút Set default, mapping editor `variables/audio`, dock banner + Save | `features/templates/*`, `features/dock/*`, `types/`, `services/api.ts` | ✅ |
| B8 | Kiểm chứng live trên 74 draft thật + dock bằng Chrome; tài liệu/ROADMAP | `docs/*` | ✅ |

## Tiêu chí nghiệm thu
1. ruff+pytest và frontend format/lint/typecheck/test/build xanh.
2. Không còn chuỗi `Day`, `30` hay tên video học tiếng Anh trong code của `integrations/`/`services/` (chỉ trong test/fixture/tài liệu ví dụ).
3. Fingerprint: hai draft cùng phong cách, khác nội dung (text, đường dẫn, thời lượng) → bằng nhau; đổi một hiệu ứng/font/tốc độ → khác, similarity ≥ ngưỡng → `new_version`.
4. Scan trên 74 draft thật → **1** suggestion `new_style` (member_count 74); accept → template; scan lại → không suggestion mới; sửa một draft mô phỏng (tmp copy) → `new_version` hoặc bị bỏ qua đúng quy tắc.
5. Dismiss không hiện lại; accept không ghi đè template cũ; hash thư mục draft nguồn không đổi sau mọi thao tác.
6. Watcher: không phân tích file chưa ổn định; lỗi một draft không dừng vòng quét; tắt được bằng config.
7. Dock hiện banner đề xuất và chọn template mặc định; Start Editing vẫn vô hiệu.

## Điều kiện hoàn thành
1–7 đạt (7 bằng Chrome thật) + tài liệu/ROADMAP đồng bộ. Việc còn mở (spike preset cần file mẫu, materialize template cloud) ghi rõ trong ROADMAP và **không** chặn Phase 3.

## Kết quả kiểm chứng và điều chỉnh thiết kế (thực tế)
- **Live trên 74 draft thật**: lần đầu cho **31 fingerprint** (tiêu chí 4 *chưa đạt*). Nguyên nhân đo được: màu tiêu đề đổi nhẹ mỗi ngày (`#ff2b2b`, `#ff2929`, …), một vài thiết lập xử lý âm thanh nội bộ của CapCut (`sound_channel_mappings`) và một project thiếu `font_size`. Đã sửa: (1) màu → nhóm màu thô (hue/sat/value), (2) bỏ các vật liệu nội bộ `sound_channel_mappings`, `vocal_separations`, `beats`, `speeds` khỏi features, (3) **gom nhóm theo độ tương đồng** (`OCCB_SAME_STYLE_THRESHOLD`=0.9) thay vì hash khớp tuyệt đối, (4) đánh giá lại đề xuất đang chờ khi thư viện đổi (trạng thái `merged`). Sau sửa: **74 draft → 1 đề xuất (74 thành viên)**; accept → 1 template mặc định; quét lại → 0 đề xuất; hash thư mục nguồn không đổi.
- **Ngưỡng**: `>= 0.9` cùng phong cách (không đề xuất) · `0.75–0.9` biến thể (đề xuất phiên bản mới) · `< 0.75` phong cách mới.
- **UI**: trang Templates có panel *Detected styles* (Scan, Save as template/new version, Dismiss), nút *Set as default*, mapping editor generic (variables/audio); dock có thẻ đề xuất gọn và chọn sẵn template mặc định.
- **Preset**: `GET /capcut/presets` chỉ liệt kê (thư mục `Presets` hiện rỗng).
- **Tiêu chí 2 (không hardcode)**: grep `app/` không còn `Day`/`30x`; mẫu counter generic `<từ> {n}`.
- **Còn mở (không chặn Phase 3)**: Playwright e2e chưa chạy; spike định dạng preset (cần người dùng lưu một Compound-clip preset mẫu); features chỉ kiểm chứng với draft có video/text/audio + animation — hiệu ứng/transition/keyframe/compound chưa có mẫu thật nên chưa kiểm chứng; ngưỡng tương đồng là heuristic cần hiệu chỉnh theo dữ liệu thật về sau.
