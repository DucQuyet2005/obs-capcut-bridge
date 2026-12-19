# Roadmap

## 2026-12-19 — CapCut chạy hoàn toàn ngầm (desktop ẩn) + nhận file export theo thư mục

- **Nguyên nhân hiện UI**: cơ chế "che" cũ (WinEvent hook làm cửa sổ trong suốt sau khi tạo) luôn có độ trễ; đo thực tế 9–12 cửa sổ CapCut lọt ra màn hình (cửa sổ chính, hộp thoại Export, popup), có lần cửa sổ chính không bị che suốt phiên.
- **Khắc phục**: khi CapCut chưa chạy, driver tạo một **desktop Windows riêng không hiển thị** (`CreateDesktopW`), khởi chạy CapCut lên đó (`CreateProcessW` + `lpDesktop`) và điều khiển bằng một thread gắn desktop đó (UIA client riêng cho thread). Không cửa sổ nào có thể xuất hiện trên màn hình người dùng. Phiên CapCut người dùng tự mở sẵn (không thể chuyển desktop) vẫn dùng cơ chế che cũ. Kết thúc luôn tắt mọi CapCut còn sót trên desktop ẩn.
- **Đã đo live (CapCut 4.6.0, draft Day 470, xuất ra thư mục tạm)**: 0 cửa sổ lọt ra màn hình; mở project ~40 s, export xong ~60 s, tổng ~111 s, MP4 đầy đủ, CapCut tự đóng.
- **Sửa nhận file**: CapCut tự đổi tên `Name(1).mp4` khi tên đã tồn tại ở thư mục nó nhớ → chờ **MP4 mới** xuất hiện trong thư mục (so với ảnh chụp trước khi bấm Export) rồi đổi về tên job; trước đây chờ đúng tên nên timeout.
- **Lỗi phát hiện khi chạy thật (job 28)**: CapCut ghi file tạm `<uuid>.mp4` rồi mới đổi sang `Name.mp4`; detector chộp file tạm → `FileNotFoundError` bị báo nhầm `capcut_launch_failed`. Đã bỏ qua file tên UUID, chỉ gói lỗi tạo desktop thành `capcut_launch_failed`, lỗi khác được log traceback.
- Backend 128 passed/1 skipped. Chưa xác minh: lần Start Editing đầy đủ từ dock trên bản đóng gói mới.

## 2026-12-17 — Sửa lô lỗi từ /code-review toàn bộ phase (A–G)

- A (export): chỉ đóng CapCut do chính job khởi động (phiên người dùng đang mở chỉ bị đóng cửa sổ editor); chờ export kiểm tra hủy; `stop()` báo luồng automation dừng; `start` dọn draft khi lỗi bất ngờ; `retryable` theo mã lỗi; xác minh thủ công từ chối file cũ hơn job hoặc thuộc job khác (`export_not_from_this_job`).
- B (template): `refresh` không còn ghi lại `captured_template`; một draft hỏng không làm hỏng danh sách khám phá; `import_draft` lỗi thì dọn thư mục version; `delete` chặn khi job đang dùng (`template_in_use`) và gán lại mặc định.
- C/D: khóa chung cho quét draft (watcher + POST scan); `accept` đánh dấu suggestion xong trước bước đặt mặc định; lifespan dừng đủ thành phần dù một thành phần lỗi.
- F (scripts): `stop-installed` đợi tiến trình thoát; `launch-installed` không mở bản thứ hai khi bản cũ đang khởi động và giữ log lần trước (`.log.1`).
- G: `.gitignore` thêm `storage/capcut_exe.cache`; `safe_filename`/`json_object` thành public; docs TEMPLATE_MANAGEMENT/MVP_FLOW khớp code.
- Chưa làm (cần CapCut thật hoặc quyết định): đặt Name/resolution/FPS qua UI; fade nhạc, guard tỷ lệ/audio tách/compound/speed; chuyển template cũ sang package mới; tách `ui_automation.py`; bảng `application_settings` đi ngược câu "không thêm bảng mới" của phase 5; `/templates/latest` còn gọi `refresh` cho template follow_latest; lô E (frontend) và Playwright e2e.

## 2026-12-17 — Review toàn bộ phase: dọn trạng thái sau thất bại

- Review (/code-review từ commit đầu) phát hiện: sau lỗi giữa chừng CapCut vẫn mở nên lần sau gặp `capcut_session_ambiguous`; `_Veil` chỉ trả alpha nên cửa sổ còn sót vẫn click-through; Cancel khi đang lỗi làm job kẹt EXPORTING.
- Đã sửa: lỗi sau khi mở project thì đóng CapCut (draft giữ nguyên); `_Veil.__exit__` bỏ WS_EX_TRANSPARENT/NOACTIVATE; `_mark_manual_fallback` chuyển CANCELLED nếu đang có yêu cầu hủy; thông báo `export_destination_exists` nêu cách xử lý.
- Còn mở (ghi nhận, chưa làm): trùng tên `<tên>.mp4` còn trong thư mục vẫn dừng WAITING_FOR_USER vì chưa đổi được ô Name của CapCut; `stop()` chưa dừng luồng automation; resolution/FPS chỉ verify sau; `build_output_path` cũ; tách `ui_automation.py` (804 dòng); nghiệm thu end-to-end nhiều lần và phase 5/6 live.

