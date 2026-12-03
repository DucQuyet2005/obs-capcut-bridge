# Đề xuất: chủ động tạo, lưu và tái sử dụng template CapCut

- Ngày: 2026-12-04.
- Trạng thái: **đề xuất thiết kế, chưa triển khai**.
- Kế hoạch chi tiết chờ phê duyệt: [Phase 2C + 3 — lưu chủ động và tái sử dụng, ưu tiên video học tiếng Anh](plans/phase-02c-03-active-template-english-learning.md). Kế hoạch cụ thể hóa phạm vi đợt đầu, quy tắc video/text/nhạc và tiêu chí nghiệm thu; các chức năng mở rộng trong đề xuất này vẫn là định hướng.
- Mục tiêu: người dùng dựng video mẫu trong CapCut, chủ động lưu cách dựng thành template riêng; lần sau chọn video vừa quay và template để Start Editing.
- Căn cứ: [REQUIREMENTS](REQUIREMENTS.md), [TEMPLATE_MANAGEMENT](TEMPLATE_MANAGEMENT.md), [CAPCUT_AUTOMATION](CAPCUT_AUTOMATION.md), [ROADMAP](ROADMAP.md).
- Phạm vi tài liệu: trải nghiệm sử dụng, cấu trúc template, quy tắc tái sử dụng và kế hoạch triển khai. Không coi các khả năng chưa kiểm chứng của CapCut là đã có.

## 1. Quyết định sản phẩm đề xuất

**Lấy “Lưu thành template” do người dùng chủ động bấm làm luồng chính.**

Người dùng dựng **một video thật đầu tiên** trong CapCut, xem lại cho đúng ý, rồi chọn project đó trong Bridge để lưu thành template. Không yêu cầu dựng một project mẫu trống, không phải chờ hệ thống suy ra phong cách từ lịch sử video.

Bridge lưu hai thứ cùng nhau:

1. **Bản mẫu cách dựng**: timeline, bố cục, tốc độ, kiểu chữ, nhạc, logo và tài nguyên cần giữ.
2. **Quy tắc dùng lại**: chỗ nào nhận video mới, chữ nào thay đổi, thời lượng thay đổi ra sao, phần nào phải giữ nguyên.

Một project đã dựng xong chưa tự chứa đầy đủ ý định tái sử dụng. Ví dụ, từ một đoạn nhạc dài 22 giây, tool không thể chắc người dùng muốn cắt, lặp hay giữ nguyên khi video sau dài 30 giây. Vì vậy cần một bước xác nhận ngắn khi lưu lần đầu.

Template được lưu thành bản riêng trong thư viện Bridge. Những lần chỉnh sửa tiếp theo của project gốc không tự làm thay đổi template đã lưu.

### Thay đổi so với thiết kế hiện có

| Nội dung | Hiện có theo tài liệu Phase 2/2B | Đề xuất mới |
|---|---|---|
| Điểm bắt đầu | Quét draft → phân tích → đề xuất phong cách | Người dùng bấm “Lưu thành template” |
| Chọn nguồn | Dựa vào danh sách phát hiện/gợi ý | Chọn tường minh một project và xác nhận |
| Snapshot | JSON, metadata, cover; chưa copy media | Bản mẫu + mapping + tài nguyên cố định cần dùng lại |
| Ý định thay thế | Detector gợi ý main video/text/audio | Người dùng xác nhận slot và quy tắc một lần |
| Project mới nhất | Có lựa chọn follow_latest | Template đã đặt tên luôn ghim một phiên bản cụ thể |
| Fingerprint | Gom nhóm và đề xuất phong cách | Hỗ trợ phát hiện trùng; không quyết định việc được lưu |
| Watcher | Trung tâm của luồng phát hiện | Tính năng phụ, có thể tắt |
| Cập nhật template | Phát hiện biến thể | Người dùng bấm “Cập nhật từ project…” |

Đây là thay đổi về luồng sản phẩm; có thể tái sử dụng thư viện, reader, inventory, mapping và version của Phase 2/2B.

## 2. Trải nghiệm mong muốn

### 2.1. Lần đầu: dựng video mẫu rồi lưu

Ví dụ: người dùng quay một buổi học tiếng Anh, dựng tăng tốc, thêm tiêu đề và nhạc trong CapCut.

1. Quay video như bình thường trong OBS.
2. Stop Recording: Bridge chỉ ghi nhận video.
3. Mở video trong CapCut, dựng theo ý muốn. Video mẫu có thể dùng và xuất như một sản phẩm bình thường.
4. Sau khi CapCut đã lưu thay đổi, trong dock Bridge bấm **“Lưu thành template”**.
5. Chọn đúng project vừa dựng qua tên, ảnh bìa, thời điểm sửa và tóm tắt timeline.
6. Bridge phân tích bản đọc ổn định của project và mở trình thiết lập:
   - Video nào sẽ được thay ở lần sau?
   - Chữ nào giữ nguyên, chữ nào thay đổi?
   - Nhạc, logo, intro/outro nào dùng lại?
   - Khi video mới dài/ngắn khác nhau, xử lý thế nào?
