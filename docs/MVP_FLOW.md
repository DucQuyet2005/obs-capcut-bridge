# Flow MVP

```
OBS Recording → Stop Recording → [ghi nhận video] → chờ người dùng → chọn template → Start Editing
   → clone template → thay media → cập nhật timeline → mở CapCut → export MP4 → verify → hoàn thành
```

## 1. Giai đoạn "Ghi nhận" (không tạo job)
1. OBS phát `RecordStateChanged` (`OBS_WEBSOCKET_OUTPUT_STOPPED`, kèm `outputPath`) → backend tạo bản ghi `Recording` (`source=obs_event`), probe bằng ffprobe (fallback OpenCV).
2. Nếu OBS WebSocket không khả dụng: quét thư mục quay (`source=folder_scan`) hoặc người dùng chọn file (`source=manual`).
3. Dock hiển thị video vừa quay. **Không có job nào được tạo ở bước này** (có test bất biến).

## 2. Giai đoạn "Chuẩn bị" (trong dock)
Chọn video (mặc định: mới nhất) → chọn template (mặc định: template dùng gần nhất) → tùy chọn (tiêu đề/ngày, chính sách nhạc nền, thư mục output).

## 3. Giai đoạn "Edit" — chỉ bắt đầu khi bấm Start Editing
Máy trạng thái job (`backend/app/domain/jobs.py`):

| Trạng thái | Ý nghĩa | Phase |
|---|---|---|
| QUEUED | Job được tạo bởi Start Editing | 3 |
| VALIDATING | Kiểm tra video, template, CapCut/phiên bản | 3 |
| CLONING_TEMPLATE | Sao chép draft template sang draft mới | 3 |
| REPLACING_MEDIA | Thay media chính, cập nhật metadata | 3 |
| UPDATING_TIMELINE | Tính lại thời lượng track, nhạc, text | 3 |
| OPENING_CAPCUT | Khởi chạy/mở project trong CapCut | 4 |
| EDITING | Thao tác UI theo template (nếu cần) | 4 |
| EXPORTING | Export MP4 | 4 |
| VERIFYING_OUTPUT | ffprobe: MP4 có video+audio và duration khớp draft | 4 |
| COMPLETED | Chỉ sau khi verify output thành công | 4 |
| WAITING_FOR_USER | Bàn giao thủ công (mở project, tự export) hoặc cần xác nhận | 3–4 |
| FAILED / CANCELLED | Lỗi / người dùng hủy; có Retry tạo job mới từ cùng đầu vào | 3–4 |

Phase 3 kết thúc ở "draft sẵn sàng" (`WAITING_FOR_USER`). Hiện người dùng mở draft trong CapCut và export thủ công; sau đó `POST /jobs/{id}/verify-output` xác minh MP4. `draft_path` là project CapCut, `output_path` chỉ là file MP4 đã xác minh. Tự động mở/export và UI Cancel/Retry chưa triển khai; xem [Phase 4 plan](plans/phase-04-capcut-ui-export.md).

## 4. Giai đoạn "Hoàn thành"
Lịch sử job, danh sách video đã xuất; mở video / thư mục / project CapCut; (sau này) đăng TikTok.

## 5. Trạng thái triển khai
Xem [ROADMAP.md](ROADMAP.md). Phase 4 đã có kiểm tra MP4 thủ công qua API; worker UI CapCut thật chưa triển khai.