## 2026-12-17 — Sửa `capcut_export_control_unavailable` ở lần chạy đầu sau khi bật máy

- Nguyên nhân (Day 470): `_wait_for_editor` trả về ngay khi cửa sổ editor (`MainWindow`) xuất hiện, nhưng thanh công cụ (có `ExportButton`) được dựng sau; lần chạy đầu sau khi bật máy CapCut khởi động nguội nên chậm hơn nhiều, driver tìm nút quá sớm. Khảo sát live sau đó: nút có mặt.
- Đã triển khai: chờ `ExportButton` tới tối đa max(timeout job, 180 s), vừa chờ vừa đóng popup; tìm thấy thì chờ thêm 2 s rồi mới bấm. Đã thử live: hộp thoại mở sau 3,4 s.

## 2026-12-16 — Sửa `capcut_export_dialog_unavailable` do popup "Version update"

- Nguyên nhân (Day 469, khảo sát live): CapCut hiện cửa sổ modal "Version update" che editor nên click Export bị chặn; sau khi đóng popup, click đầu tiên vẫn bị một popup Qt tạm nuốt, phải click lần 2 mới mở hộp thoại.
- Đã triển khai: `_dismiss_popups` gửi WM_CLOSE (tương đương nút X) cho mọi cửa sổ thông báo của CapCut có tiêu đề khác "CapCut"/"Export"/"Select exporting path", trước khi bấm card project và trước mỗi lần bấm Export; bấm Export lặp lại mỗi ~4 s tới khi hộp thoại mở (tối đa 60 s), chờ nút của hộp thoại xuất hiện. Đã thử live: hộp thoại mở sau 1,7 s.
- CI: workflow cài thêm extra `obs`, `capcut` (trước đó thiếu `obsws_python` nên mọi lần push fail).

## 2026-12-13 — Che CapCut bằng WinEvent hook (giảm nhấp nháy)

- Nguyên nhân còn nhấp nháy: cơ chế che cũ quét 100 ms/lần nên cửa sổ mới (khởi động, Export, chọn thư mục, Home khi đóng) kịp hiện; ngoài ra đổi style cửa sổ khác tiến trình là lời gọi đồng bộ, CapCut đang khởi động làm treo luồng che.
- Đã triển khai: `SetWinEventHook` (CREATE/SHOW/FOREGROUND) che cửa sổ ngay khi tạo; mỗi cửa sổ xử lý ở luồng riêng (không chặn hook); cache PID không phải CapCut; WS_EX_TRANSPARENT|NOACTIVATE để không nhận chuột/focus; trả foreground nếu CapCut giành.
- Đo live khởi động nguội: 97 cửa sổ được che, foreground không đổi; còn ~12 mẫu (lấy mẫu ~20 ms) cửa sổ chưa kịp trong suốt trong lúc CapCut khởi động bận — chưa đạt 0 tuyệt đối.

## 2026-12-13 — Export thẳng vào thư mục, tự đóng CapCut, thông báo thành công

- Nguyên nhân `PermissionError` (job 20): CapCut export xong nhưng vẫn giữ MP4 (màn Share "Generating"), lệnh chuyển file khỏi thư mục staging bị WinError 32. File thật đã được tạo.
- Đã triển khai: bỏ thư mục staging — chọn thẳng thư mục xuất đã lưu, CapCut ghi `<tên project>.mp4` (vd `Day 467.mp4`); chờ file ổn định và `__capcut_export_temp_folder__` biến mất; đóng CapCut êm (WM_CLOSE lặp tới khi thoát, vì đóng editor chỉ về Home — thử live thoát trong 5 s); đổi tên nếu đường dẫn job khác; job lỗi/hủy/chờ thủ công không còn giữ chỗ tên file (hết hậu tố `-0000NN`); toast Windows "Export thành công" sau khi ffprobe verify (`app/integrations/windows_toast.py`, qua PowerShell, không thêm dependency).
- Chưa nghiệm thu end-to-end trọn luồng mới.

## 2026-12-13 — Export chạy nền, không hiện lên màn hình

- Nguyên nhân `capcut_export_resolution_unavailable`: popup chọn độ phân giải là cửa sổ Qt tự đóng khi CapCut không active, nên không chọn được; đồng thời yêu cầu mới là không được hiện gì lên màn hình sau Start Editing.
- Đã triển khai: mọi click gửi bằng PostMessage vào cửa sổ (không di chuột, không đổi foreground — đã thử live với nút thư mục); trong suốt job, một luồng nền làm mọi cửa sổ CapCut trong suốt (alpha 0) và đẩy xuống dưới, khôi phục khi xong; CapCut được khởi chạy SW_SHOWNOACTIVATE. Bỏ bước chọn độ phân giải: giữ thiết lập CapCut nhớ (720P/30fps như các video cũ), ffprobe kiểm theo template; template trên máy dev đổi export sang 1280x720.
- Giới hạn: lúc CapCut khởi động có thể nhấp nháy <0,1 s trước khi bị che; chưa nghiệm thu end-to-end.

