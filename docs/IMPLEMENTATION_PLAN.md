# F168 · Implementation Plan

Baseline: [PROJECT_SPEC.md v1.2](PROJECT_SPEC.md), 17 quyết định ở §7.3. Snapshot `main` được đọc tại `39a7a61fbdd55670df9dfe47ee5eba1874645b50`. Snapshot lịch sử đó có ba tài liệu thiết kế. Bản Phase 5 kế thừa ZIP Phase 4 nhóm đã nghiệm thu.

## Mốc nghiệm thu

| Phase | Phụ thuộc | Đầu ra cần bàn giao | Trạng thái ngày 30/11/2026 |
|---|---|---|---|
| 1 · Repository Foundation | SPEC v1.2, Python 3.13, Node 22, PostgreSQL 16, Compose v2 | Ba skeleton, Gateway, frontend trạng thái, cấu hình, tests, hướng dẫn | DONE · nhóm đã nghiệm thu thực tế trên Windows, Docker 41/41 PASS và 7/7 Healthy. [Bằng chứng](TEST_REPORT_PHASE1.md) |
| 2 · User Service | Foundation được nhóm xác nhận; DB User, Gmail thử nghiệm và tài khoản seed riêng | 4 bảng User, xác thực, profile và hai API nội bộ | DONE kỹ thuật · nhóm báo Windows 77/77, Gmail thật và checklist 18/18. [Bằng chứng](TEST_REPORT_PHASE2.md) |
| 3 · Loan Service | Foundation, contract xác minh account của User; PostgreSQL test riêng | 5 bảng Loan, preview, duyệt, lịch, settlement | DONE kỹ thuật · nhóm xác nhận Windows 108/108 tests, 11/11 nhóm. [Bằng chứng](TEST_REPORT_PHASE3.md) |
| 4 · Payment Service | API verified-email của User, validate/settle của Loan, SMTP | 3 bảng Payment, OTP, giao dịch, history và recovery | DONE kỹ thuật · Windows 137/137, 18/18 nhóm tự động và 7/7 nhóm Gmail thật. [Báo cáo](TEST_REPORT_PHASE4.md) |
| 5 · Frontend Integration | Contract và API thật của Phase 2–4, dữ liệu demo | Sáu nhóm màn hình Customer/Admin | Đã triển khai, chờ xác nhận Windows. [Báo cáo](TEST_REPORT_PHASE5.md) |
| 6 · Testing & Hardening | Hệ thống tích hợp, dữ liệu test cô lập, hai email OTP thật | Minh chứng E2E-01–06, C1–C5, regression | NOT STARTED |
| 7 · Documentation & Demo | Source, API, test report và dữ liệu demo đã kiểm chứng | Architecture diagram, ERD, báo cáo, demo, walkthrough A/B | NOT STARTED |

A sở hữu Loan, JWT/login/profile. B sở hữu Payment, register/OTP/SMTP. Hai người cùng review hợp đồng HTTP, Docker, giao dịch qua hai DB và bằng chứng demo. Mỗi phase đối chiếu SPEC → lập checklist → code → chạy test → sửa → cập nhật tài liệu. Chức năng chỉ được ghi DONE khi có bằng chứng chạy. Với gate thiếu môi trường, ghi BLOCKED theo hạng mục và giữ bằng chứng của phần đã chạy độc lập. Nhóm đã xác nhận bắt đầu Phase 2 ngày 27/11/2026. Nhóm đã nghiệm thu kỹ thuật Phase 2 và Phase 3, cho phép thực hiện Phase 4 ngày 30/11/2026.

## 1 · Repository Foundation