7. Đặt tên, ví dụ **“Nhật ký học tiếng Anh”**; có thể đặt làm mặc định.
8. Bấm **“Lưu template”**. Bridge lưu phiên bản v1 riêng và báo rõ mức sẵn sàng.
9. Khi chức năng clone đã có, bấm **“Thử với video khác”** để tạo project thử rồi mở trong CapCut kiểm tra.

**Không bắt buộc export video đầu tiên để lưu template.** Điều kiện là project đã được CapCut lưu ổn định và có đủ dữ liệu/tài nguyên cần thiết. Export chỉ giúp người dùng kiểm tra kết quả nếu muốn.

### 2.2. Những lần sau: chọn video và dùng template

1. Quay trong OBS, bấm Stop Recording.
2. Dock tự chọn video vừa nhận theo hành vi hiện có.
3. Template mặc định được chọn sẵn; người dùng có thể đổi template.
4. Dock hiển thị các thông tin cần xác nhận, ví dụ tiêu đề “Day 461”, thời lượng dự kiến và nơi xuất.
5. Bấm **“Start Editing”**.
6. Bridge ghim phiên bản template, clone project mới, thay video, cập nhật chữ và timeline theo mapping.
7. Phase 3: bàn giao project sẵn sàng để mở/xuất thủ công trong CapCut.
8. Khi Phase 4 hoàn thành: CapCut tự export, Bridge kiểm tra MP4 rồi mới báo hoàn thành.

Nút **“Dùng template”** trên thẻ thư viện chỉ chọn template và đưa người dùng về màn hình chuẩn bị. Chỉ **Start Editing** mới tạo job. Trong dock, khi video/template đã chọn sẵn, người dùng chỉ cần bấm Start Editing.

### 2.3. Nếu chưa có project mẫu

Trong mục Templates, cung cấp hướng dẫn **“Tạo template đầu tiên”**:

1. Chọn một video đã quay làm mẫu.
2. Hướng dẫn mở CapCut và dựng video đó.
3. Sau khi dựng xong, quay lại bấm “Chọn project đã dựng”.
4. Tiếp tục trình thiết lập như mục 2.1.

Ở bản đầu, bước mở/import video trong CapCut có thể do người dùng thực hiện. Chỉ cung cấp nút tự mở đúng project hoặc tự import sau khi cơ chế tương ứng được kiểm chứng.

Bridge có thể lưu phiên thiết lập đang dở để người dùng quay lại. Phiên thiết lập này **không phải editing job** và không được chạy pipeline dựng tự động.

## 3. Đặt nút ở đâu và chọn project thế nào?

### 3.1. Điểm vào giao diện

- Trong dock: nút **“+ Lưu template từ CapCut”** cạnh bộ chọn template.
- Trong trang Templates: nút chính **“Tạo template”**.
- Trong thẻ template đã có: **“Cập nhật từ project…”**, **“Sửa quy tắc”**, **“Đặt mặc định”**.
- Trình thiết lập dùng từng bước, một cột để dùng được ngay trong dock OBS.

Đề xuất này đặt nút trong Bridge. Chưa có bằng chứng repo hỗ trợ thêm nút riêng trực tiếp vào giao diện CapCut hay nhận callback “Save as Template” từ CapCut.

### 3.2. Chọn project tường minh

Khi bấm lưu, Bridge đọc catalog CapCut tại thời điểm đó để hiển thị project cho người dùng chọn. Đây là thao tác chọn nguồn theo yêu cầu, không phụ thuộc watcher hoặc việc quét nền để suy ra template.

Mỗi lựa chọn hiển thị:

- Tên project, ảnh bìa, thời điểm sửa gần nhất.
- Thời lượng timeline, khung hình và số clip chính.
- Tên file video nguồn để đối chiếu với lần quay.
- Đường dẫn ở phần chi tiết nếu có hai project trùng tên.

Có thể đưa project sửa gần nhất lên đầu, nhưng **không tự coi nó là project đang mở**. Không mặc định một title cửa sổ hay mtime đủ để xác định chính xác project hiện hành.

Có nút **“Chọn thư mục project…”** khi catalog không chứa project mong muốn. Không yêu cầu người dùng dán đường dẫn JSON trong luồng thông thường.

### 3.3. Khi CapCut vẫn đang lưu