## 2026-12-13 — Tự động export qua hộp thoại Export (đã khảo sát UIA live)

- Nguyên nhân `capcut_export_dialog_unavailable`: nút `ExportButton` nhận UIA Invoke nhưng CapCut bỏ qua; `set_focus` không giành được foreground nên click rơi sang cửa sổ khác; code cũ tìm hộp thoại/ô theo tên trong khi CapCut 4.6 không đặt tên control.
- Khảo sát live: hộp thoại là cửa sổ top-level "Export" (`Qt622QWindowIcon`); Name tự điền tên project; nút thư mục (`LVButton` cạnh "Export to") mở hộp thoại Windows "Select exporting path" (Edit `1152`, nút `1` Select Folder, `2` Cancel); độ phân giải là `VEComboBox` đầu tiên, popup `LVPopupWindow` có 5 mục 480P/720P/1080P/2K/4K; nút dưới cùng: Export (trái), Cancel (phải).
- Đã triển khai: đưa CapCut lên foreground (thu nhỏ/khôi phục + kiểm tra), click thật nút Export, chọn thư mục staging rỗng `<thư mục xuất>/.occb-job-NNNNNN`, chọn độ phân giải theo template, bấm Export, chờ đúng một MP4 ổn định và thư mục tạm CapCut biến mất, rồi chuyển file sang đường dẫn job và để ffprobe verify. FPS giữ theo draft (30) và được ffprobe kiểm.
- Giới hạn: click thật chiếm chuột vài giây; CapCut phải ở Home (không mở sẵn project khác). Chưa nghiệm thu end-to-end một lần export đầy đủ.

## 2026-12-13 — Sửa `capcut_project_card_unavailable`

- Nguyên nhân: driver đếm project trùng tên theo `draft_meta_info.json` từng thư mục, nhưng Home CapCut hiển thị tên từ catalog `root_meta_info.json`. Project cũ đổi tên trong CapCut (thư mục `Day 462` còn `draft_name` nội bộ "Day 467") làm driver chờ 2 thẻ trong khi Home chỉ có 1.
- Đã sửa: đếm và chọn project mới nhất theo catalog CapCut (`draft_name`, `tm_draft_modified`). Chưa nghiệm thu: hộp thoại Export chưa khảo sát UIA.

## 2026-12-13 — Sửa `capcut_ui_version_unsupported` (WAITING_FOR_USER 90%)

- Nguyên nhân: lệnh đọc ProductVersion của CapCut.exe quá timeout 3 s, code rơi về tên thư mục (`4.6.0.1754`) không có trong danh sách cho phép (`4.6.0.37651808da1`), nên driver từ chối chạy.
- Đã sửa: timeout 20 s; danh sách mặc định chấp nhận cả hai dạng của cùng bản 4.6.0. Chưa nghiệm thu: hộp thoại Export vẫn chưa khảo sát UIA, bước cấu hình export còn dựa tên control và có thể dừng ở `capcut_export_dialog_unavailable`.

## Mở project qua Home + sửa "Link media" — 2026-12-12

Thử trên CapCut thật (4.6.0): (1) khởi động có hộp thoại *Version update* che Home — driver nay đóng nó; (2) cây UIA không có tên nhưng có **class** ổn định: `HomePageOpenProjectItem`, `ExportButton`, `MainWindow_*`; ô tìm kiếm Home (`Edit`) nhận chữ qua UIA và lọc đúng project; click thẻ mở được editor (~15 s; tiêu đề cửa sổ chỉ là "CapCut"); (3) **nguyên nhân Link media**: bản clone còn tên/độ dài/đường dẫn video cũ trong `materials.videos[].material_name/duration`, `draft_meta_info.json → draft_materials` và `template-2.tmp`; cloner nay cập nhật cả ba và bỏ `draft_content.json.bak` của template. Driver mở project bằng lọc tên + kiểm tra thư mục đĩa (số thẻ khớp, project mới nhất) và dừng với `capcut_media_missing` nếu CapCut vẫn báo Link media. Nút Export bấm qua class `ExportButton`. Backend 120 passed/1 skipped. **Chưa xác minh**: sau bản sửa CapCut có thật sự hết báo Link media không (lần thử bị lẫn vì CapCut tự khôi phục project cũ và người dùng đang dùng máy); hộp thoại Export chưa khảo sát nên tự động export vẫn dừng ở `WAITING_FOR_USER`. CapCut đóng êm mất ~20–30 s và có thể tự mở lại project gần nhất khi khởi động.

## Tên project theo chữ đã nhập + nhớ đường dẫn CapCut — 2026-12-12

