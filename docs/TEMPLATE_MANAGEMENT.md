# Quản lý Template CapCut (Dynamic Template Management)

**Mục tiêu**: tool không phục vụ riêng một loại video. Người dùng edit video bằng CapCut như bình thường; tool **phát hiện**, **phân tích**, **đề xuất lưu thành template** và cho **tái sử dụng** cho video quay sau. Template đến từ CapCut; tool chỉ đọc, nhân bản và cập nhật media/thời lượng/biến trên bản clone. Không giả định mọi template trong thư viện CapCut đọc được dưới dạng draft.

> Ví dụ "video học tiếng Anh" (video quay tốc độ 30x + tiêu đề `Day N` + nhạc nền) chỉ là **một template** trong thư viện. Tốc độ, số track, mẫu text, quy tắc nhạc nền là **dữ liệu của từng template** (phân tích + mapping), **không** được hardcode trong core engine.

## 1. Nguyên tắc
1. **Tách nội dung và quy tắc**: nội dung video (file nguồn, thời lượng, số ngày, tên) là đầu vào mỗi lần edit; quy tắc chỉnh sửa (bố cục, tốc độ, hiệu ứng, font, mapping) là một phần của template.
2. **Core generic**: engine đọc *kiểm kê timeline* (inventory) của bất kỳ draft nào; mọi quy luật riêng nằm ở `mapping_json` của version template. Thêm loại template mới = thêm dữ liệu, không sửa code engine.
3. **Chủ động phát hiện, không tự lưu**: tool chỉ *đề xuất* (suggestion); người dùng xác nhận mới tạo template/phiên bản. Không bao giờ ghi đè template có sẵn.
4. **Bảo vệ gốc**: video gốc, project gốc, preset gốc chỉ đọc. Snapshot nằm ở `storage/templates/`.
5. **Không overengineering**: chỉ hiểu sâu thứ cần để thay media/thời lượng/biến; mọi thứ khác **giữ nguyên** (`keep_as_is`) khi clone.

## 2. Bốn loại nguồn template
| `kind` | Là gì | Tự động hóa | Xử lý |
|---|---|---|---|
| `draft_project` | Project CapCut đã lưu (thư mục draft có `draft_content.json`) | Đầy đủ (clone + patch JSON) | Nguồn chính; phát hiện tự động, đề xuất lưu |
| `library_template` | Template dựng sẵn trong thư viện/cloud CapCut | Không đọc trực tiếp | `needs_materialization`: dùng template trong CapCut tạo project → thành `draft_project` |
| `shared_link` | Link/deeplink chia sẻ (`draft_deeplink_url`) | Chưa xác nhận | Lưu tham chiếu, materialize như trên |
| `preset` | Preset CapCut lưu từ **Compound clip → Save preset** (Media › Yours › Your presets) | Chưa biết định dạng | Xem §8 |

Khuyến nghị: workflow ổn định nhất là **project đã edit xong trong CapCut** → lưu làm template. Preset/compound clip dùng được *bên trong* project (nằm trong draft nên được giữ nguyên).

## 3. Mô hình dữ liệu
- `templates`: `id, name, kind, source_path, status, follow_latest, is_default, current_version_id, last_used_at`.
- `template_versions`: `version, content_hash` (đổi khi nội dung draft đổi), **`fingerprint`** (đổi khi *phong cách* đổi), `features_json`, `snapshot_path`, `analysis_json`, `mapping_json`.
- `draft_observations`: bộ nhớ của watcher — `path, content_hash, fingerprint, mtime, size, matched_template_id`.
- `template_suggestions`: đề xuất đang chờ/đã xử lý — `kind (new_style|new_version), fingerprint, draft_path (đại diện), member_count, matched_template_id, similarity, status (pending|accepted|dismissed), summary_json`.
Snapshot nhẹ: chỉ `draft_content.json`, `draft_meta_info.json`, `draft_cover.jpg` (không copy media của video). Riêng package `captured_template` (phase 02c) còn chép nhạc nền vào `assets/` và có `manifest.json`; package này bất biến — `refresh` không bao giờ ghi lại nó, version mới chỉ sinh từ `update_mapping`/capture.

## 4. Phân tích: Timeline Inventory (generic)
`draft_reader` biến một draft bất kỳ thành **inventory**: mỗi segment của mỗi track là một *item* gồm `track_index, kind (video|audio|text|sticker|effect|…), start/duration, speed, keyframe_count`, các **tham chiếu vật liệu** (`extra_material_refs` được tra ngược vào *mọi* danh sách `materials.*` → `category:định danh bền` như hiệu ứng/animation/transition/filter/font/canvas), cùng thuộc tính kiểu dáng của text (font, cỡ chữ). Không cần biết trước từng loại hiệu ứng: loại nào cũng được ghi nhận theo category + id, và **giữ nguyên** khi clone.
Từ inventory, các **detector** (heuristic thay thế được, có `confidence`) gán vai trò *gợi ý*:
| Vai trò | Nhận diện | Mặc định khi áp mapping |
|---|---|---|
| `main_video` | segment video `local` dài nhất | **thay** bằng video mới; tốc độ/crop/scale/keyframe của segment **giữ nguyên** |
| `title_text` (text chính) | text có biến dạng **counter** (`<từ> <số>` → mẫu `Day {n}`) hoặc text đầu tiên | thành *variable* theo mapping |
| `background_music` / `original_audio` | `audios.type == music / extract_music` | policy `trim|loop|stop|keep` |
| `overlay/intro/outro/other` | segment còn lại | giữ nguyên; neo theo đầu/cuối/`span_main` (Phase 3) |

