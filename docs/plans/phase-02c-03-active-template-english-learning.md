# Kế hoạch trình duyệt: lưu template chủ động và tái sử dụng cho video học tiếng Anh

- Ngày lập: 2026-12-04.
- Trạng thái: **ĐÃ ĐƯỢC YÊU CẦU TRIỂN KHAI — đang thực hiện; chưa nghiệm thu**.
- Phạm vi đề xuất phê duyệt: Phase 2C + phần Phase 3 phục vụ cấu trúc template ưu tiên.
- Tài liệu gốc: [Đề xuất lưu template chủ động](../ACTIVE_TEMPLATE_CREATION_PROPOSAL.md).
- Nền tảng: [Requirements](../REQUIREMENTS.md), [Template Management](../TEMPLATE_MANAGEMENT.md), [CapCut Automation](../CAPCUT_AUTOMATION.md), [MVP Flow](../MVP_FLOW.md), [Roadmap](../ROADMAP.md).
- Roadmap được cập nhật ở trạng thái Phase 3 đang triển khai một phần; G0/S0 vẫn là gate nghiệm thu CapCut.

## Theo dõi triển khai

Cập nhật 2026-12-04 sau khi người dùng yêu cầu triển khai:

| Lát | Trạng thái | Bằng chứng / việc còn lại |
|---|---|---|
| S0 — CapCut clone | Đang chờ xác nhận trực quan | Đã đối chiếu project nguồn `Day 463` và clone đang mở. Nguồn lưu tiếng Việt Unicode đúng; clone S0 đã chứa mojibake trong `draft_content.json` và text dài 37 ký tự trong khi style range chỉ kết thúc ở 32. Cả hai vẫn trỏ font path `C:/WINDOWS/Fonts/times.ttf`; kiểm tra 79 project CapCut cùng dạng cho thấy `font_name` rỗng/`font_title=none` là dữ liệu thường gặp, nên nhãn `System` trong inspector không chứng minh mất font. Đã sửa luồng clone để căn lại rich-text style ranges khi độ dài thay đổi, chặn control characters khi nhập text và từ chối lưu template có text chứa control characters. Clone S0 hiện tại là artifact lỗi cũ; cần tạo/open project mới từ nguồn sạch để xác nhận trực quan. **G0 chưa đạt.** |
| S1 — Mapping/version | 🟡 Đã nối một phần | Mapping có slot video/text/nhạc, duration theo nguồn; sửa mapping tạo version mới; bổ sung trường text/audio và migration lưu input/idempotency cho job. Backend legacy + version tests đạt. Capability vẫn giữ `apply=false` tới khi CapCut nghiệm thu. |
| S2 — Capture/package | 🟡 Đã nối một phần | Có thao tác Save as reusable template từ project người dùng chọn; lưu snapshot, asset nhạc local và manifest. Chưa có journal/recovery đầy đủ sau crash; chưa xác minh độc lập package bằng CapCut. |
| S3 — Timeline | 🟡 Có planner và đã nối vào clone | Planner thay video/text, căn duration theo frame, trim/loop nhạc; cloner áp dụng lên bản sao package. Unit tests duration/text/audio đạt; vẫn chưa được mở và kiểm tra bằng CapCut thật. |
| S4 — Job/runner | 🟡 Luồng Start Editing cơ bản | Start Editing tạo job tường minh, ghim recording/template/version/text, idempotency key, sinh project clone và trả `WAITING_FOR_USER`; không phát trạng thái `COMPLETED`. Cancel/retry, job events, background runner/recovery và mở project tự động chưa làm. |
| S5 — Dock hằng ngày | 🟡 Đã có luồng tối thiểu | Templates page có lưu chủ động; dock chọn recording/template, nhập text và Start Editing. Chưa có progress events, mở project bằng nút, wizard hướng dẫn đầy đủ hoặc xác minh tương thích. |
| S6 — Nghiệm thu CapCut | Chưa đạt | Clone S0 và project do job tạo chưa được xác nhận trực quan; cần kiểm tra hai độ dài nguồn, text, nhạc, mở/lưu/export thủ công. |
| S7 — Đồng bộ tài liệu | Đang cập nhật trạng thái | Phase plan và roadmap ghi nhận phần đã làm/chưa nghiệm thu; hướng dẫn đầy đủ sau khi S6 đạt. |

Clone kiểm chứng nằm ngoài Git trong thư mục CapCut của người dùng; catalog gốc đã được sao lưu trước khi thêm entry clone. Không đánh dấu G0 đạt chỉ từ việc process CapCut chạy.

### Điều tra lỗi text/font — 2026-12-05

- `Day 463/draft_content.json` lưu nguyên văn text Unicode; bản clone S0 có các ký tự C1 control do giải mã sai UTF-8. Đây là hỏng nội dung đã nằm sẵn trong artifact S0 trước khi kiểm tra UI.
- Source và clone đều giữ `C:/WINDOWS/Fonts/times.ttf` ở text material và từng rich-text style. 79 project cùng thư mục có metadata top-level `font_name` rỗng, `font_title=none` và font path này; nhãn `System` của CapCut không được dùng làm bằng chứng font bị đổi.
- Code trước đây thay `text` nhưng giữ nguyên `styles[].range`; khi text đổi độ dài, range cũ không còn bao phủ nội dung. Luồng mới rebases range theo phần text giữ/thay đổi, từ chối control characters, và chặn capture template có ký tự điều khiển bất thường.
- Chưa xác minh UI CapCut sau sửa. Không đánh dấu G0/S6 đạt cho tới khi tạo project mới từ nguồn sạch, mở/lưu/export trong CapCut và kiểm tra video/text/nhạc.

## 1. Kết quả người dùng nhận được

Giữ nguyên ý tưởng: **dựng một video trong CapCut → chủ động lưu thành template riêng → dùng lại cho video quay tiếp theo**.