Thư mục/tên project CapCut nay lấy đúng chữ nhập ở dock (ví dụ `Day 465`, trùng thì `Day 465 (2)`), không còn `OCCB-…`. Project do tool tạo được nhận diện bằng file `.occb-generated` (vẫn hiểu tiền tố cũ). Đường dẫn CapCut tìm được sẽ lưu ở `storage/capcut_exe.cache` (tắt: `OCCB_CAPCUT_EXE_CACHE=off`) và timeout dò shortcut tăng lên 20 giây, vì job 13 báo `capcut_not_found` khi khởi động. Backend 118 passed/1 skipped. **Chưa làm/chưa kiểm chứng**: mở CapCut nhanh hơn (khởi động lạnh đo được 7–26 s), mở project và Export tự động (Home/Export không có tên control; ô tìm kiếm Home nhận chữ qua UIA và lọc đúng 1 project, click mở project chưa xác nhận).

## Default export folder — 2026-12-07

Implemented shared Settings/dock export folder form, SQLite persistence, writable
folder validation, direct MP4 destinations with collision suffixes, and destination
pinning at Start Editing. New jobs ignore legacy template output_dir. Backend
115 passed/1 skipped; frontend 43 passed and required checks passed. One mocked-API
Edge interaction test passed. Standards/Spec review findings resolved. Packaged Windows
folder picker open/select/cancel verified; live CapCut export acceptance remains pending.
See [plan](plans/default-export-folder.md).

## Phase 4: live acceptance blocker — 2026-12-06

CapCut discovery/attachment works, but unattended open/export does not: Home and
Export QML controls expose no accessible names. The diagnostic clone was opened
visually and one 720p/30fps MP4 with audio was produced; it fails the template's
1080p requirement and is not a completed verified job. The requested fully hidden,
single-output export with owned-instance closure requires an isolated Windows
worker session/VM and further implementation. Phase 4 is not complete; see its plan.

## Rà soát thực tế 2026-12-06 (Phase 1–6)

| Phase | Kết quả rà soát | Việc còn chờ nghiệm thu |
|---|---|---|
| 1 | Có 4 recording `READY`; video ở ảnh được DB xác nhận là `obs_event`. Dock nay lắng nghe lần đổi `last_event_at` khi OBS dừng, tải lại list và tự chọn recording mới nhất, đồng bộ với form edit. | Quay mới trong OBS để nghiệm thu end-to-end cơ chế tự chọn sau Stop. |
| 2 / 2B | Có dự án `Day 463` dạng `draft_project` và mẫu `Template english` dạng `captured_template`, có snapshot, là mặc định. | Xác nhận mapping/text/font trong CapCut trên video mới. |
| 3 | Code clone và Start Editing có test; dock chỉ cho chọn `captured_template`, tự thoát khỏi lựa chọn dự án thô đã lưu trong trình duyệt. | Người dùng bấm Start Editing với recording mới để xác nhận draft thật. |
| 4 | Worker/export/verifier/cancel/retry có code; test backend liên quan chạy đạt. | Chạy CapCut thật: mở đúng clone, export ngắn/dài, verify MP4, kiểm tra fallback và recovery. |
| 5 | Lịch sử/Exports/API có code; sửa lỗi mở thư mục artifact (`is_dir`), các test liên quan chạy đạt. | Dùng job thật để kiểm tra UI lịch sử, mở file/thư mục, retry/cancel và export library. |
| 6 | Đã đóng gói và cập nhật bản cài per-user; hash `.env` và database giữ nguyên; `/dock` trả HTTP 200 và asset mới; bật shortcut khởi động cùng Windows. | Kiểm tra thực tế sau lần đăng nhập Windows tiếp theo và dock trong OBS. |

Kiểm tra tự động gần nhất: backend Ruff + 98 passed, 1 skipped; frontend 41 passed, format/lint/typecheck/build đạt. Bản cài đã được đóng gói và cập nhật; `/health` đạt, OBS hiện connected, DB còn 5 recordings. Edge headless trên bản cài thật với trạng thái OBS giả lập xác nhận case watermark đã cũ: trước stop giữ ID 4, sau event stop chọn ID 5 và giữ template `Template english`. Video trong ảnh là `obs_event` nhưng dock đang giữ video cũ: cơ chế cũ chỉ dựa watermark ID lưu trong localStorage. Đã bổ sung phát hiện stop qua `last_event_at` sau khi backend đăng ký xong recording, refetch recordings và buộc chọn file mới nhất, không phụ thuộc watermark. **Còn chờ người dùng quay/dừng một video thật để nghiệm thu OBS → dock live**. Bản cài có 0 job, vì vậy Phase 4–5 **chưa được nghiệm thu end-to-end**. `needs_materialization` của mẫu captured vẫn là trạng thái snapshot chưa kiểm chứng live; backend cho phép áp dụng khi manifest là `captured_unverified`.

Nguồn sự thật về tiến độ. Cập nhật cuối mỗi phase và mỗi khi trạng thái task đổi. Ký hiệu: ✅ xong và đã kiểm chứng · 🟡 xong một phần/chưa kiểm chứng thật · ⬜ chưa làm · 🚧 đang làm.

## Bản sửa dock và nhạc ngắn — 2026-12-06

- Lỗi không tìm thấy CapCut: registry còn đường dẫn cũ ổ C, shortcut trỏ bản cài ổ E. Đã thêm dò shortcut Start Menu, phân biệt uninstaller/launcher với executable phiên bản thực tế. Dò trực tiếp xác nhận phiên bản 4.6.0.37651808da1; chưa nghiệm thu export tự động trong CapCut.