Với `background_music`, `trim` căn nhạc theo thời lượng video: cắt bớt nếu nhạc dài hơn và lặp vùng nguồn đã chọn nếu nhạc ngắn hơn. `loop` cũng lặp nhạc ngắn; `stop` để phần video còn lại không có track nhạc này. Việc lặp chưa tạo crossfade hoặc khớp nhịp.
Cảnh báo (warnings): `unverified_format_version`, `missing_media:<role>`, `multiple_video_candidates`, `no_video_track`, `cloud_template_not_materialized`, `contains_compound_clip` (nội dung bên trong không phân tích, giữ nguyên)…
**Chưa hiểu** (đối tượng lạ, không xác định được `main_video`): trạng thái `needs_mapping` — người dùng chọn thủ công item làm media chính trong UI **một lần**; mọi item khác `keep_as_is`. Đây là phương án dự phòng cho preset/template chưa phân tích tự động.

## 5. Dynamic Template Mapping (`mapping_json`, theo từng version)
```
main_video:   { replace: true }
variables:    [ { slot_id, kind: counter|text|filename|date, pattern: "Day {n}", source: auto_increment|manual|filename|date|keep, keep_other_lines } ]
audio:        [ { slot_id, policy: trim|loop|stop|keep } ]
fit_to_template: { policy: fail|trim|speed_adjust }
export:       { resolution, fps, output_dir }
```

Thư mục xuất của job mới dùng cài đặt chung **Default export folder** trong Settings
hoặc dock OBS. `export.output_dir` cũ được giữ để đọc phiên bản template cũ, nhưng
không còn quyết định thư mục của job mới. Đường dẫn đầy đủ được chốt khi Start Editing;
đổi cài đặt sau đó chỉ ảnh hưởng job mới. Xem [kế hoạch](plans/default-export-folder.md).
Mặc định được **suy ra từ phân tích**, không từ hằng số trong code; người dùng sửa một lần và lưu trong version. Version mới giữ lại mapping cũ nếu còn hợp lệ. (Mapping kiểu cũ `title/background_music` được tự chuyển đổi khi đọc.)

## 6. Template Fingerprint
Mục đích: nhận biết nhiều project **cùng phong cách** để không lưu trùng, và biết khi nào là *biến thể* của template đã có.
- **Features** (tập token, đã loại nội dung): `canvas:WxH`, `fps:N`, `t<i>:<type>`, `t<i>s<j>:speed=<x>`, `clip.*` (scale/vị trí/xoay), tham chiếu vật liệu `ref=<category>:<type>` + định danh bền (`resource_id`/`effect_id`), kiểu text (font, cỡ chữ, **nhóm màu**), `kf` — **không** gồm đường dẫn media, nội dung text, thời lượng, uuid, thiết lập âm thanh nội bộ của CapCut.
- `fingerprint = sha256(sorted(features))` → bằng nhau = cùng phong cách.
- **Similarity** = Jaccard của hai tập features:
  - `≥ 0.9` → **cùng phong cách** (kể cả fingerprint khác do nhiễu nhỏ) → không đề xuất, gom vào cùng nhóm.
  - `0.75–0.9` → **biến thể** → đề xuất *cập nhật phiên bản* của template giống nhất.
  - `< 0.75` → **phong cách mới** → đề xuất *Save as Template*.
- Ví dụ thực: 74 project hiện có chung một fingerprint → **một** đề xuất "phong cách dùng bởi 74 project", không phải 74.

## 7. Phát hiện chủ động & đề xuất (Watcher)
Luồng: **Edit thủ công trong CapCut → Lưu project → Watcher phát hiện → phân tích → so với thư viện → tạo suggestion → người dùng xác nhận → template hiện trong thư viện.**
- Watcher là thread **polling** (không thêm dependency) mỗi `OCCB_DRAFT_WATCH_SECONDS` (mặc định 15; 0 = tắt) quét drafts root; chỉ phân tích project có `draft_content.json` đổi (mtime/size) và **ổn định ≥ 5 s** (CapCut tự lưu liên tục). Bỏ qua project rỗng và project do chính tool tạo (tiền tố `OCCB-`).
- Lần quét đầu: gom nhóm theo fingerprint (không tạo hàng chục suggestion).
- `dismissed` theo fingerprint: không hiện lại cho tới khi fingerprint đổi.
- **Accept** `new_style` → tạo template (đặt tên, tùy chọn *đặt làm mặc định*); **accept** `new_version` → thêm phiên bản mới cho template khớp (phiên bản cũ giữ nguyên, `source_path` trỏ project mới). Không bao giờ ghi đè.
- **Template mặc định** (`is_default`): được dock chọn sẵn; template đầu tiên tự là mặc định.