Ưu tiên hoàn thành luồng video học tiếng Anh:

1. Người dùng chọn đúng project mẫu, xác nhận video chính, text thay đổi và nhạc dùng lại.
2. Bridge lưu bản template độc lập cho những tài nguyên local đã hỗ trợ.
3. Những lần sau, Stop Recording chỉ ghi nhận video.
4. Dock chọn template mặc định; người dùng nhập text cần thay rồi bấm Start Editing.
5. Bridge tạo project mới, giữ cách dựng của template, thay video/text, tính lại độ dài và ghép nhạc đến đúng cuối video.
6. Người dùng mở project mới trong CapCut và export thủ công ở mốc này.

Đầu ra nghiệm thu là **project CapCut dùng được với video mới**, không chỉ một mục template trong thư viện. Có MP4 export thủ công trong bằng chứng nghiệm thu để chứng minh kết quả thực tế.

Export tự động bằng giao diện CapCut thuộc Phase 4; phê duyệt tài liệu này không đồng nghĩa đã có luồng một nút ra MP4 tự động.

## 2. Giữ ý tưởng tổng quát, ưu tiên một trường hợp sử dụng

- Nhiều template vẫn được đặt tên, lưu, chọn mặc định và cập nhật phiên bản.
- Tốc độ, text, nhạc, thời lượng, bố cục đều lấy từ dữ liệu template.
- Không đưa hằng số 30x, “Day”, số dòng chữ hoặc tên nhạc vào core.
- Không cần watcher hoạt động để lưu hoặc áp dụng template.
- Đọc danh sách project khi người dùng bấm chọn nguồn là một thao tác chủ động.
- Đợt đầu chỉ cam kết engine cho cấu trúc đã kiểm chứng: một video chính liên tục, tốc độ cố định, text đơn giản, một bản nhạc local và các thuộc tính trình bày tương thích.
- Những cấu trúc khác vẫn có thể được lưu để thiết lập tiếp; không tự động được coi là có thể áp dụng.

Điểm khác với thu hẹp sản phẩm thành “app học tiếng Anh”: dữ liệu và thao tác lưu vẫn dùng chung; bộ ví dụ nghiệm thu đầu tiên tập trung vào nhu cầu hiện tại.

## 3. Căn cứ hiện có và khoảng trống trong code

Đối chiếu ngày lập kế hoạch; chưa chạy lại bộ test trong lượt lập tài liệu.

| Đã có | Căn cứ | Có thể tái sử dụng |
|---|---|---|
| Đọc catalog, phát hiện project | integrations/capcut/discovery.py | Bộ chọn project |
| Reader và inventory | integrations/capcut/draft_reader.py, models.py | Gợi ý video/text/nhạc, phát hiện cấu trúc ngoài phạm vi |
| Template, version, mapping | services/templates.py; models.py | Thư viện, mặc định, phân tích và lưu metadata |
| UI dock/Templates | frontend/src/features/dock và templates | Điểm vào wizard, chọn template và nhập text |
| Trạng thái job, khóa UI | domain/jobs.py, workers/capcut_worker.py | Nền cho runner, cần hoàn thiện |
| Kết quả live trong tài liệu | Roadmap Phase 2/2B | 74 project đã đọc/phân tích; chưa chứng minh clone/retime |

Các khác biệt phải xử lý:

1. Snapshot hiện chỉ copy JSON/cover; asset còn có thể nằm ngoài.
2. update_mapping hiện sửa mapping_json của version hiện tại. Kế hoạch yêu cầu tạo version mới.
3. Ràng buộc unique theo source_path của draft_project hiện ngăn tạo hai template riêng từ cùng project. Cần tách template đã lưu độc lập khỏi định danh nguồn import.
4. Máy trạng thái chưa có cạnh UPDATING_TIMELINE → WAITING_FOR_USER cho kết quả project_ready của Phase 3.
5. Khóa UI hiện là khóa trong một tiến trình; cần bảo đảm chỉ một runner của app được khởi chạy. Không giả định khóa này ngăn CapCut ghi catalog.
6. Chưa có JobService/runner thực hiện clone, thay media và retime.
7. Trạng thái ready hiện tại phản ánh phân tích/import, chưa đủ làm điều kiện cho Start Editing.

## 4. Phạm vi trình duyệt

### 4.1. Bắt buộc trong đợt này

- Wizard lưu chủ động, dùng được trong dock.
- Template đặt tên, đóng gói asset local dùng lại, version bất biến.
- Chọn tường minh video chính và trường text.
- Giữ tốc độ từ mẫu, tính thời lượng theo video mới.
- Nhạc dài thì cắt; hỗ trợ lặp vùng nhạc đã chọn khi ngắn và người dùng đã bật quy tắc đó.
- Giữ vị trí/kiểu chữ và xử lý trường hợp text vượt khung theo cấu hình.
- Start Editing, tiến trình, Cancel, Retry và bàn giao project_ready.
- Nghiệm thu trên CapCut thật với nguồn dài/ngắn khác nhau.
- Chuyển template cũ sang package mới theo hành động người dùng khi cần sử dụng.

### 4.2. Chưa thuộc cam kết đợt này

- Điều khiển CapCut export tự động.
- Nhiều video đầu vào, montage nhiều đoạn, speed ramp.
- Tự sinh phụ đề hoặc thay thế phụ đề gắn lời nói video cũ.
- Tự hiểu mọi compound/keyframe/transition/tracking.
- Materialize template cloud, preset chưa biết định dạng.
- Tạo preview render bằng engine riêng.
- Hệ thống phân tích phong cách/fingerprint mở rộng, đồng bộ cloud.
- Nút plugin bên trong CapCut hoặc tự nhận chắc chắn project đang mở.
- Bộ đếm tự cấp số phức tạp: bản đầu text nhập tay, có thể lấy giá trị mẫu làm gợi ý; tự tăng số để lát tiếp theo nếu cần.

