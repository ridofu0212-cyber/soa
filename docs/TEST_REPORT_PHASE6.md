# F168 · Phase 6 — Testing & Hardening

Ngày 07/12/2026. Baseline **F168_Phase5_2_Windows_Baseline(1).zip** do nhóm cung cấp, SHA-256 `93c7b5e0865cb2f13254e7578b2132b851740957720ab74995311551ed91c6dd`. CRC hợp lệ, 164 file. So với ZIP Work Phase 5.2, chỉ `scripts/acceptance.ps1` khác. Bản nghiệm thu Windows thêm probe recovery Gateway và được giữ nguyên byte. SPEC v1.2.2 giữ nguyên. [Bằng chứng Phase 5.2](TEST_REPORT_PHASE5_2.md).

## Lượt Work đã thực hiện

| Hạng mục | Thực hiện | Expected → actual |
|---|---|---|
| Phần mềm và DB | Linux native, Python 3.13.5, Uvicorn, HTTPX, 3 cụm PostgreSQL 16.11 mới, Nginx 1.28.0 | DB riêng **4/5/3 bảng**. Seed Admin, gói và demo chạy lặp giữ dữ liệu. |
| Pytest hồi quy | Dùng `python -m pytest -q -p no:cacheprovider` theo targets của runner, variables/fixture riêng, chạy từ source giải nén của baseline | **209/209 PASS**, 0 FAILED/SKIP. User 72 (35+26+11), Loan 56 (26+7+1+22), Payment 34 (28+2+4), Gateway/Frontend 47 (34+9+4). |
| Node và build | Node 22.16.0, `npm ci --prefer-offline --no-audit --no-fund`, lần cài sạch xác nhận bằng `npm ci --offline --no-audit --no-fund`, `npm run test:formats`, `npm run build` | **4/4 PASS**, TypeScript/Vite và copy Swagger local thành công. Cache npm lần đầu chưa có; cài theo lockfile thành công rồi chạy lại từ cache. |
| Chromium | `tests/browser_phase5.py`, Chromium 158.0.8127.88 desktop / 390 px; real REST/Gateway/DB, SMTP capture test-only | **PASS** Guest, Register/Login, Customer, Admin, assets, profile null/F5, APPROVED/REJECTED, Payment retry/reload, Swagger. |
| Recovery/observability | Dừng User/Loan API; dừng Loan DB; HTTP/trace qua Nginx, đối chiếu DB trước/sau | API trở lại 200 sau 503; Loan DB xuống thì User/Payment giữ HTTP 200. Request ID 3 điểm `ee6c7b56-c0dd-49c5-b667-773ce348640b`, 4 điểm `a9a8e589-2f19-4d0c-841c-0fea651bc8cb`; cả hai là ID test. |
| OpenAPI và DB catalog | GET ba `/openapi/{service}.json` qua Gateway; lấy catalog từ PostgreSQL mới | Ba tài liệu OpenAPI 3 export được; loại cột, khóa, default SQL, index khớp DB. [API](API_REFERENCE.md) · [Data Dictionary](DATA_DICTIONARY.md). |
| Compose và Windows runner | Compose 2.39.4 `config -q` base, từng override và gộp; parser 10 script trên PowerShell 7.5.2 | PASS cấu hình, đủ 7 service. `up --build -d --wait` bị từ chối Docker socket; runner thực trả exit 2 khi thiếu Docker CLI. Diễn tập logic PowerShell với CLI/health mô phỏng đạt exit 0 khi 503 chuyển 200, exit 1 khi 15 probe không đạt, chỉ cleanup project thử. Các lượt mô phỏng không tính là kết quả Docker. |
| Gmail thật cuối, Windows Docker cuối | SMTP capture trong Work, volume test/native cô lập | **BLOCKED trong Work**. Windows Docker Desktop, PowerShell 5.1, Gmail thật cả hai mục đích từ ZIP cuối, checklist UI và diễn tập thành viên khác **PENDING tại nhóm**. |

