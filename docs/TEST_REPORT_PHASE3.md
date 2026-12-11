# F168 · Báo cáo kiểm thử Phase 3

**Phase 3 DONE kỹ thuật ngày 30/11/2026.** Phần 1 ghi lượt native do Work chạy. Phần 2 ghi lượt Windows thật do nhóm thực hiện. [SPEC v1.2](PROJECT_SPEC.md) · [Nghiệm thu Phase 2](TEST_REPORT_PHASE2.md).

## 1. Linux native trong Work

Lượt Work dùng Linux, Python 3.13.5, PostgreSQL **16.11** (ba cluster cô lập), ba Uvicorn và Nginx **1.28.0**. Nginx native thay tên upstream Docker bằng địa chỉ loopback, giữ cấu hình routing, lỗi và chặn internal. Node **22.16.0** và npm **10.9.2** được dùng để chạy `npm ci` và `npm run build`. Regression User dùng SMTP mock; ca Loan HTTP đăng nhập thật qua User, còn User DB test được chuẩn bị bằng fixture. Payment vẫn là skeleton Phase 1.

| Nhóm | Lệnh đã chạy | Actual |
|---|---|---|
| User regression | `python -m pytest -q -p no:cacheprovider tests` tại User | 35 PASS |
| Loan core | `python -m pytest -q -p no:cacheprovider tests/test_foundation.py tests/test_schedule.py tests/test_transactions.py` tại Loan, `F168_PHASE3_ISOLATED=1` | 26 PASS |
| Payment regression | `python -m pytest -q -p no:cacheprovider tests` tại Payment | 5 PASS |
| Gateway regression | `python -m pytest -q -p no:cacheprovider tests/test_gateway.py` với Nginx thật | 34 PASS |
| Loan HTTP/C1/C2/C3 | `F168_PHASE3_LIVE=1`, `python -m pytest -q -p no:cacheprovider tests/test_live.py` tại Loan | 7 PASS |
| User outage | `F168_EXPECT_USER_DOWN=1`, `python -m pytest -q -p no:cacheprovider tests/test_user_down_live.py` tại Loan sau khi dừng Uvicorn User | 1 PASS |
| **Tổng Pytest** | 6 nhóm test, cùng một lần chạy trên source | **108 PASS, 0 FAIL** |

Các lệnh có thêm cấu hình DB, URL HTTP và secret test trong môi trường riêng. Lượt đầu phát hiện Gateway regression vẫn đòi 404 cho các route Loan mới và thư mục static chưa có bản build. Đã cập nhật test để kiểm đúng method, mã lỗi/HTTP, owner của route, OpenAPI và request ID. Đã cài deps và build static trước các lượt kiểm lại.

## 2. Windows Docker Desktop — bằng chứng nhóm cung cấp

Nhóm chạy `scripts/verify_phase3.ps1` trong PowerShell tại `D:\Projects\F168\Phase 3\f168`, ngày 30/11/2026. Lượt đầu bị BLOCKED ngay preflight vì ZIP cũ chỉ nhận Compose 2.x. Linux Engine đang hoạt động, Compose 5.7.1 hỗ trợ `--wait` và stack Phase 2 vẫn có 7 container Healthy. Nhóm thay regex `^v?2\.` bằng `^v?(?:[2-9]|[1-9][0-9]+)\.` rồi chạy lại trên Windows.

| Nhóm kiểm thử | Kết quả của nhóm |
|---|---|
| Docker | PASS · Linux Engine, Compose 5.7.1 |
| Compose | PASS · 7/7 container chạy và Healthy |
| Seed / fixtures | PASS · seed Loan tạo 2 rồi 0, Customer verified và Admin sẵn sàng |
| User regression | PASS · 35 tests |
| Loan schema, schedule, rollback, C3 | PASS · 26 tests |
| Payment Foundation | PASS · 5 tests |
| Gateway regression | PASS · 34 tests |
| Loan HTTP, C1–C3 | PASS · 7 tests |
| Request ID | PASS · cùng ID ở Gateway, Loan và User |
| User outage / recovery | PASS · 1 test, HTTP 503, không ghi đơn, User phục hồi |
| Cleanup | PASS · chỉ dọn project kiểm thử mới |

