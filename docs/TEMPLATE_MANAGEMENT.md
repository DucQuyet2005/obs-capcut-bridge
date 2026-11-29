# Quản lý Template CapCut

Nguyên tắc: template đến từ CapCut; tool chỉ **đọc, nhân bản, cập nhật media/thời lượng** trên bản clone. Không giả định mọi template trong thư viện CapCut đọc được dưới dạng draft.

## 1. Bốn loại nguồn template
| Loại (`kind`) | Là gì | Khả năng automation | Cách xử lý |
|---|---|---|---|
| `draft_project` | Project CapCut đã lưu trên máy (thư mục draft có `draft_content.json`) | **Đầy đủ** (clone + patch JSON) | Nguồn chính. Phát hiện tự động, import, dùng ngay. |
| `library_template` | Template dựng sẵn trong thư viện/cloud của CapCut | Không đọc được trực tiếp | Cần "materialize": người dùng dùng template trong CapCut để tạo project (hoặc UI automation, Phase 4+ nghiên cứu) → project đó trở thành `draft_project`. Trạng thái `needs_materialization`. |
| `shared_link` | Link/deeplink chia sẻ template (`draft_deeplink_url` có trong meta) | Chưa xác nhận | Lưu tham chiếu; materialize như trên. Không hứa tự tải. |
| `preset` | Preset hiệu ứng/phụ đề/animation (thư mục `Presets`) | Chỉ khi nằm trong draft | Được giữ nguyên *bên trong* draft template. Preset rời: ngoài phạm vi tới khi có kiểm chứng. |

Khuyến nghị thực tế (theo dữ liệu 74 project của người dùng): dùng "**project gần nhất**" làm template mặc định (`Clone latest`), cho phép ghim một project bất kỳ làm template cố định.

## 2. Import (Phase 2)
- **Tự phát hiện**: đọc `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft\root_meta_info.json` . **Lưu ý (đã kiểm chứng):** `root_path` ở đó chỉ là thư mục catalog nội bộ; thư mục drafts thật do người dùng chọn ("Save to") nằm ở `draft_root_path` của từng mục trong `all_draft_store` (máy dev: `…\Videos\Capcut Export\CapCut Drafts`) — tool lấy giá trị phổ biến nhất còn tồn tại; xác nhận bằng quét thư mục có `draft_content.json`. Bỏ qua `.recycle_bin`, project rỗng (`tm_duration = 0`).
- **Từ thư mục local**: người dùng chọn thư mục draft; kiểm tra cấu trúc.
- **Snapshot**: khi import, tool lưu bản sao chỉ-đọc của draft vào `templates/<id>/v<N>/` (hoặc tham chiếu + hash nếu draft gốc luôn tồn tại). Mỗi lần nội dung đổi (hash `draft_content.json`) → phiên bản mới; job ghi `template_version_id` để tái lập.
- Mọi thao tác đọc là **read-only** trên draft gốc (CapCut có thể đang mở: đọc bản `draft_content.json`, không khóa file).

## 3. Thư viện template (bảng `templates`, `template_versions`)
Tên · ảnh preview (`draft_cover.jpg`) · kind · nguồn/đường dẫn tham chiếu · phiên bản + hash · khung phân tích (slots) · quy tắc mapping · cấu hình export · trạng thái (`ready` / `needs_mapping` / `needs_materialization` / `incompatible` / `missing_source`) · thời điểm dùng gần nhất.
Thiết lập **một lần**, dùng lại cho mọi video sau.

## 4. Phân tích & Mapping (Phase 2)
Phân tích đọc `draft_content.json` và gán **vai trò** cho từng thành phần bằng heuristic, mỗi gán có `confidence`:

| Thành phần | Nhận diện tự động | Hành động mặc định |
|---|---|---|
| Video chính | track `video`, segment dài nhất, `materials.videos[].category_name == "local"` | **thay** bằng video quay |
| Tốc độ (speed) | `segment.speed`, `materials.speeds` | giữ (vd. 30x) |
| Canvas/bố cục/crop/scale/keyframe | `canvas_config`, `clip`, `common_keyframes` | giữ nguyên |
| Tiêu đề | `materials.texts` có mẫu `Day \d+` | **thay token** `{day}` (tự +1) |
| Nhạc nền | `materials.audios` với `type == "music"` | giữ, cắt/lặp theo thời lượng |
| Âm thanh gốc video | audio tách từ video | theo tốc độ + cấu hình |
| Intro/outro, logo, overlay, phụ đề | segment ở track khác/ở đầu-cuối | giữ nguyên; neo theo đầu/cuối timeline |
| Hiệu ứng/animation CapCut | `material_animations`, effects | giữ nếu id hiệu ứng còn khả dụng, ngược lại cảnh báo |
Thành phần không xác định chắc (`confidence < ngưỡng`) → hiển thị để người dùng xác nhận **một lần**; lưu thành `mapping rules` gắn với template, không hỏi lại.

