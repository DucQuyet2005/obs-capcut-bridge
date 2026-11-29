# OBS CapCut Bridge — quy tắc cho Claude

Windows-native, local-first modular monolith. **CapCut sở hữu việc edit/render.** Bộ tài liệu Markdown trong `docs/` là Source of Truth: đọc `README.md` → `docs/REQUIREMENTS.md` → `docs/ROADMAP.md` (tiến độ + task kế tiếp) trước khi làm bất cứ việc gì. Mỗi thay đổi code phải cập nhật tài liệu liên quan và bảng tiến độ trong cùng phiên.

## Bất biến nghiệp vụ (không được phá)
- **Stop Recording chỉ ghi nhận video.** Không bao giờ tạo job/edit tự động. Chỉ hành động Start Editing của người dùng (trong dock OBS) mới tạo job.
- Thao tác chọn video, template, Start Editing diễn ra **trong dock OBS**; không bắt người dùng mở web/app riêng để bắt đầu edit.
- Template lấy từ CapCut (draft/project của CapCut). Không dựng lại editor, không tái tạo template bằng FFmpeg/Remotion.
- Không sửa/ghi đè video gốc hay template/draft gốc; mỗi lần edit tạo project (draft) riêng.
- Không bao giờ báo thành công giả: tích hợp chưa chạy thật phải báo trạng thái rõ ràng (`unavailable`, `not_implemented`, …). Job chỉ `COMPLETED` sau khi verify output.
- Không phụ thuộc một cơ chế automation duy nhất: draft clone → UI automation → bàn giao thủ công (`WAITING_FOR_USER`).
- Một worker duy nhất serialize mọi thao tác UI CapCut.

## An toàn & repo
- Credentials chỉ ở local (`.env`); loại trừ secret và media/database/cache/logs runtime khỏi Git. API chỉ bind 127.0.0.1.
- Không mở rộng Technology Stack khi chưa có lý do ghi trong `docs/TECH_STACK.md`; không overengineering.
- Không đọc nội dung nhạy cảm của draft vào log; log chỉ metadata.

## Quy trình làm việc
- Phân biệt rõ *đã triển khai* và *còn trong kế hoạch* trong mọi tài liệu.
- Không sang Phase tiếp theo khi Phase hiện tại chưa đạt điều kiện hoàn thành hoặc còn vướng mắc chưa ghi nhận trong `docs/ROADMAP.md`.
- Kiểm tra: `scripts/test.ps1` (ruff + pytest) và trong `frontend/`: `bun run format:check && bun run lint && bun run typecheck && bun run test && bun run build`.
- Khi dùng `/codex-brain-hands`: Claude lập plan + nghiệm thu, Codex viết code theo lát ≤ ~8 phút; Codex không commit/push.