- [x] Kiểm tra cây Git và ZIP tham khảo. Đưa bản SPEC nguyên gốc vào `docs/`.
- [x] Dựng User, Loan và Payment bằng FastAPI sync, mỗi app có engine, metadata và session riêng. Health phải truy vấn PostgreSQL.
- [x] Khai báo ba DB/volume riêng, ứng dụng và Nginx bằng Compose. Chỉ Gateway có host port. Thêm frontend React/TS/Tailwind/Vite, OpenAPI/Swagger riêng, error envelope và request ID.
- [x] Kiểm tra cài dependency, build UI, khởi động ba app, định tuyến HTTP và chặn internal trong môi trường native. Kiểm tra khi DB/API dừng. Chi tiết ở test report.
- [x] Nhóm nghiệm thu trên Docker Desktop/Windows ngày 27/11/2026. Build, 7/7 Healthy, 41/41 tests, UI, Swagger Execute, cô lập Loan DB, request ID và persistence của Loan DB đều đạt theo bằng chứng nhóm gửi. Lượt Phase 1 chưa đo riêng User DB/Payment DB. Nhóm đã đo bổ sung cả ba cluster ở Phase 2.

**Phân công học.** A trace `/health/loan` qua Nginx đến `SELECT 1`. B trace `/health/payment`, giải thích 503 và đối chiếu request ID. Hai người đổi vai khi chạy lại.

## 2 · User Service

- [x] Viết models/constraints cho `users`, `user_profiles`, `otp_codes`, `refresh_tokens`; quan hệ profile 1–1. Chốt DTO, mã lỗi và data dictionary; tạo bảng bằng `create_all`, seed Admin verified từ env chạy lặp an toàn.
- [x] Triển khai phần B gồm register, chuẩn hóa email, hash password/OTP, verify/resend, SMTP SSL 465. OTP 6 chữ số, TTL 5 phút, 5 lần nhập sai, resend cách 60 giây, tối đa 5 lần/15 phút. Khóa hàng user trước khi đếm/tạo. Commit challenge trước SMTP và vô hiệu đúng challenge nếu gửi lỗi.
- [x] Triển khai phần A gồm OAuth2 form login bằng email, JWT HS256 60 phút, dependency role, profile và kiểm tra ACTIVE/verified. Cài hai API nội bộ và xác thực bằng token riêng. Bảng refresh được giữ theo ERD.

**Test native đã chạy.** Email trùng sau chuẩn hóa, password ngắn, OTP sai/hết hạn/replay/resend song song, SMTP fail, sai attempts phải được lưu; login account inactive/unverified, JWT sai/hết hạn, Customer vào Admin, ownership, internal token thiếu/sai. Seed Admin lặp an toàn. Bản [báo cáo Phase 2](TEST_REPORT_PHASE2.md) mô tả phần kiểm chứng thực tế.

- [x] Nhóm chạy Docker Desktop trên Windows với ZIP Phase 2, seed lặp, Swagger User và 77/77 tests PASS.
- [x] Nhóm chứng minh register → Gmail thật → verify → login qua Gateway (E2E-01).
- [x] Nhóm xác nhận nghiệm thu kỹ thuật Phase 2. Cập nhật GitHub và xoay secret trong ảnh vẫn chờ xác nhận.

## 3 · Loan Service

- [x] A tạo `loan_products`, `loan_applications`, `loans`, `installments`, `settlement_operations`; index unique có điều kiện một ACTIVE loan/user. Seed đúng hai gói SPEC §4.2. Contract và dữ liệu cho Payment được ghi trong Code Walkthrough.
- [x] Dùng một hàm Equal Principal cho preview và tạo loan. Tiền VND nguyên, lãi tính trên gốc đầu kỳ với Decimal/HALF_UP; kỳ cuối bù gốc. Lấy ngày nghiệp vụ Việt Nam, neo ngày gốc khi tháng ngắn. Snapshot điều khoản tại thời điểm duyệt.
- [x] Xác minh User trước xét duyệt; phân biệt malformed (422), trượt rule (201 REJECTED), dependency lỗi (503). Ghi application/loan/kỳ trong một transaction. Chỉ bắt unique violation đúng index khi hai đơn tranh chấp. Hoàn thiện public/customer/admin API §4.8.
- [x] Settlement nội bộ khóa loan rồi khóa kỳ, so khớp identity với snapshot khi replay; một commit đánh dấu PAID, trừ riêng gốc, kiểm tra CLOSED và lưu operation.
- [x] Kiểm chứng rate 0/12%, ROUND_HALF_UP, ngày 29/30/31, snapshot, rollback, owner/Admin, User HTTP thật và lỗi mạng. C1/C2/C3 đã chạy trên PostgreSQL 16.11 và HTTPX qua API thật. C3 có thêm ca ép hai transaction cùng đọc 0 trước khi insert.
- [x] Nhóm nghiệm thu Phase 3 ngày 30/11/2026, Windows Compose 5.7.1, 108/108 tests và 11/11 nhóm PASS. [Báo cáo Phase 3](TEST_REPORT_PHASE3.md).