- Lỗi chọn recording sau Stop: backend công bố `last_event_at` chỉ sau khi đã đăng ký video; dock nhận sự kiện stop mới, tải lại danh sách và chọn recording mới nhất. Đã có kiểm thử frontend/backend và smoke test trên bản cài với trạng thái OBS mô phỏng; vẫn cần người dùng xác nhận một lần bằng OBS thật.
- Lỗi Start Editing khi nhạc ngắn hơn video: mapping `trim` nay tự lặp vùng nhạc đã chọn đến cuối video (hoặc cắt nếu nhạc dài hơn). Cách nối không có crossfade/beat matching. Đã thêm kiểm thử timeline; cần mở project sinh ra trong CapCut để nghiệm thu thực tế.

## Tổng quan phase
| Phase | Tên | Mục tiêu | Phụ thuộc | Trạng thái |
|---|---|---|---|---|
| 0 | Scaffold | Khung FastAPI/React/SQLite, máy trạng thái job, worker khóa UI, CI | — | ✅ |
| 1 | Nhận video từ OBS + Dock | Stop Recording → ghi nhận video; dock trong OBS; chọn video khác | 0 | 🟡 code xong, còn kiểm chứng live OBS ([plan](plans/phase-01-recording-intake-obs-dock.md)) |
| 2 | Template Library (read-only) | Phát hiện/import project CapCut, phân tích, mapping, preview | 1 (dock/UI), 0 | ✅ [plan](plans/phase-02-template-library.md) |
| 2B | Dynamic Template Management | Template generic (không hardcode loại video): inventory, fingerprint, phát hiện chủ động, đề xuất Save as Template/phiên bản, mặc định | 2 | ✅ [plan](plans/phase-02b-dynamic-template-management.md) |
| 3 | Draft Clone + Start Editing | Spike tương thích; clone draft, thay media, retime; job + Start Editing; kết thúc ở "project ready" | 1, 2B | 🟡 Một phần — template capture, timeline clone, Start Editing cơ bản; chờ nghiệm thu CapCut thật (xem [plan 2C/3](plans/phase-02c-03-active-template-english-learning.md)) |
| 4 | CapCut UI Automation + Export | Mở CapCut, export tự động, verify output, Cancel/Retry, fallback | 3 | 🟡 Đã triển khai worker/UIA fail-closed, verify, cancel/retry, recovery và fallback; automated tests + kiểm chứng live CapCut chưa chạy ([plan](plans/phase-04-capcut-ui-export.md)) |
| 5 | Job UX & Library | Lịch sử có lọc/phân trang, video đã xác minh, mở artifact, tiến trình/thông báo | 3–4 | 🟡 Code đã triển khai; automated tests và kiểm thử Windows còn chờ ([plan](plans/phase-05-job-ux-library.md)) |
| 6 | Đóng gói & triển khai | PyInstaller, cài per-user, tự khởi động tùy chọn, hướng dẫn OBS dock, doctor | 1–5 | 🟡 Code đã triển khai; kiểm thử gói cài đặt Windows còn chờ ([plan](plans/phase-06-windows-packaging.md)) |
| 7 | TikTok Studio (tùy chọn) | Đăng bài, hẹn giờ | 4–5 | ⬜ |

Lý do thứ tự: Phase 1 là điểm vào của toàn bộ flow (dock + video) và rủi ro thấp, kiểm chứng được ngay; Phase 2 phải có trước Phase 3 vì clone cần bản phân tích/mapping; Phase 3 chạy trên file nên tất định và có giá trị sử dụng (draft sẵn sàng) trước khi chấp nhận rủi ro UI automation ở Phase 4. Phase 5 gom UX job sau khi pipeline ổn định, tránh viết lại.