Intro/outro và nhiều chính sách co giãn timeline vẫn giữ trong hướng phát triển của tài liệu gốc. Chỉ đưa vào đợt đầu nếu project mẫu thực sự có và spike xác nhận cần thiết; nếu làm tăng phạm vi đáng kể thì cập nhật kế hoạch trước.

## 5. Các quyết định nghiệp vụ đề xuất để phê duyệt

Các mặc định dưới đây là **đề xuất**, chưa phải sở thích đã được người dùng xác nhận. Khi phê duyệt toàn bộ kế hoạch, các quy tắc này trở thành phạm vi triển khai; wizard vẫn lưu lựa chọn cụ thể của từng template.

| ID | Quyết định | Đề xuất |
|---|---|---|
| D01 | Cách lưu | Bấm lưu trong Bridge, chọn project tường minh |
| D02 | Video mới | Dùng từ đầu tới cuối nguồn, không giữ khoảng cắt ngắn của video mẫu |
| D03 | Tốc độ | Giữ tốc độ cố định của segment mẫu; ví dụ hiện tại là 30x |
| D04 | Thời lượng | Đi theo nguồn mới; không ép video mới về độ dài project mẫu |
| D05 | Text | Nhập tay những trường được đánh dấu thay đổi; giữ các phần còn lại |
| D06 | Thời gian text | Giữ mốc đầu và độ dài từ mẫu; cắt phần cuối nếu vượt cuối video; chặn nếu cả text nằm ngoài video |
| D07 | Nhạc | Một asset local đã copy; phát từ đầu timeline, tốc độ nhạc giữ từ mẫu |
| D08 | Vùng nhạc | Gợi ý từ source offset trong mẫu đến cuối file nhạc; người dùng xác nhận vùng dùng lại |
| D09 | Nhạc dài | Cắt phần nhạc cuối để kết thúc cùng video |
| D10 | Nhạc ngắn | Gợi ý “Lặp đến hết video”, hiển thị và xác nhận khi lưu; nếu chọn không lặp thì báo thiếu nhạc, không chừa im lặng ngầm |
| D11 | Fade | Giữ fade đã có nếu hỗ trợ; neo fade-out vào cuối nhạc mới; không tự thêm fade nếu mẫu không có |
| D12 | Tiếng nguồn | Giữ volume/mute của mẫu; cảnh báo trước nếu mẫu bật tiếng ở tốc độ cao |
| D13 | Cập nhật | Lưu version mới; job đã tạo giữ nguyên version và giá trị text |
| D14 | Kết quả mốc này | Project sẵn sàng để mở/xuất thủ công; chưa báo COMPLETED khi chưa verify MP4 |
| D15 | Giao diện | OBS dock là nơi thiết lập và Start Editing; trang quản trị là tùy chọn |

Nếu có quyết định bị điều chỉnh khi phê duyệt, sửa dòng tương ứng và các test liên quan trước khi code.

## 6. Luồng thao tác chi tiết

### 6.1. Tạo template lần đầu

**Bước 1 — Chọn project**

- Từ dock: “Lưu template từ CapCut”.
- Danh sách tên/cover/thời điểm sửa/tên video nguồn; chọn một project.
- Đọc bản ổn định sau khi người dùng đã để CapCut lưu.
- Project mới nhất có thể đứng đầu nhưng không tự được chọn làm nguồn đúng.
- Người dùng xác nhận project; source revision gắn với phiên thiết lập.

**Bước 2 — Xác nhận video và text**

- Gợi ý video chính; hiển thị tên file, tốc độ và khoảng trên timeline.
- Chọn chính xác segment thay thế, không dựa vào index materials.videos[0].
- Từng text có preview nội dung hiện tại và lựa chọn “Giữ nguyên” / “Nhập khi dùng”.
- Đặt nhãn trường thân thiện: “Tiêu đề”, “Nội dung dòng 2”…
- Xác nhận phần text hoặc cả dòng được thay, kèm giới hạn dòng/ký tự phù hợp mẫu.

**Bước 3 — Xác nhận nhạc và độ dài**

- Hiển thị asset, thời lượng file, source offset/vùng nhạc, volume và fade.
- Xác nhận phát lại vùng nhạc nếu nguồn mới dài hơn vùng đó.
- Hiển thị dự kiến với video đang chọn: nguồn → tốc độ → thời lượng đích.
- Nếu mẫu chứa cấu trúc không hỗ trợ, giải thích thành phần cần chỉnh.

**Bước 4 — Lưu**

- Nhập tên, chọn mặc định, xem tổng kết và dung lượng asset sẽ copy.
- Nguồn thay đổi sau bước 1 thì yêu cầu phân tích lại; không lưu mapping cũ vào draft mới.
- Save không tạo editing job.
- Sau khi lưu, đưa về dock với template vừa lưu được chọn.

### 6.2. Dùng hằng ngày

1. Stop Recording ghi nhận video, dock chọn video mới.
2. Template mặc định được chọn sẵn.
3. Hiển thị các ô text từ mapping; người dùng nhập.
4. Hiển thị thời lượng dự kiến và “Nhạc: cắt / lặp N lần”.
5. Start Editing tạo đúng một job với đầu vào đã ghim.
6. Hiển thị từng bước: kiểm tra → tạo project → thay video/text → khớp nhạc/timeline.
7. Thành công ở Phase 3: “Project đã sẵn sàng”, tên project, đường dẫn/hướng dẫn mở.
8. Nút tự mở đúng project chỉ xuất hiện nếu cơ chế đã được spike xác nhận.