SMTP capture thay adapter gửi thư của tiến trình thử. Request, OTP logic, session, transaction DB và giao dịch liên service vẫn chạy thật. `tests/smoke.py` chạy cả send/verify qua stdin với capture, rồi kiểm replay và SQL audit. Điều đó không xác nhận Gmail thực. [Ma trận E2E, quyền, tiền, Profile và migration](TEST_COVERAGE_MATRIX.md).

## Bằng chứng C1–C5 đã kiểm

Dưới đây là DB và HTTP **được assertion trong test đã PASS**, trích các giá trị đã đối chiếu. Các test dùng fixture 12.000.000 ₫, 3 kỳ, 12% và ngày đến hạn thử. Kỳ đầu 4.120.000 ₫ gồm gốc 4 triệu + lãi 120.000 ₫. Seed demo trình diễn thường dùng **12 kỳ**, một bộ dữ liệu khác.

| Ca | Trước | HTTP quan sát qua bài test | Sau và assertion DB |
|---|---|---|---|
| C1 · Hai operation, một kỳ | Gốc 12 triệu, kỳ chưa PAID; hai operation và transaction ID riêng | Settle trực tiếp Loan, **201 + 409 INSTALLMENT_ALREADY_PAID** | Kỳ PAID, gốc 8 triệu, 1 operation đúng kỳ. Replay 200 trả đúng snapshot 8 triệu kể cả sau C2; đổi semantic payload trả 409. |
| C2 · Hai kỳ, cùng loan | Gốc 8 triệu sau C1; hai kỳ còn lại, mỗi gốc 4 triệu | Hai settle **201 + 201**, dư gốc trả về 4 triệu và 0 | Cả hai kỳ PAID, gốc 0, loan CLOSED. Tổng 3 operation và tổng gốc trả 12 triệu tính cả C1. |
| C3 · Hai đơn cùng người | Chưa có khoản ACTIVE; thử cả precheck song song cùng bằng 0 | Hai POST 201, 1 APPROVED + 1 REJECTED/ACTIVE_LOAN_LIMIT | 2 đơn, 1 loan ACTIVE, 3 kỳ. Test rollback cố ý sau flush xác nhận không để hàng dở dang. |
| C4 · Tranh key/vé | Một vé hợp lệ đã verify; gốc 12 triệu; một kỳ đến hạn | Cùng key/vé **201 + 200**, cùng giao dịch. Khác key cùng vé **201 + 409**. Cùng key khác payload **409 IDEMPOTENCY_KEY_CONFLICT** | Mỗi fixture có 1 giao dịch SUCCESS, 1 operation trên kỳ, gốc 8 triệu, hai cột vé null sau dùng. Attempt liên tiếp từ 1, có SUCCESS; số attempt có thể phụ thuộc lịch chạy song song. |
| C5 · Mất response sau Loan commit | Gốc 12 triệu; một giao dịch/operation mới | Loan đã trả 201 rồi 200 nhưng cả hai phản hồi bị bỏ phía HTTP client test; Payment 201 REQUIRES_RECONCILIATION. CLI rồi HTTP replay 200 cùng operation | Gốc chỉ giảm còn 8 triệu ngay khi commit Loan, sau reconcile không giảm thêm. 1 giao dịch SUCCESS, 1 snapshot đúng identity, attempts chính xác UNKNOWN/UNKNOWN/SUCCESS. Test độc lập kiểm response UNKNOWN muộn không ghi đè SUCCESS. |

## Audit hardening