## Phase 1 — Nhận video từ OBS + Dock
**Trạng thái (2026-11-29): 🟡 T1–T9 ✅ đã kiểm chứng tự động + live một phần; T10 một phần; còn 1 việc của người dùng (kiểm chứng live Stop Recording).**
Đã kiểm chứng: backend 29 test + ruff xanh; frontend format/lint/typecheck/14 test/build xanh; chạy backend thật: `/obs/status` với OBS 31 thật (WebSocket tắt) → `disabled_or_unreachable`, không rò password; quét thư mục quay thật của profile Advanced → 4 file `.mkv` (probe khớp ffprobe: 651,95 s, 1280×720, 60 fps), quét lại idempotent, `jobs` rỗng; `/dock` phục vụ đúng và chụp ảnh ở 400 px.
**Đã kiểm chứng live (2026-11-29, người dùng thử trên OBS 31 với WebSocket bật)**: dock `Connected`; sau Stop Recording, video mới vào DB với `source=obs_event` khoảng 1 giây sau khi dừng quay (2 lần thử, `jobs` = 0 → Stop không tạo job). Lỗi phát hiện từ lần thử này và đã sửa: (1) dock không tự chọn video mới do `localStorage` giữ id cũ mãi mãi → nay tự chọn video `obs_event` mới nhất khi có video mới, lựa chọn thủ công vẫn giữ cho tới video OBS tiếp theo; (2) API trả giờ UTC không có múi giờ nên dock lệch 7 giờ → nay mọi datetime trả UTC có hậu tố và dock hiển thị theo múi giờ local. **Chưa kiểm chứng**: `POST /system/pick-video` (hộp thoại tkinter) chưa bấm thử; Playwright `e2e/dock.spec.ts` viết nhưng chưa chạy.
**Việc còn lại của người dùng**: khởi động lại backend (`scripts/stop.ps1` rồi `scripts/start.ps1`) để nạp bản sửa múi giờ/chọn video, rồi quay thử lần nữa để xác nhận video mới tự được chọn.
- **Mục tiêu**: Stop Recording chỉ ghi nhận video; hiển thị trong dock OBS; chọn video khác.
- **Phạm vi**: OBS gateway, RecordingService, probe, API recordings, route `/dock`, thiết lập `.env`. Không gồm template/edit/job.
- **Task** (chi tiết + file ở plan): T1 config+migration+model · T2 media probe · T3 RecordingService (register/scan/list) · T4 API recordings + pick-video · T5 OBS gateway+supervisor · T6 `/obs/status` thật + lifespan · T7 frontend dock · T8 trang Recordings · T9 bất biến "stop không tạo job" · T10 đồng bộ tài liệu + kiểm chứng live.
- **Điều kiện hoàn thành**: backend lint+test xanh; frontend format/lint/typecheck/test/build xanh; sự kiện Stop từ fake gateway tạo đúng 1 `recordings` và 0 `jobs`; quét thư mục + probe chạy trên file `.mkv` thật; dock hiển thị đúng 4 trạng thái OBS; ghi rõ phần kiểm chứng live OBS (cần người dùng bật WebSocket).
- **Đầu ra**: dock dùng được; API `/recordings`, `/obs/status`.

## Phase 2 — Template Library
**Trạng thái (2026-11-29): ✅ hoàn thành — chi tiết tại [plans/phase-02-template-library.md](plans/phase-02-template-library.md).** Kiểm chứng: backend 54 test + frontend 20 test xanh; live trên 74 project CapCut thật → 74 `ready` (+1 rỗng `incompatible`), băm thư mục nguồn không đổi; dock/Templates chụp bằng Chrome thật. Còn mở: Playwright e2e chưa chạy; luồng materialize `library_template`/`shared_link` và `preset` rời chưa làm (không chặn Phase 3). Phase 1 vẫn chờ kiểm chứng live Stop Recording.
- **Mục tiêu**: biến project CapCut thành template tái sử dụng được, có phân tích và mapping tự động.
- **Task**: phát hiện drafts root (`root_meta_info.json`) · reader draft read-only + schema phân tích · gán vai trò (video chính/tiêu đề `Day N`/nhạc/speed) với confidence · bảng `templates`/`template_versions` + snapshot + hash · API + UI thư viện (preview `draft_cover.jpg`, trạng thái tương thích) · mapping rules lưu một lần · "Clone latest" mặc định · test bằng fixture đã ẩn danh từ draft thật.
- **Điều kiện hoàn thành**: import thành công project thật (74 project mẫu đều `ready`); phân tích đúng vai trò; không ghi gì vào draft gốc (test hash); UI chọn template trong dock.
- **Phụ thuộc kỹ thuật**: Phase 1 (UI dock, DB), tài liệu [TEMPLATE_MANAGEMENT](TEMPLATE_MANAGEMENT.md).

## Phase 2B — Dynamic Template Management
**Trạng thái (2026-11-29): ✅ hoàn thành — [plans/phase-02b-dynamic-template-management.md](plans/phase-02b-dynamic-template-management.md).** Kiểm chứng: backend 75 test, frontend 32 test; live 74 draft thật → 1 đề xuất (74 thành viên) → accept → quét lại 0 đề xuất; hash nguồn không đổi; UI chụp bằng Chrome. Phát hiện khi chạy thật: fingerprint ban đầu cho 31 nhóm vì nhiễu (sắc màu, thiết lập âm thanh nội bộ) → đã sửa bằng nhóm màu, bỏ vật liệu nội bộ, gom nhóm theo độ tương đồng. Lý do chèn: mục tiêu mở rộng thành công cụ tiếp nhận *nhiều phong cách edit do người dùng tạo* (không chỉ video học tiếng Anh 30x/`Day N`). Phase 2 còn hardcode `Day {day}` và chỉ nhận video/text/audio, chưa có fingerprint, phát hiện chủ động, Save as Template, mặc định.
- **Mục tiêu**: Edit trong CapCut → watcher phát hiện → phân tích (inventory) → fingerprint → đề xuất lưu/cập nhật → người dùng xác nhận → chọn trong dock.
- **Task**: B1 fingerprint · B2 reader generic · B3 mapping generic · B4 DB+default+version từ draft · B5 suggestion service · B6 watcher+API+presets · B7 frontend · B8 kiểm chứng live + docs.
- **Điều kiện hoàn thành**: xem plan (74 draft thật → 1 suggestion; không ghi đè; hash nguồn không đổi; core không chứa hằng số của một loại video).
- **Còn mở (không chặn Phase 3)**: spike định dạng preset (cần người dùng lưu một Compound-clip preset mẫu); materialize template cloud/link; hiệu ứng/transition/keyframe/compound chưa kiểm chứng vì chưa có draft mẫu; Playwright e2e chưa chạy.