Bấm “Dùng template” hoặc “Thử với video khác” chỉ chuẩn bị input. Chỉ Start Editing hoặc “Start Editing — thử template” tạo job. Retry là hành động tường minh chạy lại job, không phải sự kiện tự phát từ watcher.

## 7. Quy tắc chính xác cho video và timeline

### 7.1. Phạm vi nguồn

D là độ dài video stream đã probe, s là tốc độ đọc từ template, f là fps đích từ project mẫu.

- Độ dài lý tưởng: T_ideal = D / s.
- Project mẫu có thể dài 20 giây, video mới có thể dài 16 hoặc 30 giây.
- Không giữ source_timerange hoặc target_timerange cũ khi chúng giới hạn video mới theo độ dài của mẫu.
- Không tự cắt đầu/cuối để bỏ thời gian chờ; nếu muốn chức năng đó, cần thêm quy tắc riêng.

Cùng một source path dùng ở nhiều segment, video lồng compound hoặc speed ramp bị chặn trong phạm vi v1 cho tới khi có mapping hỗ trợ.

### 7.2. Làm tròn frame

Không chọn tùy ý floor/ceil rồi giả định CapCut sẽ xử lý đúng.

Spike S0 phải xác nhận cách CapCut biểu diễn source_timerange, target_timerange, tốc độ và duration sau khi mở/lưu project. Quy tắc đạt yêu cầu:

- Đầu vào nguồn giữ phạm vi từ đầu đến cuối đã chọn.
- Thời lượng đích T dùng chung cho mọi thành phần, sai khác T_ideal không quá một frame đích.
- Không tạo đuôi đen, ảnh đóng băng hoặc kéo dài audio để che sai lệch.
- Ghi rõ quy tắc làm tròn đã kiểm chứng trong báo cáo spike và dùng thống nhất trong engine.
- Nếu định dạng bắt buộc cắt phần nguồn tương ứng để căn frame, phải ghi rõ phần bị cắt và cập nhật quyết định D02 trước khi coi gate đạt. Ở 30x/30 fps, một frame đầu ra tương ứng khoảng một giây nguồn nên không thể bỏ qua sự khác biệt này.

Đây là quyết định kỹ thuật được giao cho spike trong giới hạn yêu cầu, không được trì hoãn đến lúc nghiệm thu mới phát hiện.

### 7.3. Tính lại project

- Đoạn chính bắt đầu tại 0 trong cấu trúc ưu tiên.
- Duration project bằng T; nhạc hoặc text không được kéo dài project ngoài T.
- Cập nhật các duration/metadata liên quan đã được chứng minh cần thiết.
- Giữ canvas/fps/crop/scale/vị trí của template.
- Khác tỷ lệ khung hình nguồn: hiển thị cảnh báo bố cục; chỉ áp dụng nếu chính sách crop/fit đã xác nhận. V1 chặn trường hợp chưa có chính sách.
- Giá trị s không hợp lệ hoặc nguồn không probe được: báo lỗi trước khi xuất bản clone.

Ví dụ danh nghĩa, chưa thay cho kiểm chứng CapCut:

| D nguồn | s | T_ideal |
|---|---:|---:|
| 480 giây | 30x | 16 giây |
| 600 giây | 30x | 20 giây |
| 750 giây | 30x | 25 giây |
| 900 giây | 30x | 30 giây |
| 651,95 giây | 30x | 21,731666… giây; kiểm chứng căn frame |

## 8. Quy tắc text

- Giá trị text được chụp vào job khi Start Editing; sửa ô nhập sau đó không đổi job đã tạo.
- Giữ font, màu, căn lề, vị trí, scale, animation và style của phần đã được xác nhận.
- V1 hỗ trợ thay cả nội dung một lớp text đơn style hoặc một vùng đơn style rõ ràng; text nhiều style không suy đoán cách chia range.
- Nếu một lớp chứa “Day 460” và một dòng cố định, người dùng chọn dòng thay; phải bảo toàn phần còn lại và cập nhật range chỉ khi parser đã được kiểm chứng.
- Unicode, dấu tiếng Việt, dấu nháy và xuống dòng phải ghi JSON hợp lệ; không thay text bằng thao tác replace chuỗi toàn file.
- Trường bắt buộc rỗng, quá số dòng hoặc quá giới hạn cấu hình: chặn trước Start Editing.
- Không tự giảm font hoặc đổi bố cục để nhét chữ.
- Giới hạn ký tự chỉ là hàng rào nhập liệu, không chứng minh pixel không tràn. Nghiệm thu cần các chuỗi ngắn/dài/rộng và xem trong CapCut thật.
- Nếu cần hỗ trợ chuỗi dài hơn giới hạn đã thử, người dùng mở rộng giới hạn rồi kiểm chứng template version mới.
- Khoảng hiển thị [a,b] trở thành [a,min(b,T)]; nếu T <= a thì yêu cầu cấu hình lại thay vì âm thầm bỏ text.

Bộ đếm “Day” có thể được bổ sung sau. Text nhập tay đáp ứng yêu cầu hiện tại và tránh tăng phạm vi quản lý số thứ tự trước khi luồng dựng hoạt động.

## 9. Quy tắc nhạc khớp video

### 9.1. Vùng nhạc dùng lại

File nhạc đầy đủ phải được copy vào package nếu đọc được. Phân biệt:

- Thời lượng file nhạc.
- Vùng nguồn [music_in, music_out] được người dùng xác nhận.
- Độ dài nhạc trong project mẫu đã cắt.

Không dùng độ dài đoạn đã cắt trong project mẫu làm độ dài tối đa mặc định của file nhạc. Ví dụ mẫu chỉ dùng 20 giây nhưng asset có 180 giây, video mới 25 giây phải dùng được 25 giây từ vùng đã xác nhận.

Giữ tốc độ nhạc a_speed; v1 chấp nhận tốc độ cố định. Độ dài vùng nhạc khi phát M = (music_out - music_in) / a_speed.

