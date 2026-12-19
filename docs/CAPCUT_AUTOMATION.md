# Tự động hóa CapCut

CapCut Desktop là engine edit và render duy nhất. Tool không tự render. Phase 4 đã có worker tuần tự và UIA driver fail-closed; xem [kế hoạch Phase 4](plans/phase-04-capcut-ui-export.md). Driver chỉ tiếp tục nếu nhận diện chính xác project và các control export bằng tên UI Automation. Phiên bản/control hiện chưa được nghiệm thu live; khi thiếu sẽ đưa job về fallback export thủ công.

## Ba tầng, kết hợp theo từng template
| Tầng | Cơ chế | Dùng khi | Độ tin cậy |
|---|---|---|---|
| A. Draft clone | Sao chép thư mục draft + patch JSON (media, thời lượng, text) | `draft_project` có cấu trúc đã phân tích | Cao, tất định, không cần UI |
| B. UI automation | `pywinauto` UIA tìm control theo class/bố cục (CapCut 4.6 không đặt tên control); click bằng PostMessage (không di chuột/đổi focus); hộp thoại chọn thư mục điều khiển bằng control có tên; CapCut chạy trên desktop Windows ẩn riêng (không hiện gì lên màn hình; nếu người dùng đã mở sẵn CapCut thì chỉ che trong suốt); tự đóng popup (vd. Version update); export thẳng vào thư mục đã lưu, tự đóng CapCut và hiện toast khi xong; sau thất bại tự đóng CapCut để lần sau chạy sạch | các control đúng phiên bản được UIA nhận diện | Đã chạy live từng bước; chưa nghiệm thu end-to-end nhiều lần; thiếu control thì fallback |
| C. Bàn giao thủ công | `WAITING_FOR_USER`: mở project sẵn sàng, người dùng export; tool phát hiện file và verify | A hoặc B thất bại/không hỗ trợ | Luôn khả dụng |
Không phụ thuộc một tầng duy nhất; mỗi job ghi tầng đã dùng và lý do fallback.

## Tầng A — Draft clone (Phase 3)
Clone chạy theo **mapping generic** của template ([TEMPLATE_MANAGEMENT](TEMPLATE_MANAGEMENT.md)): chỉ thay media chính, cập nhật `variables[]`, retime theo công thức dùng *tốc độ của template*, xử lý `audio[]`; **mọi item khác giữ nguyên** (kể cả hiệu ứng/animation/transition/compound clip chưa được hiểu). Không có hằng số riêng của một loại video trong engine.

Dữ liệu thật (CapCut 4.6.0, draft `new_version 119.0.0`): `draft_content.json` là **JSON thuần không mã hóa**, 15 KB/project mẫu; `canvas 1920×1080`, `fps 30`.
Các bước (khớp trạng thái job):
1. `VALIDATING` – video tồn tại/probe được; template `ready`; CapCut chưa mở draft đích; phiên bản định dạng đã kiểm chứng.
2. `CLONING_TEMPLATE` – copy snapshot template sang thư mục draft mới trong **drafts root** (`draft_root_path` trong `root_meta_info.json → all_draft_store`, không phải `root_path`), id/tên mới; ghi lại metadata (xem [gotcha](TEMPLATE_MANAGEMENT.md)); đăng ký vào `root_meta_info.json`.
3. `REPLACING_MEDIA` – cập nhật `materials.videos[0]`: `path`, `duration`, `width`, `height`, `material_name`, id; audio gốc nếu có.
4. `UPDATING_TIMELINE` – tính lại theo [công thức thời lượng](TEMPLATE_MANAGEMENT.md): segment video/âm thanh/nhạc, text token, `duration`, `tm_duration`; giữ nguyên mọi trường còn lại.
5. Kết quả: draft mở được trong CapCut → job `WAITING_FOR_USER` ("project ready") ở Phase 3; Phase 4 tiếp tục sang export tự động.
Ghi an toàn: ghi ra file tạm rồi đổi tên nguyên tử; giữ nguyên `draft_content.json.bak`; không bao giờ ghi vào draft gốc/snapshot.

