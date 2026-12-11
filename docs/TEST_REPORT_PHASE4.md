# F168 · Báo cáo kiểm thử Phase 4 — Payment Service

**Phase 4 DONE kỹ thuật ngày 30/11/2026.** Nhóm xác nhận Windows 137/137 Pytest, 18/18 nhóm tự động và 7/7 nhóm Gmail OTP thanh toán thật. Work cũng đã chạy 137/137 Pytest trên Linux native, trình bày riêng bên dưới. Phase 3 đã DONE kỹ thuật theo [bằng chứng Windows do nhóm cung cấp](TEST_REPORT_PHASE3.md).

## Bằng chứng Windows do nhóm cung cấp

Nhóm chạy từ `D:\Projects\F168\Phase 4\f168` trên PowerShell, Docker Desktop Linux Engine và Compose 5.7.1. Project tự động `f168_phase4_test_9ffcd77c6a23` dùng localhost:63003 và 7/7 container Healthy.

| Lượt | Kết quả thực tế của nhóm |
|---|---|
| Pytest | User 35, Loan core 26, Payment Foundation 5, Gateway 34, Loan HTTP C1–C3 7, Loan khi User dừng 1, Payment PostgreSQL 23, Payment HTTP C4/C5 4, Payment khi User dừng 1, Payment khi Loan dừng 1. Tổng 137/137. |
| Tự động | PASS=18 FAIL=0 SKIP=0 BLOCKED=0. Loan seed 2 rồi 0, fixtures verified, trace Gateway–Loan–User và trace OTP qua bốn log. User outage 503, không sinh đơn, User phục hồi. Payment fixture có ba kỳ đến hạn mỗi loan. Loan audit đúng một operation mỗi fixture, số tiền và dư gốc đúng. Cleanup chỉ dọn project test mới. |
| Gmail thật | PASS=7 FAIL=0 SKIP=0 BLOCKED=0. Docker, 7 Healthy, fixtures, nhận và verify OTP qua Gateway, một transaction và một attempt SUCCESS, lịch sử và replay đúng, Loan audit và cleanup PASS. |

C1/C2 chạy trực tiếp Loan internal; kiểm Payment C4/C5 riêng. Gmail User thật đã được nhóm nghiệm thu tại Phase 2. Đây là bằng chứng backend, giao diện nghiệp vụ thuộc Phase 5. Cập nhật GitHub và thay mới secret từng xuất hiện trong ảnh vẫn chờ nhóm xác nhận.

## Môi trường và lệnh đã chạy

Source kế thừa ZIP Phase 3. Work dùng Python 3.13.5, ba PostgreSQL 16.11 độc lập, Uvicorn cho từng service, HTTPX sync và Nginx native. Nginx trỏ upstream tới loopback. Mỗi lượt dựng DB mới và chạy `create_all` để đo 4 bảng User, 5 Loan và 3 Payment. Frontend skeleton xây bằng Node 22, `npm ci --prefer-offline --no-audit --no-fund` và `npm run build`. Các lệnh Pytest dưới đây chạy tại thư mục service tương ứng với biến DB và secret tạm trong process. Lệnh chung là `python -m pytest -q -p no:cacheprovider`.

| Nhóm | Target / điều kiện | Actual |
|---|---|---:|
| User regression | User `tests` | 35 PASS |
| Loan core và C3 | Loan `tests/test_foundation.py tests/test_schedule.py tests/test_transactions.py`, project cô lập | 26 PASS |
| Payment Foundation | Payment `tests/test_foundation.py` | 5 PASS |
| Gateway | `tests/test_gateway.py`, qua Nginx thật | 34 PASS |
| Loan HTTP, C1–C3 | Loan `tests/test_live.py` sau seed và đăng nhập thật | 7 PASS |
| Loan khi User dừng | Loan `tests/test_user_down_live.py` | 1 PASS |
| Payment schema, OTP, rollback, race, recovery | Payment `tests/test_payment.py`, PostgreSQL thật, kiểm soát HTTP/SMTP ở biên | 23 PASS |
| Payment khi dependency dừng | Payment `tests/test_outage.py` chạy hai lần, dừng User rồi Loan riêng rẽ | 2 PASS |
| Payment C4/C5, E2E-04/05 và quyền E2E-06 | Payment `tests/test_live_payment.py`, HTTP và hai DB thật, SMTP capture | 4 PASS |
| **Tổng** | **108 regression + 29 bổ sung** | **137 PASS** |