## Phase 3 — Draft Clone + Start Editing
- **Mục tiêu**: Start Editing tạo draft CapCut mới đúng thời lượng, mở được trong CapCut.
- **Phụ thuộc mô hình Phase 2B**: clone dựa trên `mapping_json` generic (`variables[]`, `audio[]`, `fit_to_template`), tốc độ/thời lượng lấy từ phân tích của template (không mặc định 30x), item không hiểu → `keep_as_is`.
- **Task**: **spike** (CapCut nhận draft tiêm vào `root_meta_info.json`? ghi đè? `pycapcut` 119.0.0?) · draft cloner + metadata rewrite · media replacement · timeline retime (công thức ÷ speed, nhạc trim/loop, text token, intro/outro) · bảng `jobs` mở rộng + `job_events` · `JobService`/runner + endpoint Start Editing (chỉ nơi tạo job) · Cancel/Retry · UI dock: nút Start Editing, tiến trình · `WAITING_FOR_USER` "project ready" + nút mở project.
- **Điều kiện hoàn thành**: draft clone xuất hiện trong Home CapCut và mở/xuất được thủ công; thời lượng đúng công thức; template gốc/video gốc không đổi (hash).

## Phase 4 — UI Automation + Export
- **Trạng thái (2026-12-05): 🟡 Code Phase 4 và kiểm tra chất lượng đã xong; test chức năng + kiểm chứng live chưa chạy.** Backend Ruff, frontend format/lint/typecheck/build, OpenAPI syntax lint và Postman collection lint đạt. `draft_path` giữ project; `candidate_path` giữ MP4 chưa xác minh; `output_path` chỉ có MP4 đã xác minh. Worker tuần tự mở/export qua named UIA controls theo profile, kiểm tra stream/duration/resolution/FPS, hỗ trợ cancel/retry/recovery và fallback thủ công.
- **Điều tra UI**: CapCut 4.6.0.37651808da1 có cây QML accessibility nghèo. Driver đã dùng named controls và dừng khi thiếu/không duy nhất; các selector/profile cần nghiệm thu live. Không dùng tọa độ mù.
- **Còn lại**: automated tests và thử live CapCut với recording ngắn/dài; selector UIA có thể cần hiệu chỉnh theo evidence; xác nhận cancel/retry/recovery và source/template immutability. Governance lint cần Postman login nếu muốn chạy. Chi tiết tại [plan Phase 4](plans/phase-04-capcut-ui-export.md).
- **Điều kiện hoàn thành**: một job end-to-end ra MP4 đã verify trên CapCut thật; lỗi UI → `WAITING_FOR_USER`, không treo; Cancel/Retry/recovery không sửa nguồn hoặc template.

## Phase 5 — Job UX & Library
**Trạng thái (2026-12-05): 🟡 Đã triển khai code; chưa nghiệm thu.** Backend Ruff, frontend format/lint/typecheck/build, OpenAPI syntax lint, Postman collection lint và `git diff --check` đạt. Automated tests và kiểm thử mở file/folder trên Windows chưa chạy. Phase 4 cũng vẫn chờ automated tests và nghiệm thu CapCut thật.
- **Mục tiêu**: lịch sử job dễ theo dõi, thư viện chỉ gồm MP4 đã xác minh, và thao tác mở artifact an toàn.
- **Đã triển khai**: `GET /jobs` có lọc/trang/count; `GET /exports` chỉ liệt kê output đã xác minh; `POST /jobs/{id}/open` chỉ nhận target allowlist và tự tra đường dẫn từ DB; trang Overview, Jobs, Exports và Edit Video; tiến trình, cancel/retry, thông báo trong ứng dụng.
- **Còn chờ**: backend/frontend automated tests; kiểm tra live trên Windows cho mở source, draft folder, export và export folder; xác nhận các flow cancel/retry, missing export và thông báo. Chi tiết và checklist tại [plan Phase 5](plans/phase-05-job-ux-library.md).

## Phase 6 — Đóng gói & triển khai
**Trạng thái (2026-12-05): 🟡 Code đã triển khai; nghiệm thu một phần.** Đã build và chạy executable; nâng cấp bản cài hiện có đã migrate DB lên `0007_capcut_worker_recovery`, giữ `.env`/`storage`, API health đạt và `/dock` cùng JS bundle trả HTTP 200. Cài mới, tự khởi động, stop/gỡ, automated suites và reconnect dock bên trong OBS còn chờ. Chi tiết tại [plan Phase 6](plans/phase-06-windows-packaging.md).

## Phase 7 — TikTok Studio (tùy chọn)
Đăng video, hẹn giờ; chỉ làm khi 1–5 ổn định; cần nghiên cứu cơ chế đăng bài riêng (không giả định API khả dụng).