- Chờ các file draft cần dùng ổn định rồi mới chụp bản đọc.
- So sánh hash nguồn trước/sau khi sao chép; nếu thay đổi thì thử lại có giới hạn.
- Nếu chưa đọc được bản nhất quán: báo “Project đang được CapCut cập nhật. Hãy chờ lưu xong rồi thử lại.”
- Không tự đóng CapCut hoặc can thiệp project đang mở.
- Trước khi lưu chính thức, kiểm tra nguồn có thay đổi so với bản đã được người dùng cấu hình không. Nếu có, yêu cầu đọc lại/xác nhận lại mapping.

File ổn định vài giây chỉ là tín hiệu kỹ thuật, không bảo đảm các chỉnh sửa trong bộ nhớ CapCut đã được ghi xuống đĩa. Giao diện cần nhắc người dùng đợi CapCut lưu; nếu phiên bản đang dùng không có chỉ báo đáng tin cậy, hướng dẫn quay về Home sau khi đã lưu rồi thử lại.

## 4. Trình thiết lập template

### Bước 1 — Xác nhận project mẫu

Hiển thị project, video nguồn, khung hình và thời lượng. Nút **“Đúng project này”** để tiếp tục.

Không sửa project gốc trong bất kỳ bước nào.

### Bước 2 — Chọn nội dung sẽ thay

Bridge gợi ý từ inventory; người dùng xác nhận bằng danh sách clip dễ đọc, ảnh đại diện nếu có và vị trí trên timeline.

| Thành phần | Lựa chọn của người dùng | Ví dụ |
|---|---|---|
| Video chính | Thay bằng video quay mới | File OBS vừa quay |
| Video/logo/ảnh phụ | Giữ trong template | Logo góc phải |
| Text | Giữ nguyên hoặc biến mỗi lần dùng | “Day {n}”, “{topic}” |
| Nhạc nền | Dùng lại và chọn cách xử lý độ dài | Cắt theo video |
| Âm thanh video gốc | Giữ hoặc tắt theo template | Timelapse tắt tiếng |
| Intro/outro | Giữ nội dung, chọn vị trí neo | Outro luôn ở cuối |

“Video chính” là **slot có định danh cụ thể**, gắn với segment/material đã chọn trong phiên bản mẫu; không được chỉ hiểu là phần tử videos[0].

Nếu cùng một file xuất hiện nhiều lần trên timeline, phải cho biết những đoạn nào sẽ được thay. Không mặc nhiên thay toàn bộ chỗ dùng cùng material.

Bản đầu ưu tiên **một video đầu vào, một đoạn chính liên tục, tốc độ cố định**. Project nhiều đoạn cắt, nhiều nguồn hoặc video nằm trong compound phải được báo cần cấu hình/hỗ trợ bổ sung; không đánh dấu tự động dùng được chỉ vì tìm thấy video dài nhất.

### Bước 3 — Quy tắc thời lượng

Cho người dùng chọn một trong hai chế độ:

**A. Thời lượng đi theo video mới — mặc định đề xuất cho timelapse**

- Giữ tốc độ từ project mẫu.
- Dùng toàn bộ video mới nếu slot được cấu hình “toàn bộ nguồn”.
- Độ dài đoạn chính = độ dài nguồn được chọn / tốc độ.
- Nhạc, chữ, overlay, intro/outro thực hiện theo cách neo đã xác nhận.

Ví dụ: nguồn mới 900 giây, tốc độ template 30x → đoạn chính 30 giây, trước khi cộng intro/outro và xử lý phần chồng nhau.

**B. Giữ thời lượng mẫu — phù hợp video quảng cáo/mẫu theo nhạc**

Người dùng chọn rõ:

- Cắt video để vừa khung thời gian, kèm điểm bắt đầu.
- Điều chỉnh tốc độ để vừa thời lượng.
- Hoặc dừng để người dùng xử lý nếu video không vừa.

Không âm thầm cắt, tăng tốc hoặc kéo dài frame cuối. Quy tắc không đủ để thực hiện thì chặn và giải thích.

Các quy tắc neo bổ sung:

| Nội dung | Quy tắc |
|---|---|
| Tiêu đề mở đầu | Giữ vị trí và thời lượng cố định; chọn cách xử lý khi video quá ngắn |
| Logo phủ toàn video | Bám toàn bộ đoạn chính |
| Outro | Bắt đầu tại cuối đoạn chính, cộng/trừ offset đã định |
| Intro | Giữ đầu project; đoạn chính bắt đầu sau intro |
| Nhạc nền | Cắt / lặp / phát một lần rồi im lặng / giữ nguyên có ràng buộc |
| Overlay có thời điểm riêng | Giữ thời điểm tuyệt đối hoặc gắn với đoạn chính theo mapping |