## 5. Thời lượng khác nhau
Công thức cốt lõi: `target_duration = source_duration ÷ speed`, làm tròn về khung hình (1/fps, vd. 33 333 µs @30fps). Dữ liệu kiểm chứng: 651 999 990 µs ÷ 30 = 21 733 333 µs ✓.

| Thành phần | Dài hơn mẫu | Ngắn hơn mẫu |
|---|---|---|
| Video chính | `source_timerange.duration` = thời lượng nguồn mới; `target_timerange.duration` theo công thức | tương tự |
| Nhạc nền | cắt/lặp: `trim` (mặc định, cắt đuôi + fade out), `loop` (lặp tới đủ), `stop` | `trim` |
| Text/tiêu đề | giữ thời lượng cố định, neo đầu timeline | giữ, nhưng ≤ timeline mới |
| Intro/outro | intro neo đầu; outro **dịch** ra cuối timeline mới | như trái |
| Overlay/logo/background phụ thuộc video | kéo giãn theo `span_main` | co theo |
| `draft.duration`, `tm_duration`, track `end` | cập nhật = timeline mới | cập nhật |
Template có thời lượng cố định/giới hạn media: chính sách `fit_to_template` → `trim | speed_adjust | fail` (mặc định `fail` → `WAITING_FOR_USER`, **không** tự cắt mất nội dung hay tự kéo dài).
Phụ đề: tạo lại theo nội dung mới nằm ngoài draft patch (Phase 4+/tùy chọn); template không có track phụ đề thì bỏ qua.

## 6. Gotcha đã quan sát (bắt buộc xử lý khi clone — Phase 3)
- Metadata trong draft bị **stale** sau khi copy thư mục (vd. `draft_meta_info.json.draft_fold_path` của `Day 459` vẫn trỏ project cũ) → phải ghi lại `draft_fold_path`, `draft_id`, `draft_name`, `draft_root_path`, `tm_draft_*`, `draft_cover`, `draft_json_file`.
- Danh mục Home dựa vào `root_meta_info.json` (`all_draft_store`, `draft_ids`) → clone phải đăng ký ở đó; CapCut đang chạy có thể ghi đè file khi thoát. Xử lý/kiểm chứng ở spike Phase 3 (đóng CapCut hoặc inject lúc CapCut chưa chạy, rồi xác nhận project hiện trong Home).
- Draft chứa bản sao `draft_content.json.bak`, `template.tmp`, `template-2.tmp` → clone phải nhất quán hoặc loại bỏ bản tạm.
- `materials.videos[].path` là đường dẫn tuyệt đối tới media; nhạc nền tham chiếu cache CapCut (`…\User Data\Cache\music\*.mp3`) — kiểm tra file còn tồn tại, nếu không đánh dấu `incompatible`.
- Phiên bản định dạng: lưu `new_version` (hiện `119.0.0`) và `app_version` (4.6.0) vào template; khác phiên bản đã kiểm chứng → cảnh báo/`incompatible` thay vì đoán.

## 7. Trạng thái triển khai
**Phase 2 (2026-11-29): đã triển khai đọc/phân tích/thư viện, read-only.** Có: phát hiện CapCut + drafts root; `draft_reader` (vai trò `main_video`/`title_text`/`background_music`/`original_audio`, confidence, warnings, status); bảng `templates`/`template_versions` với snapshot JSON nhẹ (`storage/templates/`), hash, version mới khi nguồn đổi; mapping rules có validate; template "Latest project" (`follow_latest`); API `/capcut/status`, `/templates*`; UI Templates + chọn template trong dock. Kiểm chứng trên dữ liệu thật: 74/74 project hiện có phân tích `ready` (1 project rỗng `incompatible`), tốc độ 30x và token `Day {day}` nhận đúng, băm toàn bộ thư mục draft nguồn không đổi sau import/refresh/xóa.
**Chưa có**: clone/patch draft và áp mapping vào timeline (Phase 3); `library_template`/`shared_link` chỉ là loại dữ liệu, chưa có luồng materialize; `preset` rời chưa hỗ trợ; Playwright e2e chưa chạy (đã chụp dock + trang Templates bằng Chrome thật).
