# Cấu trúc repository

Ký hiệu: ✅ có · 🔜 sẽ tạo ở phase ghi bên cạnh.

```
backend/
  app/
    main.py                  ✅ app, lifespan (migrate; P1: khởi động OBS supervisor), phục vụ frontend/dist
    api/  router.py, schemas.py, dependencies.py
      routes/                ✅ health, system, obs, placeholders
                             ✅ recordings, obs (reconnect); 🔜 templates (P2), jobs (P3)
    core/                    ✅ config (OCCB_*), errors, logging
    domain/jobs.py           ✅ JobStatus + transition (+ test)
    models.py, database.py   ✅ JobRecord, RecordingRecord; 🔜 TemplateRecord (P2)
    services/                ✅ recordings, obs_intake; 🔜 templates (P2), jobs (P3)
    integrations/
      obs/                   ✅ Protocol + `websocket_gateway.py` (obsws-python, supervisor, heartbeat)
      media/                 ✅ ffprobe/OpenCV probe
      capcut/                ✅ Protocol; 🔜 discovery/draft reader (P2), draft cloner/patcher (P3), UI driver (P4)
    workers/capcut_worker.py ✅ lock dùng chung; 🔜 worker thật (P3–P4)
  alembic/versions/          ✅ 0001_create_jobs, 0002_recordings; 🔜 0003_templates (P2)
  tests/                     ✅ health, jobs, state machine, worker serialization, frontend serving
frontend/src/
  app.tsx, routeTree.tsx     ✅ shell quản trị + 7 route + route `/dock` không shell
  services/api.ts            ✅ client có type cho health/obs/recordings/system (`src/types/api.ts`); 🔜 templates/jobs
  features/{dashboard,editing,exports,jobs,recordings,settings,templates}/  .gitkeep → điền dần theo phase
  components/ui/, hooks/, types/
docs/                        tài liệu Source of Truth; docs/plans/ = plan từng phase
scripts/                     setup, doctor, dev, build, start, stop, test (PowerShell)
storage/                     dữ liệu runtime (ignored): recordings, projects (draft clone/snapshot), exports, cache, database, logs
templates/                   🔜 snapshot template đã import (ignored nếu chứa media/draft)
```

## Quy ước
- Một use-case = một service; route mỏng, chỉ validate + gọi service.
- Mọi tương tác ngoài tiến trình đi qua `integrations/*` sau Protocol để fake trong test.
- Migration mới cho mỗi thay đổi schema; không sửa migration đã phát hành.
- Frontend: mỗi `features/<tên>/` chứa component + hook + query của riêng tính năng; dùng chung ở `components/`, `hooks/`.
