# Yêu cầu nghiệp vụ

## 1. Bối cảnh
Người dùng quay video học tiếng Anh (~10 phút) bằng OBS Studio, sau đó dựng bằng CapCut Desktop theo template lặp lại.
Dữ liệu thật quan sát trên máy phát triển (74/74 project CapCut hiện có đều giống nhau):

- Nguồn: file OBS `.mkv` 1280×720; project 1920×1080 @ 30 fps.
- Timeline: 1 track video (video quay, **tốc độ 30x** → 652 s thành ~21,7 s), 1 track text (tiêu đề `Day N` + dòng cố định, ~1,8 s), 1 track audio (nhạc nền cắt theo độ dài video).
- Tên project tăng dần theo ngày (`Day 459`, `Day 458`, …); người dùng hiện tự nhân bản project cũ và đổi media.

Hệ quả thiết kế: "template" trong thực tế là **project CapCut đã hoàn thiện gần nhất**; thời lượng timeline = thời lượng nguồn ÷ tốc độ.

> Lưu ý: nội dung trên là **một trường hợp sử dụng hiện tại**, không phải giới hạn của sản phẩm. Sau này người dùng sẽ edit nhiều loại video với nhiều template/preset/hiệu ứng/tốc độ khác nhau; mọi quy luật riêng phải nằm ở **template** (phân tích + mapping), không ở core.

## 2. Mục tiêu
Tiện ích tích hợp trực tiếp vào OBS giúp: nhận video vừa quay → chọn template CapCut → Start Editing → clone template, thay media, cập nhật timeline, điều khiển CapCut, export MP4 → hiển thị kết quả trong OBS. Mở rộng sau: đăng TikTok và hẹn giờ.

Mục tiêu mở rộng: người dùng edit một video mới bằng CapCut như bình thường → tool **phát hiện, phân tích, đề xuất** lưu phong cách đó thành template → người dùng xác nhận → dùng lại cho các video sau. Flow: *Edit thủ công trong CapCut → lưu project/preset → tool phát hiện và phân tích → so với template hiện có (fingerprint) → đề xuất lưu mới/cập nhật phiên bản → người dùng xác nhận → template vào thư viện.* Flow hằng ngày: *OBS quay → Stop (chỉ ghi nhận) → chọn template đã lưu → Start Editing → CapCut edit và export.*

## 3. Nghiệp vụ bắt buộc
1. **Stop Recording chỉ ghi nhận** đường dẫn + thông tin video. Không tự edit.
2. **Chỉ Start Editing** (người dùng chủ động bấm) mới bắt đầu xử lý.
3. Chọn video, chọn template, tùy chọn và Start Editing đều thực hiện **trong dock OBS**. Không buộc mở website/app riêng.
4. CapCut có thể được tool tự khởi chạy khi cần.
5. Template lấy từ CapCut và tái sử dụng; thiết lập một lần, dùng cho các video sau. Không mapping lại từ đầu mỗi lần.
6. Không sửa video gốc, không sửa/ghi đè template gốc; mỗi lần edit có project/phiên riêng, mở lại được trong CapCut.
7. Không báo thành công giả; có xử lý lỗi, fallback, Cancel, Retry.
8. Không hardcode quy luật của một loại video (tốc độ, `Day N`, số track…) vào core; chủ động phát hiện nhưng **không tự lưu** hay ghi đè template.
9. Không giả định tính năng chưa được CapCut hỗ trợ (đọc thư viện template cloud, export bằng CLI, …) là tồn tại.

## 4. Phạm vi chức năng
| Nhóm | Chức năng | Phase |
|---|---|---|
| OBS | Trạng thái kết nối, nhận sự kiện Stop Recording, đường dẫn video | 1 |
| Recording | Danh sách video, probe thời lượng/độ phân giải, chọn video khác, quét thư mục | 1 |
| Dock | Giao diện gọn trong OBS Custom Browser Dock | 1 |
| Template | Phát hiện/import project CapCut, thư viện, preview, phân tích, mapping | 2 |
| Edit (draft) | Clone template, thay media, tính lại timeline, Start Editing, job | 3 |
| Edit (UI) | Mở CapCut, export tự động, verify output, Cancel/Retry | 4 |
| Library | Lịch sử job, video hoàn thành, mở video/thư mục/project | 5 |
| Triển khai | Đóng gói Windows, tự khởi động, hướng dẫn cài dock | 6 |
| Đăng bài | TikTok Studio, hẹn giờ | 7 (tùy chọn) |

## 5. Ngoài phạm vi
Xây editor video, tái tạo template bằng FFmpeg/Remotion, đọc template cloud của CapCut khi không có draft, chạy trên macOS/Linux, đa người dùng/cloud.

## 6. Phi chức năng
Local-first, chi phí thấp, API chỉ lắng nghe 127.0.0.1, secret không vào Git, log chỉ metadata, một thao tác UI CapCut tại một thời điểm, mọi trạng thái tích hợp phản ánh đúng thực tế.
