# F168 · Báo cáo kiểm thử Phase 5.2

**Ngày kiểm thử 05/12/2026.** Baseline là `F168_Phase5_1_Refinement(2).zip` do nhóm đính kèm, trùng byte với ZIP Phase 5.1 đã bàn giao. SHA-256 `6510796ae401154d5c299a65970964c63231c7f6379908b642d7e4e4ff3fb5e7`. Mã nguồn lấy từ ZIP với SPEC v1.2.1 và 168 ca Pytest nền gồm 146 ca đến Phase 5 cùng 22 ca BR-01. Giữ nguyên các file ca Pytest cũ. Mở rộng phép kiểm Chromium có sẵn và thêm ba file Pytest. [Báo cáo Windows Phase 5.1 do nhóm cung cấp](TEST_REPORT_PHASE5_1.md).

## Nghiệm thu Windows do nhóm cung cấp · 05/12/2026

- **Lượt đầu.** Windows Docker Desktop Linux Engine, Compose 5.7.1. 142 Pytest PASS, 17 nhóm PASS / 1 FAIL / 6 SKIP. Bốn case Payment HTTP C4/C5 dừng ở GET /loans trong `tests/smoke.py` với KeyError vì response không có `items`, trước lúc xin OTP.
- **Chẩn đoán.** Dependency đã Healthy nhưng health qua Gateway trả 503 bốn lần rồi 200. Sau khi chờ route, lượt chẩn đoán đạt 209/24. Nginx DNS cache là giả thuyết; hiện tượng quan sát được là lệch thời điểm container và Gateway ready.
- **Lượt chính thức sau sửa.** `acceptance.ps1` poll `/health/{dep}` 15 lượt, timeout 3 s, nghỉ 1 s, yêu cầu HTTP 200 sau khi User/Loan trở lại Healthy. Không đổi business source hay assertion. Kết quả **209/209 Pytest, 24/24 nhóm PASS, FAIL=0 SKIP=0 BLOCKED=0, 7/7 Healthy**. C4/C5 4 PASS, Loan SQL audit, Request-ID qua bốn điểm, BR-01 22, Profile 26, migration 11, SVG 4. Cleanup chỉ project test.
- **Backup và nâng cấp.** `pg_dump -Fc`, `pg_restore --list` và `docker cp` cho cả ba database, 3/3 archive khác rỗng. Chưa restore thử trên Windows. Dùng project và volume `f168_demo_phase5`, cùng .env và cổng 8085, 7/7 Healthy. Seed Admin/Customer/products/loan đều `created=0`. PostgreSQL xác nhận `user_profiles` có 7 cột, `date_of_birth DATE NULL` và `address VARCHAR(255) NULL`, PK, UQ user_id và FK users giữ nguyên.
- **UI quan sát sau upgrade.** Có 4 gói, 3 đơn (2 APPROVED, 1 REJECTED), 2 khoản ACTIVE với dư gốc 6 và 11 triệu, 1 giao dịch SUCCESS 1.120.000 ₫. Welcome có minh họa, banner Gói vay nhỏ, hồ sơ 5 trường, Admin còn Gói vay. Chưa có xác nhận Windows riêng về Login/Register, lưu/F5/xóa profile và mobile. Chromium Work đi qua các luồng đó.
- Gmail thật Phase 5.2 chưa được nhóm báo chạy. Các kết quả ở trên do nhóm cung cấp trong chat, không coi là lượt Work chạy. ZIP Windows có runner sửa là baseline Phase 6/7.

## Kết quả Work Phase 5.2

| Hạng mục | Kỳ vọng | Kết quả quan sát |
|---|---|---|
| Hồi quy Pytest | Giữ đủ 168 ca | **168/168 PASS** trên Work native |
| API hồ sơ qua Gateway và PostgreSQL | Kiểm hợp đồng, quyền, lỗi, dữ liệu | **26/26 PASS** |
| Nâng cấp schema PostgreSQL | Bảng mới/cũ, thiếu một cột, xung đột, race, rollback | **11/11 PASS** |
| SVG qua Gateway | Tải đúng ba SVG local và 404 nếu thiếu | **4/4 PASS** |
| Build frontend | Cài theo lockfile, 4 test Node, TypeScript/Vite, Swagger | **4/4 PASS**, build thành công |
| Chromium thật | Desktop và mobile 390 px, Guest/Customer/Admin, API/DB thật | **PASS** cho các kịch bản bên dưới |
| Compose và PowerShell | Cấu hình hợp lệ, runner phân loại đúng kết quả | **PASS** cho compose config, parser và logic với CLI mô phỏng |
| Windows Docker Desktop, UI Windows, volume demo của nhóm | Runner **209 Pytest, 24 nhóm** và checklist UI ngắn | **BLOCKED trong Work**. Kết quả nhóm chạy Windows ghi ở phần trên. |
| Gmail thật Phase 5.2 | Xác minh bằng mail thật khi đến gate tương ứng | **Chưa chạy**. Lượt này dùng SMTP capture riêng cho test |

Tổng **209/209 Pytest PASS**, 168 hiện có và 41 mới. Work chạy hai lượt, từ source triển khai và từ ZIP giải nén sạch. Lượt ZIP cài bằng `npm ci --offline --no-audit --no-fund`, chạy lại 4 test Node, build, toàn bộ 209 Pytest và Chromium. Không có FAIL/SKIP trong lượt native cuối. ZIP đã kiểm tra toàn vẹn và đối chiếu mã nguồn đóng gói với bản đã chạy. Work chạy Linux native với Python 3.13.5, ba PostgreSQL 16.11 độc lập, Uvicorn Sync endpoints, Nginx 1.28.0, Node 22.16.0 và Chromium 158.0.8127.88. DB/secret/fixture được tạo riêng. SMTP capture bọc adapter trong tiến trình test; API, xác thực, OTP, transaction, gateway và truy vấn DB chạy thật.