## 8. Preset và Compound clip (nghiên cứu, 2026-11-29)
- Quy trình (nguồn bên thứ ba, chưa có tài liệu chính thức; nhãn "Device" chưa xác nhận): tạo **Compound clip** trong timeline → chuột phải **Save preset** → xuất hiện ở *Media › Yours › Your presets* (có thể thêm vào timeline bằng *Import*).
- Lưu trên máy: thư mục preset (Settings › Draft › "Preset save path"; máy dev `…\CapCut\User Data\Presets\{Adjust,Combination,Text_V2}`). **Hiện rỗng** → chưa có file mẫu để biết định dạng.
- Xử lý hiện tại: `GET /capcut/presets` chỉ **liệt kê** (loại, tên, thời điểm, kích thước), đánh dấu `format: unknown`; **không** phân tích nội dung. Compound clip *bên trong draft* được nhận qua cảnh báo `contains_compound_clip` và giữ nguyên.
- **Spike cần làm khi có mẫu**: người dùng lưu một preset Combination; kiểm tra file sinh ra (định dạng, có tham chiếu draft nội bộ không) rồi mới quyết định hỗ trợ `preset` như nguồn template hay chỉ dùng qua project.

## 9. Import thủ công, snapshot, "Latest project"
Vẫn hỗ trợ: import theo đường dẫn, từ danh sách phát hiện, và template `follow_latest` ("Latest project" = project mới nhất không do tool tạo). Drafts root: `draft_root_path` trong `root_meta_info.json → all_draft_store` (không phải `root_path`). Đọc luôn **read-only**; test băm thư mục nguồn trước/sau.

## 10. Thời lượng (áp dụng ở Phase 3, dữ liệu lấy từ phân tích/mapping)
`target_duration = source_duration ÷ speed` (speed của segment chính, giá trị lấy từ template, **không** mặc định 30x), làm tròn theo khung hình `1/fps`. Nhạc: `trim|loop|stop|keep`; text/intro neo đầu; outro dịch ra cuối; overlay phụ thuộc video kéo/co theo. Template thời lượng cố định: `fit_to_template` = `fail` (mặc định, chuyển `WAITING_FOR_USER`) | `trim` | `speed_adjust` — không tự cắt/kéo dài ngầm.

## 11. Gotcha khi clone (Phase 3)
Metadata bị stale sau khi copy (`draft_fold_path`, `draft_id`, `draft_name`, `draft_root_path`, `tm_draft_*`, `draft_cover`, `draft_json_file`); đăng ký vào `root_meta_info.json` (CapCut đang chạy có thể ghi đè khi thoát); bản tạm `.bak`, `template*.tmp`; media tuyệt đối trong `materials.*.path`; nhạc cache CapCut có thể không còn; lưu `new_version`/`app_version` để cảnh báo khi khác phiên bản đã kiểm chứng.

## 12. Trạng thái triển khai
- **Phase 2 (xong)**: phát hiện CapCut/drafts root, `draft_reader`, thư viện + snapshot + version theo hash, API/UI. Kiểm chứng trên 74 draft thật.
- **Phase 2B (xong, 2026-11-29)**: inventory generic, fingerprint + similarity, watcher polling, đề xuất `new_style`/`new_version` (gom nhóm theo độ tương đồng), accept/dismiss, template mặc định, mapping generic (`variables[]`, `audio[]`, tự chuyển mapping cũ), liệt kê preset, UI (Templates + dock). Kiểm chứng live: 74 draft → 1 đề xuất (74 thành viên). Chi tiết và các điều chỉnh: [plans/phase-02b-dynamic-template-management.md](plans/phase-02b-dynamic-template-management.md).
- **Ngưỡng tương đồng** (cấu hình): `OCCB_SAME_STYLE_THRESHOLD`=0.9, `OCCB_STYLE_SIMILARITY_THRESHOLD`=0.75. Features loại bỏ nhiễu đã biết: sắc màu chữ chỉ giữ *nhóm màu*, bỏ vật liệu nội bộ `sound_channel_mappings`/`vocal_separations`/`beats`/`speeds`.
- **Chưa có / chưa kiểm chứng**: clone/patch/áp mapping vào timeline (Phase 3); materialize `library_template`/`shared_link`; phân tích preset (thư mục rỗng); hiệu ứng/transition/keyframe/compound chưa có draft mẫu để kiểm chứng; Playwright e2e chưa chạy.