Không tự kéo giãn mọi timestamp theo tỉ lệ: keyframe, transition, phụ đề và animation có thể mang ý nghĩa khác nhau. Nếu thay độ dài ảnh hưởng tính năng chưa có quy tắc xử lý, template chưa đủ điều kiện chạy tự động.

Với nhạc: “cắt” không có nghĩa tự lặp khi nguồn nhạc ngắn; trường hợp thiếu độ dài phải chọn lặp, chấp nhận đoạn im lặng hoặc dừng. “Giữ nguyên” cần chỉ rõ nhạc có được làm tổng timeline dài hơn video không.

### Bước 4 — Chữ và biến mỗi lần dùng

Người dùng chọn trường text rồi chọn kiểu:

- Giữ nguyên.
- Nhập khi dùng, ví dụ chủ đề video.
- Ngày theo múi giờ local.
- Tên file.
- Bộ đếm, ví dụ “Day {n}”.

Ví dụ biểu mẫu:

| Trường | Giá trị mẫu | Cách dùng lại |
|---|---|---|
| Tiêu đề | Day 460 | Bộ đếm, lần tới gợi ý 461 |
| Dòng phụ | Learning English every day | Giữ nguyên |
| Chủ đề | Listening practice | Nhập trước Start Editing |

Không bắt người dùng biết cú pháp token. Giao diện có thể tạo pattern từ các lựa chọn; preview hiển thị nội dung thực tế.

Giữ định dạng text và các phần không được chọn thay. Nếu text có nhiều style hoặc biến dài làm tràn khung, cảnh báo cần kiểm tra; không tự hứa giữ bố cục đúng cho mọi chuỗi.

Bộ đếm lưu theo template và được cấp số khi người dùng Start Editing, cùng giao dịch tạo job. Retry giữ nguyên số đã cấp. Job hủy/thất bại không tự lùi bộ đếm để tránh trùng; người dùng có thể sửa số ở lần sau. Quy tắc này áp dụng được cả khi Phase 3 chỉ tạo project chờ xuất thủ công.

### Bước 5 — Lưu và kiểm tra

Nhập tên, ghi chú, ảnh bìa từ project và tùy chọn mặc định.

Trước khi lưu, hiển thị bản tóm tắt:

> Nhật ký học tiếng Anh
> Thay video chính bằng lần quay mới; giữ tốc độ 30x.
> Tiêu đề dùng số thứ tự, dòng phụ giữ nguyên.
> Dùng lại nhạc nền; cắt theo đoạn chính.
> Template v1 được lưu riêng; chỉnh sửa project gốc không cập nhật v1.

Cho phép lưu cấu hình chưa hoàn chỉnh dưới trạng thái **“Cần thiết lập”**. Chỉ template vượt qua kiểm tra điều kiện mới có nút Start Editing khả dụng.

**“Đã lưu” và “Đã kiểm chứng dùng lại” là hai trạng thái khác nhau.** Khi Phase 3 chưa có, có thể lưu được package nhưng phải báo rõ khả năng áp dụng vào video mới chưa được triển khai.

## 5. Template độc lập phải lưu những gì?

### 5.1. Ba nhóm dữ liệu

1. **Draft mẫu bất biến**: cấu trúc timeline, metadata cần thiết và thông tin phiên bản CapCut.
2. **Mapping có phiên bản**: slot video, biến text, quy tắc thời lượng, âm thanh và export.
3. **Tài nguyên dùng lại**: nhạc, ảnh, logo, intro/outro và tài nguyên local mà clone cần.

Snapshot JSON hiện tại chưa bảo đảm độc lập: đường dẫn nhạc hoặc ảnh vẫn có thể trỏ vào cache/file bên ngoài rồi bị mất.

### 5.2. Package đề xuất

Ví dụ tổ chức trong storage, chưa phải cấu trúc đã triển khai:

    storage/templates/<template_id>/versions/1/
      manifest.json
      draft/
        draft_content.json
        draft_meta_info.json
        ...các file cần thiết đã được spike xác nhận
      mapping.json
      assets/
        <content_hash>.<extension>
      preview/
        cover.jpg

Manifest ghi:

- Template ID, version, thời điểm lưu.
- Hash draft và mapping, phiên bản schema mapping.
- CapCut app/format version lúc lưu.
- Danh sách tài nguyên: loại, hash, kích thước, nơi lưu, phụ thuộc bên ngoài.
- Slot đầu vào bắt buộc và phạm vi tính năng hỗ trợ.
- Nguồn project để truy vết; không dùng nguồn làm dependency bắt buộc của package đã độc lập.
- Kết quả kiểm tra cấu trúc và lịch sử kiểm chứng mở/render, kèm phiên bản app.