**Spike bắt buộc đầu Phase 3** (trước khi code engine): (1) CapCut có nhận project tiêm vào `all_draft_store` khi đang chạy/đóng không và có ghi đè không; (2) có cần cập nhật `draft_virtual_store.json`/`key_value.json` không; (3) `pycapcut` 0.0.4 đọc/ghi được draft 119.0.0 không (nếu không → patcher tự viết, đã là phương án chính).

## Tầng B — UI automation (Phase 4)
- Khởi chạy CapCut (`CapCut.exe` — máy dev: `E:\Downloads\Aplication\CapCut\4.6.0.1754\`, tìm theo tiến trình/registry/đường dẫn thường gặp, không hard-code).
- Mở project từ Home theo tên, bấm Export, đặt thư mục/tên/độ phân giải theo cấu hình, chờ hoàn tất, đóng hộp thoại.
- **Một worker duy nhất** (`SerializedCapCutWorker`, khóa dùng chung) serialize mọi thao tác UI; không chạy nhiều job UI song song.
- CapCut dựng UI tùy biến; cây UIA có thể nghèo → spike: thử UIA trước, nếu không đủ thì phím tắt (Export) + nhận diện ảnh + phát hiện hoàn tất bằng file output (kích thước ổn định, ffprobe). Gắn **phiên bản UI đã kiểm chứng**; phiên bản khác → tầng C.
- Job được xếp qua một worker duy nhất; UI work chạy ngoài event loop và khóa toàn process.
- Driver giữ nguyên project khác đang mở, nhắm đúng project clone theo tên, cấu hình folder/tên/resolution/FPS qua control có tên. Timeout/phiên bản/control mơ hồ trả mã lỗi và fallback.
- Phát hiện kết quả dựa vào file MP4 thật xuất hiện ổn định + verify, không dựa vào việc dialog đóng hay progress bar đạt 100%.

## Verify output (`VERIFYING_OUTPUT`)
`POST /jobs/{id}/verify-output` nhận đường dẫn MP4 người dùng vừa export. Kiểm tra file tồn tại/không rỗng, có video+audio stream, duration ≈ thời lượng draft (`draft_meta_info.json.tm_duration`, ± 1 s), và resolution/FPS khớp mapping template đã ghim khi cấu hình có giá trị. Chỉ khi kiểm tra qua mới điền `output_path` và `COMPLETED`; thư mục project nằm riêng ở `draft_path`. Worker tự động cũng dùng cùng verifier sau khi file ổn định.

`POST /jobs/{id}/cancel` hủy ngay `QUEUED`/`WAITING_FOR_USER`; khi UI/export đang chạy, lưu yêu cầu và worker thực hiện ở checkpoint an toàn. CapCut không bị kill giữa lúc ghi file. Draft và candidate được giữ. `POST /jobs/{id}/retry` chỉ nhận job `FAILED`/`CANCELLED`, tái sử dụng recording/template version/text đã ghim nhưng tạo job và draft mới; caller phải gửi `Idempotency-Key` mới. Khi app khởi động lại, job đang dở chuyển sang `WAITING_FOR_USER`, không treo spinner hay báo hoàn tất.

## Xử lý lỗi
Mỗi bước có timeout; lỗi → `FAILED` kèm `error` có mã (`template_incompatible`, `capcut_not_found`, `export_timeout`, …); Cancel dừng an toàn (không kill CapCut khi đang ghi draft); Retry tạo job mới cùng đầu vào + draft mới (không ghi chồng). Template không hỗ trợ → thông báo rõ + đề xuất tầng C.

## Những điều **không** giả định
Không có CLI/API chính thức của CapCut để export; không đọc được template cloud nếu không có draft; export tự động chưa được kiểm chứng trên CapCut thật; pyCapCut bị pin 0.0.4 vì 0.1.0 là preview có breaking change.