**Tổng cộng 108/108 Pytest PASS và 11/11 nhóm PASS**, FAIL=0, SKIP=0, BLOCKED=0. C1/C2 đã nghiệm thu ở API settlement nội bộ của Loan. ZIP Phase 4 áp dụng bản sửa phiên bản trong preflight dùng chung cho cả hai thế hệ runner. Cập nhật GitHub và thay mới secret vẫn chờ nhóm xác nhận.

## Expected và actual theo gate

| Gate | Kỳ vọng và kết quả đã quan sát |
|---|---|
| Schema & seed | Loan startup tạo đúng 5 bảng. PostgreSQL báo unique index trên user_id với predicate ACTIVE. Hai lần chạy `python seed.py` từ DB mới cho `created=2` rồi `created=0`. Seed giữ chỉnh sửa Admin. |
| Equal Principal và thời gian | 12 triệu / 12 kỳ / 12% cho tổng lãi 780.000 VND, kỳ đầu 1.120.000 VND. Ví dụ 120 triệu trong SPEC cho 7.800.000 tổng lãi. Rate 0 không có lãi. Kiểm HALF_UP, bù kỳ cuối và ngày 29/30/31. Kiểm ranh giới 17:00 UTC đổi sang ngày mới ở Việt Nam. Preview 200, số hàng nghiệp vụ trước/sau bằng nhau. |
| Application & snapshot | Malformed 422, gói vắng 404, account không đủ điều kiện 403. Đơn ngoài chính sách 201 REJECTED và không sinh loan/kỳ. Đơn hợp lệ 201 APPROVED kèm lịch. Patch rate của gói rồi đọc lại khoản vay và lịch cũ, cả hai giữ snapshot. |
| Rollback application | Chèn lỗi ở `before_commit` sau khi ứng dụng đã flush app/loan/kỳ thật. Session khác không thấy đơn, khoản vay hoặc kỳ của user thử. |
| Authorization, ownership | Owner truy vấn được hồ sơ vay, Customer khác nhận 404, Customer vào Admin nhận 403, Admin xem được các resource được cấp quyền. List thử phân trang. Kiểm tạo/bật gói, ẩn gói inactive ở public, rate phải là chuỗi và validate hạn mức. |
| User HTTP / tracing | Gateway → Loan → User thật, cùng request ID xuất hiện trong cả ba log. Test account ACTIVE/verified, chưa verify, INACTIVE và UUID vắng. Test timeout 5 giây dùng HTTPX MockTransport. Khi dừng User process thật, Loan trả 503 `USER_SERVICE_UNAVAILABLE`, số đơn giữ nguyên. Sau restart User health trở về 200. |
| Internal checks | Host qua Gateway nhận 403 kể cả với token nội bộ hợp lệ. Gọi riêng Loan với token thiếu/sai nhận 403. Kỳ tương lai không payable; kỳ quá hạn chuyển OVERDUE. Chặn sai owner, sai amount, chưa đến hạn. |
| C1 · cùng kỳ, hai operation | Hai HTTP request trực tiếp Loan, cùng kỳ và hai operation độc lập → 201/409. Kỳ PAID, đúng một snapshot, gốc 12.000.000 → 8.000.000. Tiền lãi đi vào `interest_paid` riêng. |
| C2 · hai kỳ của cùng loan | Hai HTTP request trực tiếp, hai kỳ đến hạn và operation độc lập → 201/201. Snapshot có dư gốc 4.000.000 và 0. DB cuối dư 0, loan CLOSED, cả ba kỳ PAID, đúng ba settlement operations tính cả C1. |
| C3 · hai đơn vay | Hai HTTP request qua Gateway login thật → 201 APPROVED và 201 REJECTED `ACTIVE_LOAN_LIMIT`, một loan ACTIVE, một bộ ba kỳ và hai đơn. Test DB riêng còn ép cả hai đọc count=0 trước khi insert để chứng minh branch unique violation. |
| Replay & rollback settlement | Gửi lại cùng operation sau khi loan đã CLOSED → 200 trả snapshot dư gốc cũ 8.000.000. Thay amount, user, kỳ hoặc payment_transaction_id → 409. Hai request giống hệt chạy đồng thời → 201/200, một operation, một lần giảm gốc. Lỗi sau flush operation rollback kỳ, dư nợ và snapshot trước khi retry hợp lệ. |
| UI, Swagger, health | Vite/TypeScript build PASS. Chromium kiểm trang trạng thái 1280/390 và Swagger Loan/User Execute. Dừng Loan DB → Loan 503, User/Payment vẫn 200, Loan phục hồi 200. Dừng Loan API → Gateway 503 và phục hồi 200. |
| PowerShell | Parser PowerShell 7.5.2 PASS. Chạy script với Docker CLI giả lập cho nhánh thành công và nhánh test lỗi, kiểm exit 0/1, báo cáo nhóm và lọc đầu ra, kể cả một dòng giả lập chứa giá trị nhạy cảm. Chạy script khi không có Docker CLI kiểm exit 2, BLOCKED và các mục SKIP. Docker CLI giả lập chỉ kiểm logic runner. |