### 9.2. Cắt và lặp

- M >= T: dùng phần cần thiết, cắt chính xác tại T.
- M < T và đã bật lặp: tạo các đoạn nối tiếp, đoạn cuối được cắt tại T.
- M < T và không bật lặp: báo music_too_short trước khi chạy, chỉ rõ cần đổi quy tắc hoặc chọn nhạc dài hơn.
- M <= 0: mapping không hợp lệ.
- Không thay tốc độ nhạc chỉ để kéo vừa video.
- Không để khoảng trống hoặc chồng đoạn do làm tròn từng vòng độc lập.

Ví dụ: T = 25 giây, vùng nhạc M = 12 giây, loop đã bật → 12 + 12 + 1 giây. Tọa độ các đoạn dùng cùng quy tắc thời gian với video và segment cuối kết thúc tại T.

Không áp giới hạn frame video một cách thô vào source audio; timestamp audio và kết thúc timeline phải theo khả năng định dạng đã được spike kiểm chứng.

### 9.3. Fade và tiếng nguồn

- Giữ volume nhạc từ mẫu.
- Nếu mẫu có fade-in/out được hỗ trợ, chỉ áp fade-in ở đầu toàn chuỗi và fade-out ở cuối toàn chuỗi.
- Với video ngắn, co độ dài fade để hai vùng không chồng nhau; đề xuất mỗi fade tối đa T/2.
- Không lặp fade ở từng đoạn nhạc nếu gây hụt tiếng giữa các vòng.
- V1 không tự làm crossfade ở điểm nối vòng. Kiểm tra nghe thực tế; nếu nối không đạt yêu cầu thì đổi vùng loop/nhạc hoặc chọn không loop.
- “Khớp nhạc” ở mốc này nghĩa là đúng vùng nhạc, liên tục theo timeline và kết thúc cùng video; không cam kết beat matching hoặc mọi bản nhạc đều loop mượt.

Âm thanh video gốc giữ volume/mute của template. Nếu có track extracted audio riêng gắn với video cũ, phải thay nguồn tương ứng hoặc chặn; không được giữ lời nói cũ trong kết quả.

## 10. Lưu độc lập, version và dữ liệu

### 10.1. Package

Tái sử dụng thư mục version hiện có, mở rộng theo manifest; tránh di chuyển dữ liệu chỉ để đổi tên thư mục.

    storage/templates/<template_id>/v<N>/
      manifest.json
      draft_content.json
      draft_meta_info.json
      draft_cover.jpg
      assets/<hash>.<ext>
      ...file bổ sung được spike xác nhận

Manifest lưu schema version, file hash, asset/dependency, mapping hash, CapCut version và khả năng đã kiểm chứng.

Mapping canonical tiếp tục nằm trong template_versions.mapping_json. Nếu xuất thêm bản trong manifest/package thì phải sinh từ cùng dữ liệu và kiểm tra hash; không có hai bản cấu hình chỉnh độc lập.

Source project chỉ phục vụ truy vết. Video mẫu có thể không copy nếu mọi tham chiếu thay thế đã được nhận diện; nếu video đó còn dùng làm asset cố định thì phải giữ phần phụ thuộc.

### 10.2. Lưu nhất quán

- Đọc nguồn ổn định, hash trước/sau.
- Copy vào staging; xác nhận asset không thay trong lúc đọc.
- Hoàn tất package, publish version, rồi đổi current_version_id.
- Ghi nhận trạng thái publish để khôi phục sau crash giữa filesystem và DB.
- Không tạo template ready khi chỉ một phần asset được copy.
- Chỉ dọn staging/clone thuộc quyền sở hữu của app, đã kiểm tra đường dẫn.
- Có giới hạn retry đọc file và thông báo lỗi rõ.

### 10.3. Migration và tương thích

Thiết kế migration chi tiết ở S1; số migration xác định theo HEAD lúc triển khai.

- Thêm nguồn gốc/kiểu lưu độc lập cho template đã capture; giữ hành vi import cũ khi thích hợp.
- Giải quyết unique source_path để cùng project có thể sinh hai template chủ động khác quy tắc; không phá idempotency của import cũ.
- Bổ sung package schema/capability/check result theo version.
- Sửa mapping tạo version mới thay vì sửa tại chỗ.
- Template cũ vẫn xem được; muốn Start Editing thì cần kiểm tra/nâng cấp package.
- Không tự đọc lại project nguồn để thay template đã ghim khi dùng hằng ngày.
- Archive template có job tham chiếu; không xóa asset đang được job dùng.
- Backup DB trước migration, kiểm chứng upgrade trên bản sao DB. Không áp downgrade phá dữ liệu như phương án hoàn tác mặc định.

## 11. Start Editing, runner và phục hồi

### 11.1. Đầu vào job

Job giữ:

- Recording ID, đường dẫn và dấu nhận dạng file (ít nhất size/mtime, probe metadata; hash khi cần kiểm chứng).
- Template ID, version ID, mapping/package hash.
- Giá trị text đã nhập.
- Thời lượng dự kiến, chính sách nhạc và cấu hình từ template.
- Draft đích, bước hiện tại, lý do chờ/lỗi, khóa chống tạo job trùng.
- Quan hệ retry với job gốc.

Preflight/preview chỉ tính toán và kiểm tra; không tạo job. Start Editing kiểm tra lại đầu vào trước khi ghi job. Request lặp cùng khóa trả lại job đã tạo; input khác cùng khóa phải báo xung đột.

Không coi việc lưu đường dẫn là đã ghim nội dung file: nếu video thay đổi sau khi xếp hàng, chặn hoặc yêu cầu chạy lại từ file ổn định.

### 11.2. Pipeline

QUEUED → VALIDATING → CLONING_TEMPLATE → REPLACING_MEDIA → UPDATING_TIMELINE → WAITING_FOR_USER(project_ready).