Danh sách file draft cần giữ phải được xác định qua spike. Không coi chỉ hai file JSON luôn đủ, cũng không copy toàn bộ cache, file tạm hoặc lock của CapCut một cách mù quáng.

### 5.3. Chính sách tài nguyên

| Loại | Đề xuất |
|---|---|
| Video mẫu sẽ được thay | Không bắt buộc copy cả file lớn; lưu metadata/slot. Khi áp dụng phải thay hết tham chiếu cần thay trước khi mở clone. |
| Nhạc/logo/ảnh/intro/outro cố định | Copy file local đọc được vào package; hash kiểm tra; viết đường dẫn tương ứng trên bản clone. |
| Video mẫu còn được dùng làm cảnh cố định | Phần phụ thuộc đó phải được giữ như asset cố định; không được bỏ chỉ vì trùng file video chính. |
| Font, hiệu ứng, nhạc cloud, tài nguyên gắn với CapCut | Lưu dependency và kiểm tra khả dụng; không coi một resource ID là bản sao độc lập. |
| Tài nguyên không hiểu/không truy cập được | Báo phụ thuộc chưa giải quyết; không gắn nhãn “độc lập hoàn toàn”. |

Chỉ copy file có thể truy cập bình thường; không dựa vào việc vượt cơ chế bảo vệ/tải nội dung chưa khả dụng.

Khi áp dụng template, dùng một bảng ánh xạ asset → đường dẫn đích và cập nhật các tham chiếu đã biết trên clone. Không sửa draft nguồn hoặc bản package đã xuất bản.

Không cần dựng preview video riêng trong MVP: ảnh bìa và tóm tắt đủ cho thư viện. “Thử template” mới là cách kiểm chứng kết quả bằng CapCut.

### 5.4. Ghi package an toàn

- Tạo trong thư mục staging thuộc storage.
- Chụp nguồn ổn định, copy tài nguyên cần thiết, kiểm hash và mapping.
- Hoàn tất package rồi mới chuyển sang thư mục version chính thức và ghi nhận phiên bản.
- Có cơ chế khôi phục/dọn staging khi crash; filesystem và SQLite không có chung một transaction.
- Bấm lưu lặp lại do timeout không sinh nhiều version giống nhau: mỗi phiên lưu có khóa thao tác.
- Không có package hoàn chỉnh thì không trả kết quả “đã sẵn sàng”.

MVP có thể chấp nhận copy asset riêng theo version để đơn giản. Chưa cần kho deduplicate toàn cục; phải báo dung lượng dự kiến và lỗi thiếu dung lượng trước khi hoàn tất.

## 6. Tính độc lập và giới hạn tự động hóa

Cần tách ba câu hỏi:

1. **Đã lưu được cấu hình chưa?**
2. **Asset có đủ để tạo clone trên máy này không?**
3. **Kiểu timeline này đã được hỗ trợ và kiểm chứng khi thay video chưa?**

Một template có đủ file vẫn có thể chứa compound hoặc keyframe chưa được hỗ trợ. Ngược lại, template đơn giản có thể chạy được trên máy hiện tại nhưng còn phụ thuộc font/hiệu ứng cài trong CapCut.

Giao diện nên hiển thị:

- **Cần thiết lập**: chưa chọn đúng slot hoặc chưa có quy tắc thời lượng.
- **Thiếu tài nguyên**: liệt kê file/dependency cần khôi phục.
- **Sẵn sàng tạo project**: đủ điều kiện cho engine clone đang có.
- **Cần kiểm tra trong CapCut**: cấu trúc/phiên bản chưa được kiểm chứng.
- **Đã kiểm chứng**: có kết quả thử thực tế cho đúng template version và CapCut version.

“Giữ nguyên phần không hiểu” chỉ an toàn khi đầu vào và thay đổi timeline không ảnh hưởng phần đó. Ví dụ, phụ đề cũ gắn với lời nói của video mẫu phải được gỡ hoặc tạo lại; giữ nguyên JSON sẽ tạo nội dung sai. Bản đầu cần phát hiện/khai báo các trường hợp như phụ đề, tracking, speed ramp, compound, transition phụ thuộc clip và yêu cầu xử lý thủ công khi chưa hỗ trợ.

Template generic là mục tiêu cấu trúc dữ liệu; không có nghĩa mọi kiểu dựng bất kỳ đều được tự động tái sử dụng ngay.

## 7. Thử template trước khi dùng hằng ngày

Trong trang template có thao tác **“Thử với video khác”**:

1. Chọn video thử và nhập biến.
2. Xem thời lượng dự kiến/cảnh báo.
3. Bấm **Start Editing — tạo bản thử**; đây mới là thời điểm tạo editing job.
4. Clone vào project mới có tên phân biệt, không ghi đè project mẫu.
5. Mở trong CapCut bằng cơ chế đã kiểm chứng hoặc hướng dẫn người dùng mở.
6. Kiểm tra timeline, text, nhạc, khung hình; xuất thử khi cần.
7. Ghi nhận kết quả cùng template version, CapCut version và mã job.

Các mức kiểm chứng không được gộp chung:

- Kiểm tra file/mapping tự động.
- Người dùng xác nhận project mở và timeline đúng.
- Có MP4 xuất thật, đã probe thông số.
- Người dùng kiểm tra hình/tiếng đúng mong muốn.

Một MP4 đúng duration/resolution chưa chứng minh hiệu ứng hay nội dung chữ đúng. Đổi mapping, asset, version template hoặc CapCut phải xem lại phạm vi kiểm chứng cũ.

## 8. Sửa template và tạo phiên bản mới

### 8.1. Chỉ đổi quy tắc

Ví dụ đổi cách xử lý nhạc hoặc cách tạo tiêu đề:

- Mở template → “Sửa quy tắc”.
- Lưu thành version mới, không thay mapping của version đã được job sử dụng.
- Bộ đếm là trạng thái sử dụng của template; job giữ giá trị đã cấp riêng.

### 8.2. Đổi cách dựng trong CapCut

Luồng mục tiêu sau khi có cơ chế clone:

1. Bấm **“Tạo bản để chỉnh template”**.
2. Chọn video mẫu cho slot thay thế nếu package không giữ video mẫu.
3. Bridge tạo bản làm việc riêng và mở/hướng dẫn mở trong CapCut.
4. Người dùng chỉnh trong CapCut.
5. Quay lại Bridge → **“Lưu phiên bản mới từ project…”**.
6. Chọn/xác nhận project, rà lại slot bị thay đổi, lưu v2.

Thao tác tạo bản chỉnh template là quản lý template, không tự tạo editing job cho video quay. Nếu muốn chạy thử pipeline thì dùng Start Editing ở mục 7.

Ở giai đoạn đầu chưa có nút tạo bản làm việc, người dùng có thể tự nhân bản một project trong CapCut rồi dùng “Cập nhật từ project…” để chụp phiên bản mới.

### 8.3. Không làm thay đổi ngầm

- Job đang chạy tiếp tục dùng version đã ghim.
- Version mới không kế thừa xác nhận “đã kiểm chứng” một cách tự động.
- Nếu segment ID thay đổi, mapping cũ phải được kiểm tra và xác nhận lại khi không tìm được đối tượng duy nhất.
- Fingerprint giống nhau không chặn lưu template riêng: hai template có thể cùng hình thức nhưng khác mục đích, biến hoặc quy tắc.
- Xóa project nguồn không được phá template đã được xác nhận độc lập.
- Sửa/xóa template không làm mất dữ liệu cần cho job đang chạy; MVP ưu tiên archive khi có tham chiếu.

## 9. Ví dụ đầy đủ cho nhu cầu hiện tại

### Lần thiết lập

Người dùng dựng project “Day 460” trong CapCut:

- Video 600 giây, tốc độ 30x → đoạn chính 20 giây.
- Text “Day 460” trong 1,8 giây đầu.
- Dòng chữ phụ cố định.
- Nhạc nền phủ đoạn chính.
- Khung hình 1920×1080, 30 fps.

Bấm “Lưu thành template”, chọn project đó rồi xác nhận:

| Thiết lập | Giá trị |
|---|---|
| Tên template | Nhật ký học tiếng Anh |
| Video đầu vào | Một video quay mới, dùng toàn bộ nguồn |
| Tốc độ | Giữ 30x từ mẫu |
| Thời lượng | Theo video mới |
| Text chính | Day {n}, lần tiếp theo 461 |
| Text phụ | Giữ nguyên |
| Tiêu đề | Neo đầu, 1,8 giây; nếu video ngắn hơn thì cắt đến hết video |
| Âm thanh gốc | Tắt theo mẫu |
| Nhạc | Copy asset; cắt theo video, nếu thiếu độ dài thì yêu cầu quyết định |
| Mặc định | Có |

Các giá trị này thuộc template cụ thể, không hardcode vào engine.

### Ngày tiếp theo

Video OBS mới dài 750 giây:

- Dock chọn video mới và template mặc định.
- Hiển thị “Day 461”, thời lượng đoạn chính dự kiến 25 giây.
- Bấm Start Editing.
- Bridge tạo job ghim v1 và số 461; clone project mới.
- Video chính 25 giây; text đầu 1,8 giây; nhạc 25 giây nếu asset đủ dài.
- Project mẫu và template v1 giữ nguyên.
- Phase 3 bàn giao project; Phase 4 mới tự export và kiểm tra MP4.