## 4 · Payment Service

- [x] B tạo `payment_otps`, `payment_transactions`, `payment_attempts`. Lấy email đã verify và dữ liệu kỳ từ đúng service. Giới hạn OTP trên toàn bộ kỳ của cùng user, dùng transaction-level advisory lock theo UUID user. Verify dưới row lock, cấp vé UUID một lần, TTL 5 phút. OTP mới vô hiệu vé cũ cùng kỳ.
- [x] Tìm transaction theo user/key và SHA-256 canonical JSON trước khi yêu cầu vé. Với giao dịch mới, khóa OTP row, consume vé và ghi PENDING trong một commit. Cùng key khác fingerprint trả 409. Không log vé.
- [x] Commit PENDING và attempt trước HTTPX. Mỗi lượt tối đa hai lần gọi, timeout 5s, nghỉ 1s trước retry, giữ cùng operation_id. Chưa rõ kết quả → REQUIRES_RECONCILIATION. Dùng chung nghiệp vụ cho retry và `reconcile.py`. Bảo vệ terminal state; thêm history/detail/Admin.
- **Test/gate.** Nhận Gmail OTP thanh toán thật; sai chủ/hết hạn/vé dùng lại/SMTP lỗi. Double-click, hai key cùng vé, hai request cùng key (C4). Hai nhóm cùng kiểm tra C1/C2 và mô phỏng mất phản hồi sau Loan commit (C5); đối chiếu count/amount ở hai DB, attempt và snapshot. E2E-04/05.

- [x] Nhóm chạy `scripts/verify_phase4.ps1` trên Windows và đạt 18/18 nhóm.
- [x] Nhóm chạy `scripts/verify_phase4_gmail.ps1`, nhận OTP thật, đạt 7/7 nhóm. Phase 4 DONE kỹ thuật.

## 5 · Frontend Integration

- [x] A phụ trách login/profile, gói/preview/nộp đơn, My Loans và Admin gói/đơn/loan; B phụ trách register/verify, payment/OTP, history và Admin giao dịch. Hai người thống nhất sáu nhóm màn hình theo §4.9.
- [x] Native fetch qua `/api/v1`; Auth Context + sessionStorage cho JWT, xóa khi logout/401. OTP/vé chỉ ở memory. Giữ key/payload khi retry; sau refresh tra history và trạng thái kỳ. Hiển thị loading/empty/error, trạng thái chưa xác định và gói inactive cho Admin.
- [x] Chuẩn bị `seed_demo.py` cho user và loan đủ điều kiện, ít nhất hai kỳ đã đến hạn. Seed lặp không nhân đôi dữ liệu.
- **Test/gate.** Chạy hai vai qua trình duyệt, dùng API thật, một giao dịch thành công và một retry; kiểm tra key giữ nguyên, giao dịch, kỳ và dư nợ khớp DB. Demo không cần sửa DB bằng tay.

- [ ] Nhóm chạy `verify_phase5.ps1` trên Windows, xem UI bằng Customer và Admin, rồi gửi bảng nghiệm thu.
- [ ] Nhóm xác nhận lượt demo trình duyệt trên Windows. Hai gate Gmail lịch sử đã ghi ở Phase 2/4; có thể dùng một OTP Payment thật trong demo UI.

## 6 · Testing & Hardening