- Chuẩn bị clone trong staging.
- Thay media/text/nhạc trên clone.
- Kiểm tra tính toàn vẹn trước khi đưa project vào catalog CapCut.
- Đăng ký project chỉ khi cơ chế đã kiểm chứng và CapCut không giữ trạng thái gây ghi đè.
- WAITING_FOR_USER có reason phân biệt project_ready, capcut_busy, needs_input, interrupted.
- COMPLETED chỉ sau output verification, phù hợp máy trạng thái hiện có.

Cần bổ sung transition từ UPDATING_TIMELINE sang WAITING_FOR_USER và những cạnh resume có lý do rõ ràng. Không chạy trạng thái OPENING_CAPCUT giả để đi vòng khi chưa mở CapCut.

### 11.3. Catalog, Cancel và Retry

- Một runner backend; dùng cơ chế claim job để tránh xử lý hai lần khi khởi động lại.
- Khóa UI hiện có được tái sử dụng; catalog cũng phải được serialize trong app.
- Nếu CapCut đang chạy khiến đăng ký không an toàn, chờ người dùng lưu/đóng ứng dụng; không kill tiến trình.
- Backup catalog trước khi sửa, kiểm revision ngay trước ghi; nếu thay đổi thì dừng cập nhật.
- Khôi phục catalog không được ghi đè những thay đổi hợp lệ khác vừa có; chỉ hoàn tác mục thuộc app khi an toàn.
- Cancel kiểm tra giữa các bước; không phá draft đang được CapCut ghi.
- Retry là hành động người dùng, tạo job/draft mới từ version và text đã ghim.
- Sau crash, đánh dấu công việc dang dở và phục hồi theo journal hoặc bàn giao; không tự thực thi lại vô hạn.
- Project_ready chờ thao tác thủ công không giữ khóa UI cả thời gian chờ.

## 12. Công việc theo lát triển khai

Các task dưới đây mô tả mục tiêu và nghiệm thu; trạng thái thực tế nằm trong bảng Theo dõi triển khai ở đầu tài liệu.

### S0 — Spike trên bản clone: kiểm chứng rủi ro lớn nhất

**Đầu vào:** một project học tiếng Anh được người dùng xác nhận, nhạc mẫu, ít nhất hai video có độ dài khác nhau; thử thêm trường hợp lẻ frame và nhạc ngắn.

**Công việc:**

1. Xác nhận app/format version, file draft cần giữ, source references.
2. Tạo bản clone thử, ID/metadata riêng; xác định cách đăng ký catalog an toàn.
3. Thay video/text và retime với hai độ dài.
4. Copy nhạc ra package thử, đổi tham chiếu trên clone; thử cắt/lặp/fade nếu có.
5. Mở/lưu lại trong CapCut và export thủ công.
6. Chốt quy tắc căn frame, text style, source audio và vị trí đăng ký project.

**Đầu ra:** báo cáo spike, danh sách capability đã chứng minh, cách mở/đăng ký và file cần giữ; media/runtime nằm ngoài Git.

**Gate G0:** clone mở được, chữ/nhạc đúng, công thức thời lượng đạt và nguồn không đổi. Nếu thất bại, báo nguyên nhân và phương án thay thế trước khi đầu tư wizard hoàn chỉnh.

### S1 — Mô hình mapping và tương thích dữ liệu

**Phụ thuộc:** S0.

**Công việc:** schema version mới cho slot/text/music/timing; capability; version bất biến; nguồn capture riêng; migration và quy tắc nâng cấp legacy; mô tả input/output/error cho từng use case trước khi thêm API.

**Đầu ra:** model/migration/schema đã rà soát, fixture ẩn danh và quyết định kỹ thuật từ S0.

**Nghiệm thu:** cùng một nguồn lưu được hai template chủ động; sửa mapping tạo v2, v1 không đổi; legacy đọc được; template import-ready không tự được coi là apply-ready.

### S2 — Capture và package service

**Phụ thuộc:** S1.

**Công việc:** session chọn nguồn/revision, copy ổn định, manifest+assets, staging/publish/recovery, default/version và cập nhật từ project do người dùng chọn.

**Đầu ra:** service lưu độc lập, API theo contract đã chốt ở S1, lỗi có mã.

**Nghiệm thu:** tắt watcher vẫn lưu; retry không lưu trùng; đổi nguồn giữa wizard bị phát hiện; thiếu asset/thiếu dung lượng không sinh ready giả.

### S3 — Engine áp template lên clone

**Phụ thuộc:** S1, S2 và phương pháp đã kiểm chứng ở S0.

**Công việc:** cloner, thay media/tái liên kết ID, text patcher, timeline planner, music trim/loop, validator và adapter đăng ký catalog.

**Đầu ra:** áp dụng một package đã ghim cho một input, sinh clone có kiểm tra.

**Nghiệm thu:** video/text/nhạc đúng bảng quy tắc; không tham chiếu nhầm video cũ; unsupported dependency bị chặn; hash nguồn/package giữ nguyên.

### S4 — JobService, runner và các thao tác điều khiển

**Phụ thuộc:** S3.

**Công việc:** migration jobs/job_events, preflight, Start Editing idempotent, state transitions, runner duy nhất, cancel/retry, recovery và project_ready.

**Đầu ra:** luồng gọi từ dock có thể tạo và theo dõi job thật.

**Nghiệm thu:** Stop không tạo job; double click/network retry không tạo trùng; Retry giữ text/version; không có COMPLETED giả.

### S5 — Wizard và dock sử dụng hằng ngày

**Phụ thuộc:** contract S1; kết nối hoàn chỉnh sau S2/S4.

**Công việc:** 4 bước lưu template, chọn mặc định, form text, dự báo thời lượng/nhạc, Start Editing, tiến trình, lỗi rõ, hướng dẫn mở project và cập nhật version.