## BLOCKED và phạm vi nghiệm thu

- Compose v2.39.4 nhận cấu hình bằng `docker compose config -q` và liệt kê đúng 7 service. Lệnh `docker compose up --build -d --wait --wait-timeout 180` dừng ở quyền kết nối Docker Engine trong Work trước khi build. Nhóm đã chạy Windows độc lập ở mục 2.
- C1/C2 đã chạy tại ranh giới Loan Service qua private API. Luồng Payment OTP, transactions, retry/reconciliation, C4/C5 và E2E Payment thuộc các phase sau.
- Với tài liệu cũ, hợp đồng tính mới theo SPEC v1.2. Dùng Equal Principal, rate tỷ lệ dạng chuỗi Decimal, prefix `/api/v1` và settlement snapshot có request identity. Không bê cách tính và route từ LoanPay cũ.

## Nghiệm thu Windows bằng một lệnh

Khởi động Docker Desktop ở chế độ Linux containers, mở PowerShell trong thư mục `f168` giải nén và chạy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase3.ps1
```

Script chạy độc lập bằng project/volume mới, cổng loopback tự chọn và env tạm. Script đọc secret trong môi trường chỉ cho project test, dùng fixture thay Gmail cho phần Loan, kiểm API nội bộ từ mạng Compose và dọn đúng project mới khi kết thúc. Kết quả đạt đầy đủ in `Groups: PASS=11 FAIL=0 SKIP=0 BLOCKED=0`. Có thể gửi bảng tổng kết Terminal thay cho các ảnh Swagger. Exit 1 là có nhóm FAIL, exit 2 là BLOCKED/SKIP.

## File chính và đề xuất Git

| Nhóm | File thêm hoặc sửa |
|---|---|
| Loan schema, config và Swagger | `services/loan_service/app/{models,schemas,database,config,dependencies,errors,main}.py` |
| API và nghiệp vụ mới | `services/loan_service/app/routers/{products,applications,loans,admin,internal}.py`, `app/services/{schedule,loan_service,user_client,settlement_service}.py`, `services/loan_service/seed.py` |
| Test mới | Loan `tests/{test_schedule,test_transactions,test_live,test_user_down_live}.py`, User `tests/phase3_fixture.py` chỉ làm dữ liệu test |
| Runner và runtime | `scripts/verify_phase3.ps1`, `scripts/verify.ps1`, `tests/test_gateway.py`, `docker-compose.yml`, `.env.example`, Loan `Dockerfile` |
| Tài liệu | `README.md`, `docs/{IMPLEMENTATION_PLAN,CODE_WALKTHROUGH,TEST_REPORT_PHASE2,TEST_REPORT_PHASE3}.md` |

Đề xuất branch `feature/phase3-loan-service` từ nhánh đã tích hợp Phase 2, commit `feat: implement F168 Phase 3 loan service`.