Trong lượt native, Payment Foundation và Payment core chạy chung và in `28 passed`. Mỗi outage trả 503 đúng service, giữ nguyên số challenge rồi phục hồi dependency. Các phép đo ngoài Pytest gồm Loan seed 2 rồi 0, Admin seed hai lần, startup 12 bảng, truy vết, CLI đối soát và audit Loan DB. Thử dừng riêng Loan DB rồi Loan API cho kết quả 503, khởi động lại trở về 200. Đã diễn tập riêng CLI của smoke với một Customer mới, thư mô phỏng và OTP đưa qua stdin.

Gateway giữ đủ 34 tests. Bốn ca trước đây chờ Payment trả 404 nay kiểm POST OTP request/verify, GET history/admin khi thiếu JWT trả 401 `INVALID_TOKEN`, đúng service, envelope và request ID. Test OpenAPI so đầy đủ path/method và OAuth2 trên từng operation Payment. Kiểm chặn internal và route vắng vẫn chạy.

## Bằng chứng nghiệp vụ

| Case | Cách tạo điều kiện và kết quả đã kiểm |
|---|---|
| Rate limit và SMTP | Gửi đồng thời hai request đầu cho cùng user cho một challenge và một 429. Chuỗi sáu số giữ zero đầu, hash/TTL được kiểm trong DB. Thử gửi tới các kỳ khác nhau, ép SMTP lỗi, vẫn chịu mốc 60 giây và giới hạn 5/15 phút. Lỗi SMTP đến sau verify hoặc sau resend giữ nguyên vé hoặc challenge mới. |
| Verify và vé | Hai verify song song chỉ nhận một vé. Sai owner/kỳ trả 404. Lần nhập sai 1–5 được kiểm lại qua session khác. OTP/vé hết hạn bị từ chối, vé cũ bị thu hồi sau resend. DB từ chối token thiếu expiry, vé trên OTP chưa consumed và attempts âm. |
| PENDING, rollback, kết quả chưa rõ | Ép lỗi sau flush khi tạo transaction, session khác thấy vé còn hiệu lực và chưa có giao dịch. Cùng key với hai vé hợp lệ cạnh tranh chỉ consume vé thắng. Retry PENDING/REQUIRES tìm key trước dependency và trước vé. Chỉ lỗi nghiệp vụ allowlist của Loan mới tạo FAILED. 403 token nội bộ, 5xx, snapshot thiếu trường/sai tổng đều UNKNOWN. |
| C1 | Hai operation khác nhau cùng kỳ, trực tiếp Loan, HTTP 201 và 409. Một operation được lưu, gốc 12 triệu → 8 triệu. |
| C2 | Hai kỳ đến hạn của cùng loan, hai operation độc lập, 201/201. Loan trừ đủ hai phần gốc, cuối lịch CLOSED với dư 0. |
| C3 | Hai đơn đồng thời, một APPROVED và một REJECTED, đúng một loan ACTIVE. Giữ ca ép tranh chấp tại unique index PostgreSQL. |
| C4 / E2E-04/05 | Customer login thật, lấy kỳ đến hạn, gửi OTP qua Gateway, verify và POST Payment. Double-click cùng key/payload trả 201/200, cùng ID. Hai key cùng vé chỉ một giao dịch thắng. Cùng key đổi payload trả 409. Đối chiếu đúng một transaction, một OTP consumed, hai cột vé NULL, attempt numbers liên tục và một Loan operation cho kỳ. |
| C5 / E2E-05 | Fault injection chỉ trong test tại Payment HTTP client. Loan trả 201 sau commit rồi 200 replay, client bỏ cả hai response và mô phỏng ReadTimeout. Payment ghi REQUIRES_RECONCILIATION, hai attempt UNKNOWN. Chạy `python reconcile.py <id>` thực qua process mới, cùng operation nhận snapshot cũ, attempt 3 SUCCESS. Retry HTTP sau đó trả 200. Ca riêng ép phản hồi UNKNOWN tới sau FAILED để kiểm terminal và thứ tự attempts. |
| Số liệu hai DB | Mỗi fixture E2E khởi đầu 3 kỳ đến hạn, gốc 12.000.000 VND. Kỳ 1 total_due 4.120.000. Loan ghi PAID, principal_paid 4.000.000, interest_paid 120.000, dư 8.000.000 trước và sau replay. Audit Loan so cả identity gồm user, kỳ, payment transaction, amount và operation_id với giao dịch trả từ Payment. |
| E2E-06 và trace | Customer khác xem detail nhận 404, history của họ trống, truy cập Admin nhận 403. Admin xem detail/list và bị chặn thao tác Customer. Một request xin OTP có cùng X-Request-ID tại Gateway, Payment, User và Loan. |

**Lỗi đã sửa trong quá trình chạy.** Một lượt test C4 phát hiện assertion lấy cố định key của thread đầu. Khi thread thứ hai thắng, assertion tiếp theo kiểm nhầm key. Test hiện lấy key từ chính HTTP request nhận 201 rồi kiểm 409 `IDEMPOTENCY_KEY_CONFLICT`. Kiểm số giao dịch, attempt, operation và số dư vẫn áp dụng cho cả hai thứ tự. Lượt regression cuối không còn test FAIL.