Nếu video mới chỉ dài 30 giây thì đoạn chính là 1 giây. Quy tắc đã chọn cắt tiêu đề về 1 giây; nếu chưa có quy tắc đó, hệ thống phải dừng để hỏi thay vì tạo timeline ngoài ý muốn.

## 10. Tái sử dụng code hiện có và phần cần bổ sung

Đây là định hướng thiết kế, chưa phải hợp đồng API cuối cùng.

| Thành phần | Tái sử dụng | Cần bổ sung |
|---|---|---|
| CapCut discovery | Catalog, danh sách project | Picker theo yêu cầu, xác nhận nguồn |
| Draft reader/inventory | Track, segment, material, warning | Kiểm tra tính nhất quán, capability cho việc thay thế |
| TemplateService | Template, version, snapshot | Save session, package asset, xuất bản version an toàn |
| Mapping | variables, audio, fit_to_template | Slot binding tường minh, time anchor, phạm vi đầu vào |
| Thư viện frontend | Thẻ template, mặc định | Wizard chủ động, mức sẵn sàng, cập nhật version |
| Fingerprint | Nhận diện giống nhau | Chỉ cảnh báo tham khảo khi người dùng tự lưu |
| Watcher/suggestions | Code hiện có | Đưa vào tùy chọn phụ, không bắt buộc để lưu |
| Phase 3 engine | Chưa triển khai | Áp package + mapping, clone + retime + job |
| Phase 4 | Chưa triển khai | Mở/export/verify bằng CapCut |

Mapping cần có schema version. Bản mới phải diễn đạt ít nhất:

- Slot thay video và các segment/material liên quan.
- Cách chọn vùng nguồn: toàn bộ nguồn hoặc vùng đã khai báo.
- Mode thời lượng và tốc độ.
- Vị trí neo và hành vi khi nội dung không vừa.
- Biến text, âm thanh gốc và nhạc nền.
- Tài nguyên cố định/dependency.
- Giới hạn cấu trúc được engine hỗ trợ.

Không suy ra lại toàn bộ mapping ở mỗi lần Start Editing. Engine đọc mapping đã xác nhận của version đã ghim.

## 11. Phạm vi bản đầu và phần để sau

### Bản đầu nên hỗ trợ

- Chủ động chọn một project CapCut đã lưu.
- Một video đầu vào, một segment chính liên tục, tốc độ cố định.
- Text cố định/biến đơn giản.
- Nhạc nền, logo/ảnh local.
- Quy tắc theo thời lượng video hoặc giữ thời lượng mẫu có lựa chọn rõ.
- Package độc lập cho asset local đã hỗ trợ.
- Template đặt tên, mặc định, version bất biến.
- Kiểm tra trước Start Editing và lỗi có lý do cụ thể.

Intro/outro cố định có thể thêm sau khi retime cơ bản ổn định; không cần để trở thành điều kiện bắt buộc của lát đầu.

### Chưa cam kết tự động hỗ trợ

- Tự hiểu ý đồ cắt ghép của video bất kỳ.
- Montage nhiều nguồn, nhiều vùng cắt liên hệ ngữ nghĩa.
- Tự tạo phụ đề mới, bám nhịp nhạc, tracking theo đối tượng mới.
- Speed ramp, keyframe/transition/compound chưa được kiểm chứng.
- Đọc hoặc lưu template cloud CapCut trực tiếp.
- Cài plugin/nút trong CapCut, tự nhận chính xác project đang mở.
- Di chuyển package sang máy khác mà mọi font/hiệu ứng đều có sẵn.

Các trường hợp này vẫn có thể được ghi nhận để người dùng cấu hình tiếp, nhưng phải báo rõ phần nào ngăn việc áp dụng tự động.

## 12. Kế hoạch đưa vào roadmap

Đề xuất thêm **Phase 2C — Chủ động lưu template** trước Phase 3. Đây là đề xuất trong tài liệu này, chưa thay đổi trạng thái roadmap.

| Lát | Kết quả có thể nghiệm thu | Phụ thuộc |
|---|---|---|
| C1 — Chọn nguồn | Nút lưu chủ động, picker, bản đọc nguồn ổn định | Discovery + reader hiện có |
| C2 — Thiết lập | Wizard xác nhận video/text/audio/thời lượng | C1 + schema mapping mới |
| C3 — Package | Snapshot + asset manifest, version bất biến, cảnh báo dependency | C2 + spike file cần giữ |
| C4 — Thư viện | Chọn mặc định, xem quy tắc, cập nhật phiên bản tường minh | C3 |
| P3.1 — Spike clone | Chứng minh package tạo project được CapCut mở đúng | C3 |
| P3.2 — Dùng lại | Start Editing áp mapping vào video mới, project ready | P3.1 |
| P3.3 — Thử và chỉnh | Thử video khác, bản làm việc chỉnh template, kiểm chứng version | P3.2 |
| P4 — Export | Tự điều khiển CapCut và verify MP4 thật | P3 |