**Đầu ra:** thực hiện đầy đủ trong OBS dock; trang Templates dùng chung thành phần phù hợp.

**Nghiệm thu:** setup một lần; lần sau chỉ chọn video/template nếu cần, nhập text và Start Editing; không phải sửa JSON; hoạt động tại 320–480 px.

### S6 — Kiểm chứng tích hợp và nghiệm thu người dùng

**Phụ thuộc:** S2–S5.

**Công việc:** chạy ma trận mục 14, mở/export CapCut thật, kiểm file và nghe/xem kết quả, thử không phụ thuộc nguồn trên bản sao, kiểm OBS event và kiểm tra bắt buộc repo.

**Đầu ra:** báo cáo đạt/chưa đạt theo từng tiêu chí, bằng chứng phiên bản, giới hạn còn lại, hướng dẫn sử dụng.

**Gate G1:** lưu template độc lập đạt.
**Gate G2:** sử dụng được cho video mới đạt.
**Gate G3:** người dùng xác nhận text/hình/nhạc đúng mong muốn.

S2 đạt riêng chưa đủ nghiệm thu toàn bộ kế hoạch.

### S7 — Đồng bộ tài liệu và bàn giao

**Phụ thuộc:** S6.

**Công việc:** cập nhật README, Roadmap, Template Management, MVP Flow và kế hoạch phase liên quan; ghi rõ project_ready và phần export tự động chưa có; hướng dẫn update template và recovery.

**Đầu ra:** tài liệu phản ánh code và kiểm chứng thật.

Trình tự chính: S0 → S1 → S2 → S3 → S4 → S5 hoàn chỉnh → S6 → S7. Có thể chuẩn bị layout S5 sau contract S1; không cần cơ chế nhiều agent để thực hiện kế hoạch.

## 13. Phạm vi file dự kiến

Tên file mới là đề xuất, có thể điều chỉnh nếu code hiện có cho phép giải pháp gọn hơn.