- [ ] Tạo DB/volume test tách demo. Pytest + HTTPX cho API integration/E2E, ghi expected/actual và phiên bản. Hai lần smoke Gmail thực (User và Payment), mock SMTP trong automated tests.
- [ ] E2E-01 đăng ký đến login; 02 đơn trượt chính sách; 03 duyệt và rollback; 04 kỳ đến hạn thanh toán; 05 duplicate/replay; 06 quyền Admin, ownership và internal token.
- [ ] A chuẩn bị PostgreSQL + hai request độc lập cho C1 (hai operation khác nhau trên cùng kỳ qua Loan internal API) và C2 (hai kỳ cùng loan); C3 một ACTIVE loan. B chuẩn bị C4 vé/key và C5 reconcile. Cả hai ghi response, dữ liệu trước/sau, số operation và attempts; che bí mật.
- **Gate.** Bằng chứng C1 chỉ giảm gốc một lần; C2 giảm đúng tổng hai phần gốc; C3 không orphan; C4 một thanh toán logic; C5 reconcile cùng operation và bảo toàn terminal. Chạy lại deployment, seed, validation, quyền, request ID, UI. Mỗi FAIL có lỗi tái hiện, bản sửa và kết quả chạy lại.

## 7 · Documentation & Demo

- [ ] Cập nhật README, architecture diagram, ERD đủ 4+5+3 bảng, data dictionary, Swagger/OpenAPI, test report, demo script và walkthrough trỏ đến hàm có thật. A viết phần Loan/JWT; B viết Payment/OTP. Đối chiếu diagram, đường dẫn, payload và source.
- [ ] Thành viên còn lại giải nén sạch, build, seed và chạy từ README. Demo register → email OTP → login → vay → kỳ đến hạn → thanh toán OTP → history; tiếp theo C1/C2, rồi recovery C5. Dùng hai kỳ đã đến hạn từ seed.
- **Gate.** Có bằng chứng chạy từ môi trường sạch, có API/DB/UI thật, diagram kiến trúc, hai demo tranh chấp và kiểm tra dư nợ. A giải thích thứ tự khóa và giảm gốc; B giải thích PENDING/operation_id; cả hai liên hệ Units 18–21. Rubric 9.0–9.5+ là mục tiêu đánh giá của nhóm.

## Đối chiếu bài giảng

| Bài của giảng viên | Phần tương ứng trong F168 |
|---|---|
| [Unit 18 · JWT](https://fastapi-docs.duonghuuphuc.com/unit-18-jwt-authentication-with-fastapi) | Phase 2 dùng pwdlib, form login, bearer token và phân quyền. |
| [Unit 19 · Microservices](https://fastapi-docs.duonghuuphuc.com/unit-19-building-and-communicating-microservices) | Phase 1 tách process/DB. Phase 3–4 dùng HTTPX sync và xử lý service không sẵn sàng. |
| [Unit 20 · Third-party services](https://fastapi-docs.duonghuuphuc.com/unit-20-integrating-third-party-services) | Phase 2/4 vận dụng xử lý lỗi, timeout, retry và idempotency vào Gmail SMTP và payment. |
| [Unit 21 · Containerization](https://fastapi-docs.duonghuuphuc.com/unit-21-containerizing-and-deploying-microservices) | Phase 1 dùng Dockerfile, service name, Compose network, env và healthchecks. |
| [Unit 22 · Integration testing](https://fastapi-docs.duonghuuphuc.com/unit-22-end-to-end-microservice-integration-and-testing) | Tham khảo cho E2E qua Gateway ở Phase 6. |

## Điều kiện chuyển từ Phase 1 sang Phase 2

- [x] Nhóm chạy build, test và restart trên Docker Desktop. Gói, ngày chạy và bằng chứng xem trong [báo cáo Phase 1](TEST_REPORT_PHASE1.md).
- [x] Nhóm xác nhận nghiệm thu Phase 1 và cho phép bắt đầu Phase 2 ngày 27/11/2026.
- [x] Nhóm hoàn tất nghiệm thu kỹ thuật Phase 2 gồm Windows, Gmail, API và persistence. [Minh chứng](TEST_REPORT_PHASE2.md).