## Nghiệm thu Windows và Gmail

Trong PowerShell, từ thư mục `f168` có `docker-compose.yml`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase4.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase4_gmail.ps1
```

| Checklist của nhóm | Kỳ vọng | Trạng thái tại bàn giao |
|---|---|---|
| Linux Engine, Compose major ≥2 có `up --wait`, 7 Healthy | Bản sửa chấp nhận 5.7.1. Runner kiểm exit code của version, capability và startup | BLOCKED trong lượt Work cũ · PASS trên máy nhóm |
| Runner tự động trên Windows | 18 PASS, 0 FAIL/SKIP/BLOCKED, exit 0. SMTP chỉ capture trong container Payment riêng | PASS trên máy nhóm |
| Smoke Gmail thật | 7 PASS, 0 FAIL/SKIP/BLOCKED, exit 0. Customer fixture verified, email đến thực tế, nhập đúng một OTP, settle/history/replay/audit đều đạt | BLOCKED trong lượt Work cũ · PASS trên máy nhóm |
| Dữ liệu và minh chứng | Dòng cleanup PASS trên mỗi lượt. Lưu hai bảng tổng kết, không chụp mã hoặc mật khẩu | Cleanup PASS trên máy nhóm |

Runner nhận `SMTP_USERNAME`, `SMTP_APP_PASSWORD` và `DEMO_CUSTOMER_EMAIL` từ cấu hình cục bộ, hỏi kín khi thiếu. Mã nhận từ Gmail nhập ở lời nhắc, không đưa lên dòng lệnh. Gửi SMTP lỗi có trạng thái BLOCKED. Nếu sau khi nhận mã phần verify/settle/audit sai, lệnh báo FAIL. Smoke có thể chạy lại độc lập. Chi tiết tạo App Password, seed, cổng và cleanup ở [README](../README.md).

**Phạm vi bằng chứng công cụ.** Compose standalone 2.39.4 đọc được cả cấu hình chính và override test, liệt kê 7 service. Lệnh `up --build -d --wait --wait-timeout 180` bị từ chối khi kết nối socket Docker Engine. PowerShell 7 trên Linux parse các script. CLI Docker giả lập trả chuỗi 5.7.1 để chạy thử preflight, báo cáo, cleanup và exit 0/1/2. Luồng Gmail của runner cũng được diễn tập với input giả. Work chưa chạy PowerShell 5.1 hay PowerShell 7 trên Windows. Gmail User thật ở Phase 2 và kết quả Windows ở Phase 3 vẫn là bằng chứng lịch sử riêng của nhóm.

## File và phạm vi thay đổi

| File hoặc nhóm file | Lý do |
|---|---|
| Payment `app/models.py`, `schemas.py`, `dependencies.py`, `errors.py`, `config.py`, `database.py`, `main.py` | Tạo đúng 3 bảng, DTO, quyền, cấu hình startup, Swagger và envelope |
| Payment `app/services/{otp_service,payment_service,user_client,loan_client,mailer}.py`, `app/routers/{payments,admin}.py`, các `__init__.py` | Hai luồng OTP/giao dịch, API Customer/Admin và tích hợp HTTP/SMTP |
| Payment `reconcile.py`, `Dockerfile`, compose chính | CLI vận hành, cấu hình runtime và đóng gói |
| Payment `tests/{test_payment,test_live_payment,test_outage,smoke,smtp_capture}.py` và `tests/__init__.py` | PostgreSQL, race, C4/C5, E2E, helper nhận OTP tại biên test |
| User/Loan `tests/phase4_fixture.py`, `tests/test_gateway.py` ở root | Dữ liệu cô lập, audit, cập nhật route và OpenAPI. Chỉ thêm fixture ở User và Loan |
| `scripts/{acceptance,verify,verify_phase3,verify_phase4,verify_phase4_gmail}.ps1`, `scripts/compose.phase4-test.yml` | Preflight chung, stack cô lập, báo cáo và Gmail thật |
| README, IMPLEMENTATION_PLAN, CODE_WALKTHROUGH, TEST_REPORT_PHASE3/4 | Hướng dẫn Windows, lộ trình A/B, trạng thái và nguồn bằng chứng |

Gợi ý branch `feature/phase4-payment-service` từ nhánh đã tích hợp Phase 3. Commit đề xuất `feat: implement F168 Phase 4 payment service`. Việc cập nhật GitHub và thay secret từng xuất hiện trong ảnh vẫn chờ nhóm xác nhận.