## Việc tồn đọng / nợ kỹ thuật đã ghi nhận
| Mục | Ghi chú | Xử lý ở |
|---|---|---|
| CapCut cài ở đường dẫn tùy chỉnh, registry trỏ đường dẫn cũ | backend dò config → registry → tiến trình đang chạy → đường dẫn thường gặp; khi CapCut đóng và registry lỗi thời cần đặt `OCCB_CAPCUT_EXE` (doctor.ps1 vẫn chỉ dò đường dẫn cố định) | người dùng; cải thiện Phase 4 |
| Pill trạng thái OBS trong dock bị cắt chữ ở 400 px | thông điệp đầy đủ nằm ở dòng gợi ý bên dưới | polish Phase 5 |
| Cổng 8765 có tiến trình đời scaffold | cần restart để chạy code mới | người dùng |
| Sandbox Codex không ghi được `.pytest_tmp` (ACL); `%TEMP%\pytest-of-*` bị từ chối | pytest dùng `--basetemp=.pytest_tmp` ở máy chính; không ảnh hưởng CI | theo dõi |

## Rủi ro mở (theo dõi)
| Rủi ro | Phase | Giảm thiểu |
|---|---|---|
| CapCut ghi đè `root_meta_info.json`/không nhận project tiêm vào | 3 | Spike đầu phase; tiêm khi CapCut đóng; fallback tạo draft rồi hướng dẫn mở |
| UI CapCut đổi giữa các phiên bản | 4 | Gắn phiên bản đã kiểm chứng; fallback thủ công |
| Template cloud không có draft | 2 | `needs_materialization`, không giả định đọc được |
| OBS Browser Dock chặn/hạn chế tính năng | 1 | Cùng origin, polling thuần HTTP; xác nhận live |
| `obsws-python` log password ở INFO | 1 | Tắt log mức INFO của thư viện (bắt buộc, có test) |

## Nhật ký tiến độ
- 2026-11-29: chuẩn hóa tài liệu; lập roadmap; bắt đầu Phase 1.
- 2026-11-29: Phase 2B hoàn thành: inventory + fingerprint + watcher + đề xuất Save as Template/phiên bản + template mặc định + UI. Lỗi tìm ra khi chạy thật và đã sửa: fingerprint nhạy với nhiễu → 31 nhóm thay vì 1.
- 2026-11-29: Định hướng mới: tool tiếp nhận nhiều phong cách edit (không chỉ video 30x). Nghiên cứu: preset `Presets/{Adjust,Combination,Text_V2}` rỗng nên chưa biết định dạng; draft 74/74 không có compound/effects/transitions → inventory phải generic. Chèn Phase 2B trước Phase 3; viết lại TEMPLATE_MANAGEMENT.
- 2026-11-29: Người dùng báo dock OBS vẫn không tự chọn video mới. Điều tra: bản code đúng (tái hiện bằng Chrome: video `obs_event` mới xuất hiện khi dock đang mở → tự chọn, kể cả sau khi chọn tay video cũ) nhưng dock trong OBS giữ JS cũ trong bộ nhớ (thẻ vẫn ghi "Latest recording" dù đang chọn video không mới nhất). Cách xử lý: tải lại dock (đóng/mở lại dock hoặc khởi động lại OBS) sau mỗi lần build; backend nay gửi `Cache-Control: no-cache` cho `index.html`. Chưa có cơ chế tự reload khi có bản build mới (ghi nhận, chưa làm).
- 2026-11-29: Hotfix Phase 1 sau thử live trên OBS thật: tự chọn video mới từ OBS event, giờ local đúng múi giờ; xác nhận nguồn `obs_event` qua DB. Test: backend 55, frontend 30.
- 2026-11-29: Phase 2 hoàn thành (3 lát Codex: discovery+reader, DB+service+API, frontend). Sửa sau nghiệm thu: drafts root lấy từ `draft_root_path` (giả định `root_path` sai); đường dẫn giữ nguyên hoa/thường (bỏ `normcase`, so khớp không phân biệt hoa thường). Phase 3 chưa bắt đầu; việc đầu tiên là spike CapCut.
- 2026-12-04: Bắt đầu lát Phase 2C/3 theo yêu cầu người dùng. Đã thêm capture template chủ động, version mapping bất biến, planner timeline, clone vào project riêng, đăng ký CapCut catalog, API/DB job idempotent và dock nhập text/Start Editing. Kiểm tra tự động: backend 78 passed/1 skipped; frontend 31 passed, format/lint/typecheck/build đạt. S0/G0 chưa đạt vì chưa xác nhận trực quan mở/sửa/xuất project trong CapCut; job dừng ở `WAITING_FOR_USER`, export tự động, cancel/retry, events và crash recovery còn ngoài phần hoàn tất.
- 2026-11-29: Phase 1 code hoàn thành (3 lát giao Codex: backend dữ liệu, OBS gateway, frontend dock). Sửa sau nghiệm thu: (1) `auth_failed` không còn nhầm với timeout, (2) quét thư mục theo chế độ output OBS (Advanced dùng `RecFilePath`), (3) pytest basetemp trong repo. Phase 2 là phase kế tiếp; chưa bắt đầu.