| Khu vực | File hiện có hoặc dự kiến | Thay đổi |
|---|---|---|
| Domain/schema | backend/app/services/templates.py; integrations/capcut/models.py | Mapping có phiên bản và validation |
| DB | backend/app/models.py; backend/alembic/versions/ | Template source/package, job/event/retry |
| Capture | services/templates.py; services/template_capture.py (mới nếu cần) | Lưu chủ động và package |
| Clone | integrations/capcut/draft_cloner.py, draft_patcher.py, timeline.py (mới) | Adapter file + hàm thuần tính timeline/text/nhạc |
| Job | services/jobs.py (mới); domain/jobs.py; workers/ | Orchestration, transitions, recovery |
| API | api/routes/templates.py; routes/jobs.py (mới); schemas.py | Các use case đã chốt contract |
| UI | frontend/src/features/templates/; features/dock/; services/api.ts; types/ | Wizard, text, tiến trình |
| Verification | backend/tests/; frontend tests; frontend/e2e/ | Invariants, timing, UI và flow |
| Docs | docs/*.md; docs/plans/ | Trạng thái thật và hướng dẫn |

Không thêm dependency ngoài stack khi chưa được duyệt. ffprobe dùng cho kiểm tra, CapCut vẫn là engine dựng/render.

## 14. Ma trận nghiệm thu cụ thể

Các con số dưới đây là fixture thử, không được biến thành hằng số nghiệp vụ.

| ID | Tình huống | Kết quả cần đạt |
|---|---|---|
| A01 | Tắt watcher, chỉ có một project mẫu | Vẫn lưu và chọn được template |
| A02 | Project đang thay đổi giữa đọc và lưu | Không publish mapping/snapshot lệch nhau |
| A03 | Cùng project lưu thành hai template khác tên/quy tắc | Hai template độc lập, không bị fingerprint chặn |
| A04 | Copy asset thất bại hoặc hết dung lượng | Không có template ready giả; retry không nhân đôi |
| A05 | Nguồn 480 giây, s=30 | Video đích 16 giây trong giới hạn căn frame |
| A06 | Nguồn 900 giây, s=30 | Video đích 30 giây; không bị cắt theo mẫu 20 giây |
| A07 | Nguồn 651,95 giây, s=30 | T theo quy tắc S0, sai lệch không quá một frame; không đuôi đen |
| A08 | Nhạc file 180 giây, mẫu chỉ dùng 20 giây, input cần 25 giây | Dùng đủ 25 giây nếu vùng xác nhận cho phép |
| A09 | Nhạc vùng 12 giây, input cần 25 giây, loop bật | 12+12+1 giây, liên tục trên timeline và kết thúc tại T |
| A10 | Nhạc ngắn, loop tắt | Chặn và giải thích, không im lặng ngầm |
| A11 | Có fade-out, video mới dài hơn mẫu | Fade nằm ở cuối timeline mới, không ở mốc kết thúc cũ |
| A12 | Text ngắn/dài hợp lệ, Unicode và nhiều dòng đã cho phép | Nội dung đúng, style/line break giữ theo mapping |
| A13 | Text vượt giới hạn/thiếu trường bắt buộc | Báo lỗi trước tạo job |
| A14 | Text mẫu 1,8 giây, video đích 1 giây | Text cắt còn 1 giây theo quy tắc đã duyệt |
| A15 | Khác tỷ lệ khung hình, chưa xác nhận crop/fit | Chặn hoặc yêu cầu thiết lập; không tự làm sai bố cục |
| A16 | Extracted audio cũ/compound/speed ramp ngoài phạm vi | Phát hiện và báo rõ; không tạo kết quả tưởng đúng |
| A17 | Double click Start hoặc retry request | Một job cho cùng khóa thao tác |
| A18 | Tạo v2 trong lúc job dùng v1 | Job tiếp tục dùng v1 và text đã ghim |
| A19 | Stop Recording, Save template, chọn “Dùng template” | Không tạo editing job |
| A20 | Cancel/crash/restart ở từng bước ghi | Không phá nguồn/catalog; trạng thái phục hồi xác định |
| A21 | Retry job thất bại | Draft mới, version/text giữ nguyên, không chạy ngầm vô hạn |
| A22 | Làm nguồn/asset ngoài package không khả dụng trên bản sao kiểm chứng | Template được nhận là độc lập vẫn dùng được |
| A23 | Thiếu font/asset hoặc CapCut version khác chưa thử | Có lý do/cảnh báo chặn phù hợp; không gắn đã kiểm chứng |
| A24 | Mở/lưu lại và export thủ công trong CapCut | Hình, text, nhạc đúng; không media missing; video gốc/mẫu không đổi |
| A25 | Dock trong OBS sau Stop thật | Video mới được chọn, nhập text và Start Editing hoạt động |
| A26 | Mapping đổi nhưng draft hash không đổi | Vẫn tạo version mới; version cũ không bị ghi đè |

### 14.1. Độ chính xác đo

- Timeline video/text/music dùng cùng T; không track nào kéo dài project ngoài T.
- Timeline target sai lệch so với D/s không quá một frame đích theo chính sách đã kiểm chứng.
- MP4: kiểm video stream duration/frame count khi có thể, không chỉ container duration.
- Audio có thể có encoder padding; tách padding kỹ thuật khỏi gap thực. Dùng giới hạn đo theo frame video và packet audio đã ghi nhận trong spike, không dùng sai số chung ±1 giây để chấp nhận lệch nhạc.
- Kiểm tra nghe/xem thật: đúng nhạc, không tiếng nguồn cũ, không mất đoạn cuối ngoài chính sách, text đúng và không tràn.
- Nếu công cụ probe không đủ chính xác cho một tiêu chí, ghi chưa kiểm chứng và bổ sung cách đo; không tự đánh đạt.

### 14.2. Kiểm tra bắt buộc khi triển khai

- scripts/test.ps1.
- Trong frontend: bun run format:check, bun run lint, bun run typecheck, bun run test, bun run build.
- Test tự động tập trung vào invariants, timing, asset/version, idempotency và recovery.
- E2E với backend giả/mô phỏng chứng minh UI; kiểm CapCut thật chứng minh tương thích draft/render. Báo riêng hai loại bằng chứng.
- Không ghi media, DB, log, secret hoặc draft cá nhân vào Git.

## 15. Rủi ro, mức khả thi và điều kiện tiếp tục

| Phần | Mức khả thi dự kiến | Rủi ro chính | Cách giảm |
|---|---|---|---|
| Wizard và lưu chủ động | Cao | Chọn nhầm source hoặc source thay đổi | Xác nhận project + revision |
| Text/tốc độ theo mẫu đơn giản | Khá cao sau S0 | Style range, source/target timerange | Fixture và mở/lưu lại CapCut thật |
| Package local | Khá cao | Tham chiếu ẩn/cache | Manifest, kiểm dependency, thử nguồn không khả dụng |
| Cắt/lặp nhạc | Khá cao về timeline | Offset/loop/fade/padding | Test nhạc ngắn/dài và nghe kết quả |
| Clone và catalog | Chưa xác nhận | CapCut không nhận hoặc ghi đè catalog | S0 trước wizard hoàn chỉnh; chỉ ghi khi an toàn |
| Draft khác cấu trúc mẫu | Chưa cam kết | Compound/keyframe/phụ đề gắn nguồn cũ | Capability gate, không suy đoán |
| Export tự động | Ngoài đợt này | UI CapCut thay đổi | Phase 4 riêng |

Tính khả thi tổng thể tốt cho một cấu trúc mẫu lặp lại; chưa thể cam kết hoàn thành tính năng clone trước khi S0 có bằng chứng.

Không ấn định ngày hoàn thành từ tài liệu hiện tại. Sau S0 mới ước lượng các lát còn lại theo số file/dependency thực tế và kết quả tương thích. Mỗi lát bàn giao được nghiệm thu trước khi nhận là hoàn thành.

## 16. Điều kiện chấp thuận triển khai và điều kiện nghiệm thu

### Phê duyệt kế hoạch

Phê duyệt kế hoạch nghĩa là đồng ý:

1. Giữ hướng lưu chủ động và ưu tiên video học tiếng Anh.
2. Thực hiện S0–S7 với đầu ra là lưu template + tạo project mới dùng được.
3. Các quyết định D01–D15 là mặc định đề xuất để triển khai, trừ dòng người dùng điều chỉnh.
4. Các lựa chọn nhạc/slot/text thực tế vẫn được xác nhận trong wizard.
5. S0 là gate kỹ thuật; nếu không đạt, phải báo giới hạn và phương án, không coi phần đọc draft hiện có là đủ.
6. Export tự động còn thuộc Phase 4.
7. Không cam kết hỗ trợ mọi loại template trước khi có mẫu và bằng chứng.

### Trước nghiệm thu cuối

- Có một template do người dùng chủ động lưu và ít nhất hai video mới áp thành công.
- Có ca nhạc ngắn/lặp, ca độ dài lẻ frame và text khác nhau.
- G0–G3 đạt với bằng chứng; những ca chưa kiểm chứng được liệt kê.
- Cả lưu template và tái sử dụng đều dùng được qua dock.
- Không có sai lệch nội dung/nhạc hoặc sửa nguồn.
- Tài liệu trạng thái cập nhật trung thực.

**Kế hoạch đã được yêu cầu triển khai. Phần còn lại phụ thuộc vào nghiệm thu project clone và tương thích CapCut thật; không coi việc các test tự động đạt là thay thế cho gate này.**