### Đối chiếu phạm vi

| Mã | Phép kiểm và kết quả native |
|---|---|
| UI-16 | Login hai cột desktop, mobile form trước, ảnh tải local, bật/tắt hiện mật khẩu và giữ redirect |
| UI-17 | Banner hình tài chính nhỏ gọn, card dưới banner, mobile 390 px; Admin vẫn xem/preview và không có thao tác nộp đơn |
| UI-18 | Guest có hình và hai CTA; không gọi list gói, deep link bị chặn đúng, logout về Welcome |
| UI-19 | Hồ sơ đủ năm trường, email chỉ đọc. Lưu, F5, xóa về null. Hồ sơ không lưu trong browser storage |
| BR-02 | ISO date, ngày nhuận, ngày tương lai, Unicode/trim/control/độ dài, giữ giá trị nếu vắng field, xóa bằng null, 422 không ghi dở, quyền JWT/role/phân vùng |
| DB-01 | Bảng cũ giữ giá trị, UUID/FK, hash, timestamps và OTP. Hai cột mới mặc định null. GET/PATCH qua FastAPI với PostgreSQL, startup lặp giữ dữ liệu mới. Cột có sẵn một phần, xung đột kiểu/nullable/default, hai startup đồng thời, lỗi giữa hai DDL rollback |
| BR-03 | Payload Register cũ, xác minh OTP email capture, login. Hồ sơ mới có giá trị tùy chọn null và vẫn nộp đơn được, nghiệp vụ trả APPROVED theo dữ liệu thử |

Hồi quy Chromium còn đi qua BR-01 và BUG-01, xử lý nạp lại Đơn, tác vụ Admin, mã KH/UUID, định dạng số, Customer REJECTED, retry Payment cùng key/payload, reload xem lịch sử không phát thêm POST và đối soát hai kỳ đã trả trong Loan DB. Smoke CLI dùng OTP capture và kiểm replay qua Gateway. Dừng Loan DB/Loan API trả 503 rồi hồi phục 200, User/Payment Health tiếp tục sẵn sàng khi Loan DB dừng.

### PostgreSQL và xử lý lỗi trong lượt kiểm

Test tạo schema cô lập với bản DDL cũ, dữ liệu synthetic, chạy lifespan thực của User Service, ghi Profile qua API rồi khởi động và seed lặp. Đối chiếu snapshot gốc và dữ liệu sau lần chạy thứ hai. DB sạch đủ **4 + 5 + 3** bảng. Để thử rollback, test tạo lỗi PostgreSQL có chủ đích sau DDL đầu tiên. Lần đầu test bắt sai lớp ngoại lệ của callback psycopg2; đã sửa assertion để kiểm đúng `DivisionByZero` gốc, sau đó kiểm thử thành công. Startup có lock timeout 5 giây, dừng khi gặp cột có kiểu, nullable hoặc default xung đột. Chưa thao tác trên volume Windows hoặc backup của nhóm.

### Lệnh và giới hạn kiểm thử

- Frontend trong `frontend/` với Node 22: `npm ci --no-audit --no-fund`, `npm run test:formats`, `npm run build`.
- Hồi quy native: gọi `python -m pytest -q -p no:cacheprovider` theo các target trong `scripts/acceptance.ps1`, với tiến trình API/Gateway và PostgreSQL riêng. Ba target mới là `tests/test_phase5_2_profile.py`, `tests/test_phase5_2_schema.py` trong `services/user_service/` và `tests/test_phase5_2_assets.py` ở root. Test Profile/upgrade yêu cầu `F168_PHASE52_ISOLATED=1`, test qua Gateway dùng `F168_GATEWAY_URL` của stack test. Chạy `tests/browser_phase5.py` với Chromium, URL stack, biến fixture và thư mục ảnh riêng.
- Compose 2.39.4 chấp nhận `config -q` cho base, từng override và hai override gộp. Xác định đủ bảy service. Thử `up --build -d --wait` dừng trước khi tạo container vì môi trường từ chối socket Docker daemon.
- PowerShell 7.5.2 parse cả 10 script. CLI mô phỏng Compose 5.7.1 kiểm exit 0 với 209/24, exit 1 khi có ca thất bại, cleanup đúng project riêng và không in raw output chứa dữ liệu nhạy cảm. Kiểm exit 2 thực tế khi thiếu Docker. Các mode Phase 3/4/5/5.1 giữ số ca/nhóm theo logic runner khi mô phỏng. Windows PowerShell 5.1 chưa chạy trong môi trường này.
- Trên Windows, từ thư mục `f168` chạy `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5_2.ps1`. Kỳ vọng `Pytest passed: 209` và `Groups: PASS=24 FAIL=0 SKIP=0 BLOCKED=0`. [Checklist và hướng dẫn nâng volume demo](HUONG_DAN_TEST_PHASE5_2.md).

## Ảnh kết quả Chromium

[Guest desktop](evidence/F168_Phase5_2_Guest.png) · [Guest 390 px](evidence/F168_Phase5_2_Guest_Mobile.png) · [Login desktop](evidence/F168_Phase5_2_Login.png) · [Gói vay desktop](evidence/F168_Phase5_2_Products.png) · [Hồ sơ desktop](evidence/F168_Phase5_2_Profile.png) · [Hồ sơ 390 px](evidence/F168_Phase5_2_Profile_Mobile.png). Ảnh dùng dữ liệu test, trường email trong ảnh hồ sơ đã che.