- **Identity và ownership.** User ký HS256 với `sub/role/iat/exp`, hạn 3.600 s, pwdlib Argon2. Ba dependency xác thực kiểm chữ ký, thời hạn/role; User tải trạng thái tài khoản từ DB. Loan xác minh qua User trước nộp đơn. Payment kiểm verified email ở xin/verify OTP và khi reserve giao dịch mới. History/reads dùng JWT subject và role. Replay đi theo giao dịch cũ đã xác thực và đúng fingerprint.
- **OTP và retry.** Hash OTP ở DB, TTL 5 phút, tối đa 5 lần sai, chờ 60 giây, 5 lần gửi/15 phút. Payment dùng quota chung theo Customer; ticket 5 phút gắn owner/kỳ, khóa và xóa khi reserve. Xử lý SMTP lỗi và resend được thử kể cả lỗi muộn. Payment ghi attempts, giữ terminal khi có phản hồi muộn. Điều kiện trạng thái và thời gian có test.
- **Ranh giới và lỗi.** `compare_digest` cho token internal tại User/Loan, Gateway chặn endpoint internal, có test token thiếu/sai và Gateway chặn cả khi có token. Secrets đến từ env. Envelope lỗi nhất quán và có request ID. Foundation tests kiểm không echo dữ liệu thử. Responses history không có hash/vé/key. Browser sessionStorage giữ bearer và marker retry không chứa vé/OTP; hồ sơ không lưu trong storage.
- **Integrity.** Partial unique index ACTIVE, loan rồi kỳ dưới row lock, thi hành PG transaction. Tính Equal Principal bằng Decimal, VND nguyên và ngày Việt Nam; kỳ hạn 3/6/12, legacy giữ snapshot. User startup có advisory lock, kiểm catalog và rollback DDL; 11 test upgrade. Tách backup/demo khỏi project test.
- **Giới hạn.** Audit theo SPEC cho MVP học thuật. Luồng payment chỉ mô phỏng. Bằng chứng chưa bao gồm đánh giá vận hành production, restore volume thật của nhóm hoặc SMTP Gmail thật từ ZIP cuối.

## Phát hiện, thay đổi và các gate

| Hạng mục | Xử lý / trạng thái |
|---|---|
| Gateway lúc dependency vừa Healthy | Lỗi Windows đã tái hiện và được nhóm khắc phục **trước** Phase 6. Giữ nguyên runner poll 15×, timeout 3 s/lượt, nghỉ 1 s giữa lượt và FAIL nếu chưa 200. DNS cache chỉ là giả thuyết. |
| Source và test | 209 ca hiện có đủ để kiểm các nhánh mục tiêu và không phát hiện lỗi nghiệp vụ mới trong lượt đã chạy. Giữ byte source, scripts, tests, Compose, lockfiles và SPEC. Thay đổi ở tài liệu, sơ đồ và OpenAPI export. |
| Windows/Gmail lịch sử | Các lượt Windows và Gmail của từng phase là kết quả do nhóm cung cấp. Phase 5.2: 209/24, 7 Healthy, backup 3 DB và nâng schema bảo toàn dữ liệu. Gmail User thật ở Phase 2 và Payment ở Phase 4; Phase 5 Gmail 7/7 do nhóm báo. Tại thời điểm Work bàn giao chưa có kết quả Gmail riêng Phase 5.2 hoặc final; xem cập nhật Windows ngày 08/12/2026 bên dưới. |
| Gate Phase 6 | PASS ngày 08/12/2026 theo nhóm: Windows final 209/24, Gmail Payment 7/7, Gmail Register thật và UI 18/18. [Lệnh và checklist](HUONG_DAN_NGHIEM_THU_FINAL.md). |
| Gate Phase 7 | Tài liệu và demo script đã chuẩn bị; thành viên khác chạy ZIP sạch, demo C1/C2, ráp báo cáo/slide theo mẫu GV và xác nhận sau diễn tập. [Bàn giao](FINAL_HANDOVER.md). |

## Cập nhật nghiệm thu nhóm — 08/12/2026

Windows Docker Desktop Linux Engine, Compose 5.7.1: 209/209 Pytest, 24/24 nhóm, FAIL=0 SKIP=0 BLOCKED=0; Gmail Payment 7/7, FAIL=0 SKIP=0 BLOCKED=0; demo 7/7 Healthy; Gmail Register và UI 18/18 theo xác nhận của nhóm. Phase 6 PASS. Các giới hạn của lượt Work ở trên vẫn là lịch sử đúng. [Biên bản nghiệm thu Windows Final](FINAL_ACCEPTANCE_RECORD.md). Thành viên còn lại chạy sạch và diễn tập Phase 7 chưa xác nhận.
