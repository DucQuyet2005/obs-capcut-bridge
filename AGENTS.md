# OBS CapCut Bridge — quy tắc cho Codex / AI agent

Local-first Windows app: React/TypeScript, FastAPI, SQLite. Đọc `README.md`, `docs/REQUIREMENTS.md`, `docs/ROADMAP.md` và plan của phase hiện tại trong `docs/plans/` trước khi code; tài liệu Markdown là Source of Truth.

- Tích hợp không khả dụng phải trả trạng thái rõ ràng, không giả thành công. GUI/video dependencies là tùy chọn (extras trong `pyproject.toml`).
- **Stop Recording chỉ ghi nhận video; không tạo job.** Job chỉ sinh từ hành động Start Editing của người dùng.
- CapCut là engine edit/render. Không sửa draft/template/video gốc; luôn làm trên bản clone. Một worker serialize UI CapCut.
- Giữ secret và artifact runtime (`storage/*`, `.env`, media, DB, log) ngoài Git. Không commit/push.
- Chỉ sửa trong phạm vi task được giao; thêm test cho hành vi mới; không thêm dependency ngoài stack khi chưa được duyệt.
- Backend: `backend/app/{api,core,domain,integrations,services,workers}`; ruff line-length 100, Python 3.11. Frontend: React 19 + TanStack Router/Query, TypeScript strict, Prettier.
- Kiểm tra trước khi báo xong: `scripts/test.ps1`; trong `frontend/`: `bun run format:check`, `lint`, `typecheck`, `test`, `build`. Báo lại kết quả thật và mục chưa kiểm tra.

<API_TASKS>
Before responding to any non-trivial API engineering task — designing, implementing, mocking, testing, monitoring, documenting, or deploying an API or Postman Flow — read `postman/skills/api-builder/SKILL.md` and follow it. It is the default entry point for API work in this repository. Pure questions and trivial one-line edits do not need it.
</API_TASKS>