Nên làm spike package/clone nhỏ ngay khi thiết kế C3 để tránh chọn cấu trúc lưu không đủ cho CapCut. Sau đó mới hoàn thiện toàn bộ wizard. Không cần đợi hệ thống watcher/fingerprint hỗ trợ thêm phong cách mới để thực hiện luồng này.

## 13. Các spike phải có bằng chứng thực tế

1. Project mẫu cần những file nào để mở bản clone ổn định trên phiên bản CapCut đang dùng?
2. Đăng ký draft mới khi CapCut đóng/mở hoạt động ra sao; khi nào catalog bị ghi đè?
3. Asset nhạc/logo/intro được chuyển sang package có còn được CapCut nhận sau khi đổi đường dẫn trên clone?
4. Có tham chiếu video mẫu ở proxy, extracted audio, compound hoặc dữ liệu phụ không?
5. Text có style giữ được định dạng khi chỉ thay giá trị biến không?
6. Retime segment chính và nhạc có đủ cho template mẫu, hay còn trường duration/time range cần đồng bộ?
7. Sau khi tạm làm nguồn project/asset ngoài package không khả dụng trong môi trường thử, template còn tạo project đúng không?
8. CapCut nâng phiên bản ảnh hưởng việc đọc/clone như thế nào?

Thử trên bản sao dùng cho kiểm chứng, không di chuyển/xóa file thật đang phục vụ công việc để chứng minh tính độc lập.

## 14. Tiêu chí nghiệm thu

### Lưu chủ động

- Tắt watcher vẫn lưu được template từ project người dùng chọn.
- Không cần lịch sử nhiều project; một project mẫu là đủ.
- Hai project trùng tên vẫn chọn đúng nguồn nhờ thông tin phân biệt.
- Project thay đổi trong lúc thiết lập không làm mapping cũ âm thầm áp vào nội dung mới.
- Cancel wizard không để lại template “ready” hoặc editing job.
- Lưu lặp do retry không nhân đôi template/version ngoài ý muốn.

### Template riêng và an toàn dữ liệu

- Hash project nguồn/video gốc không đổi sau mọi thao tác lưu, áp dụng và cập nhật.
- Package chứa đủ asset local cố định thuộc phạm vi hỗ trợ.
- Sửa project gốc không thay template đã lưu.
- Template độc lập vẫn dùng được khi nguồn thử bên ngoài bị làm không khả dụng.
- Lỗi copy/thiếu dung lượng không tạo version hoàn chỉnh giả.
- Job ghim v1 vẫn dùng v1 khi người dùng tạo v2.

### Dùng lại đúng ý định

- Stop Recording chỉ thêm recording; không sinh job.
- “Dùng template” chỉ chọn template; Start Editing mới tạo editing job.
- Video mới dài/ngắn hơn được xử lý theo mapping.
- Slot thay đúng clip đã chọn; asset cố định không bị thay nhầm.
- Chữ, bộ đếm, nhạc, âm thanh gốc và time anchor đúng quy tắc.
- Retry không đổi đầu vào/biến đã ghim và tạo draft mới an toàn.
- Cấu trúc chưa hỗ trợ phải có lý do chặn hoặc bước xử lý thủ công rõ ràng.
- Clone mở được trong CapCut và được xem lại với ít nhất hai video có thời lượng khác nhau.
- Chỉ báo export thành công sau khi có file thật được kiểm tra ở Phase 4.

### Chất lượng triển khai

Khi triển khai code, bổ sung kiểm thử cho các bất biến trên; chạy kiểm tra bắt buộc của repo và ghi rõ phần live chưa thử. Tài liệu đề xuất này không phải bằng chứng các chức năng đã hoạt động.

## 15. Các quyết định mặc định để bắt đầu

1. Dùng video thật đầu tiên đã dựng làm mẫu.
2. Nút lưu nằm trong Bridge; người dùng xác nhận project nguồn.
3. Setup một lần, lần sau chỉ nhập biến nếu cần rồi Start Editing.
4. Lưu template theo phiên bản bất biến và đóng gói asset local dùng lại.
5. Không dùng project sửa gần nhất làm nguồn thay đổi ngầm cho template đã đặt tên.
6. Giữ watcher/fingerprint như trợ giúp tùy chọn.
7. Bắt đầu với một slot video liên tục, tốc độ cố định.
8. Hoàn thành lưu chủ động ở 2C; hoàn thành áp dụng draft ở 3; tự export ở 4.
