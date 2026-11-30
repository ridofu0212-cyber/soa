# F168 · Báo cáo kiểm thử Phase 2

**Ngày:** 27/11/2026. **Trạng thái:** Nghiệm thu kỹ thuật **DONE** ngày 30/11/2026 theo kết quả nhóm cung cấp. Các kết quả sau do agent chạy trong Linux với Python 3.13.5, ba PostgreSQL 16.11 chạy độc lập, ba Uvicorn và Nginx 1.28.0. Test nghiệp vụ dùng FastAPI TestClient/HTTPX Sync trên PostgreSQL thật, thay riêng kết nối `smtplib.SMTP_SSL`. Gateway tests gửi HTTP thật qua Nginx. [Kết quả Windows của nhóm cho Phase 1](TEST_REPORT_PHASE1.md).

## Nghiệm thu Windows ngày 30/11/2026 do nhóm thực hiện

Windows Docker Desktop, PowerShell, `D:\Projects\F168\Phase 2\f168`, project `f168_p2test`. Các quan sát ở mục này do nhóm cung cấp. Lượt chạy Work 27/11 được giữ ở phần lịch sử.

| Hạng mục | Bằng chứng do nhóm cung cấp |
|---|---|
| Compose và regression | Build/start thành công, 7/7 Healthy. User 35/35, Loan 5/5, Payment 5/5, Gateway 32/32, tổng **77/77 PASS**. UI tại localhost:8080 và Swagger User chạy được. |
| Schema và Admin | Đủ `users`, `user_profiles`, `otp_codes`, `refresh_tokens` (dự phòng). Seed Admin chạy lặp an toàn, Admin mới login thành công. |
| Gmail và tài khoản | Register 201, trùng email 409, login trước verify 403. Nhóm đổi tài khoản gửi Gmail, tìm được OTP thật trong Spam và dùng để verify 200 với ACTIVE/verified. Login Customer 200 và cấp JWT Bearer. |
| Hồ sơ | GET thiếu JWT 401 `INVALID_TOKEN`, có JWT Customer 200. PATCH 200 ghi họ tên/điện thoại, GET đọc lại đúng, xóa điện thoại bằng null. JWT Admin nhận 403 `CUSTOMER_REQUIRED` ở Customer Profile. |
| Internal | Public verification trả 403 `INTERNAL_ROUTE_FORBIDDEN`. Gọi trực tiếp từ Docker, cả verification và verified-email trả 403 `INVALID_INTERNAL_TOKEN` với token thiếu/sai và 200 với token đúng. **6/6 PASS**. |
| Request tracing | GET /health/user 200, cùng ID `bc814caf-dcc3-4c76-a2f9-e3a6b53c01eb` ở response, Gateway log và User Service log. |
| Persistence | Sau `down` rồi `up -d --wait` giữ volume, cả ba `system_identifier` đều so sánh True, 7/7 Healthy. User DB còn 5 tài khoản. Customer Profile 200, UUID và updated_at giữ nguyên, full_name là Cus1, phone null. Bằng chứng dữ liệu nghiệp vụ áp dụng cho User. |
| Checklist rút gọn | Nhóm báo **18/18 PASS**. Resend/vô hiệu OTP cũ được kiểm qua automated tests. Chưa có bằng chứng nhóm chạy tay riêng ca đó. |

**Bảo mật và bàn giao còn lại.** Nhóm chưa xác nhận đã cập nhật GitHub hoặc thay mới các secret từng xuất hiện trong ảnh kiểm thử. Không lưu lại giá trị secret trong báo cáo.

## Kết quả đã chạy

| Kiểm tra | Lệnh trong môi trường tương ứng | Kết quả |
|---|---|---|
| User Service | Từ `services/user_service`: `python -m pytest -q -p no:cacheprovider tests` | **35/35 PASS** gồm 5 regression và 30 ca Phase 2. |
| Loan Service | Từ `services/loan_service`: cùng lệnh pytest | **5/5 PASS** |
| Payment Service | Từ `services/payment_service`: cùng lệnh pytest | **5/5 PASS** |
| Gateway | Từ root: `python -m pytest -q -p no:cacheprovider tests/test_gateway.py` với Nginx ở `127.0.0.1:8080` | **32/32 PASS**. Cập nhật hai kỳ vọng 404 của User và thêm bốn ca User, hai ca chặn internal. |
| **Tổng** | Bốn bộ trên | **77/77 PASS** |
| Dependencies và static build | `uv pip check` trên ba môi trường Python. Frontend `npm ci`, `npm run build` với Node 22.16.0/npm 10.9.2. | **PASS** · dependency tương thích, TypeScript/Vite build thành công và copy Swagger assets. |
| Compose config | `docker compose config -q`, `docker compose config --services` với biến cấu hình kiểm thử | **PASS** · Compose v2.39.4 nhận cấu hình và liệt kê bảy service. |
| Seed CLI, login qua Gateway, internal HTTP | `python seed.py` hai lần, login form qua Nginx, gọi internal trực tiếp và qua Nginx | **PASS** · tạo Admin rồi giữ nguyên ở lần hai. Admin nhận JWT qua Gateway. Token nội bộ đúng nhận HTTP 200 khi gọi trực tiếp và HTTP 403 qua Gateway. |
| UI, Swagger, regression vận hành | Chromium 1280px và 390px. Swagger Loan Execute và Swagger User Execute. Dừng/khởi động lại Loan DB, rồi Loan API. Tra log hai tiến trình. | **PASS** · trang có 3 trạng thái sẵn sàng. Loan health 200, User profile thiếu Bearer 401. Loan DB dừng trả `DATABASE_UNAVAILABLE` 503 và phục hồi 200, User/Payment vẫn 200. Dừng Loan API trả `SERVICE_UNAVAILABLE` 503 và phục hồi 200. Cùng request ID trong log Nginx và Loan. |

Khi chạy native, cấu hình Nginx kiểm thử dùng loopback cho upstream thay cho DNS Docker và dùng đường dẫn static/log cục bộ. Các location và quy tắc proxy/chặn internal vẫn chạy bằng Nginx. PostgreSQL test ở cluster riêng; dữ liệu kiểm thử được tạo bằng email/UUID của từng test.

## Đối chiếu nghiệp vụ với PostgreSQL

| Nhóm | Kỳ vọng và kết quả thực tế |
|---|---|
| Schema, register | Startup tạo đúng 4 bảng trong User DB, giữ Loan/Payment ở schema rỗng. Kiểm quyền role/status bằng CHECK, email và FK profile unique, TIMESTAMPTZ, OTP attempts CHECK. Register 201 với hash Argon2 của password/OTP, mã `012345` qua mock, TTL 5 phút. Email đã chuẩn hóa trùng → 409, email/password sai → 422. |
| Ghi và rollback | Lỗi giả lập sau flush, trước commit → 500, user chưa tồn tại và SMTP chưa gọi. Đăng ký lại cùng email thành công. Khi SMTP bắt đầu, session DB độc lập đã nhìn thấy challenge. |
| Verify, resend, quota | Attempts sau từng HTTP 400 lần lượt là 1, 2, 3, 4, 5 khi đọc từ session khác. Lần tiếp theo bị khóa ngay cả với mã đúng. OTP hết hạn bị chặn. Resend gần hơn 60 giây trả 429. Sau resend challenge cũ consumed, mã cũ bị từ chối, mã mới verify được. Verify lặp 409. Sau 5 challenge trong 15 phút, yêu cầu tiếp theo bị giới hạn kể cả các lần SMTP lỗi. |
| Concurrency | Hai request register đồng thời → 201/409, đúng một account/profile/challenge. Hai request resend sau cooldown → 201/429, chỉ một challenge mới. Hai request verify cùng mã → 200/409, đúng một lần verify thành công. |
| SMTP fail | Sai cấu hình hoặc SMTP lỗi trả 503 `EMAIL_DELIVERY_FAILED`; account/profile còn, challenge lỗi consumed. Thử resend khi SMTP trước còn chờ và xác nhận lỗi muộn của lần trước giữ OTP mới. Thử verify khi SMTP còn chờ, sau đó báo lỗi SMTP, xác nhận cờ verified vẫn true. Test kiểm tra chứng chỉ TLS/hostname qua context và xác nhận secrets không xuất hiện trong log/response được kiểm. |
| OAuth2, JWT, trạng thái | Login email đã normalize, đúng form URL-encoded và mật khẩu, chỉ ACTIVE/verified nhận token. Claims UUID, role, iat và exp cách 3.600 giây. Thiếu token, sai chữ ký/thuật toán, hết hạn, sai role/sub hoặc thiếu iat đều 401. Token của user vừa chuyển INACTIVE hoặc chưa verified nhận 403 ở profile. |
| Role, ownership, internal | Customer nhận 403 tại route test có `require_admin`. Admin bị chặn tại profile Customer. Đọc/sửa hồ sơ dựa trên JWT, gắn user_id/role/status vào body bị 422 và hồ sơ người khác giữ nguyên. Cả hai internal API chặn token thiếu/sai, trả đúng contract với token đúng. Gateway chặn riêng mọi đường internal. Hai API internal đọc trạng thái hiện tại từ User DB. |
| Seed và API docs | Seed chạy lặp giữ password hash và profile, email trùng Customer bị từ chối. OpenAPI User liệt kê đúng toàn bộ method/path và security scheme, không có refresh flow. Error envelope giữ cùng request ID với response header. |

## Trạng thái lịch sử của môi trường Work ngày 27/11/2026

| Mục | Trạng thái | Bằng chứng cần để chốt |
|---|---|---|
| Kết quả tự động | **77/77 PASS** | Không có ca FAIL còn mở trong lượt kiểm thử đã chạy. |
| Docker image build, 7 container healthy và bộ test Phase 2 trên Windows | **BLOCKED** | Lượt này lệnh `docker compose up --build -d --wait` dừng khi môi trường từ chối kết nối Docker Engine. Nhóm chạy từ ZIP bằng Docker Desktop. |
| Gmail thật · E2E-01 | **BLOCKED** | Chưa có Gmail App Password trong môi trường kiểm thử. Cần nhóm chứng minh register → nhận thư thật → verify → login qua Gateway. |
| Persistence riêng của User DB và Payment DB qua Compose | **CHƯA XÁC MINH** | Bằng chứng Phase 1 chỉ có Loan DB. Có thể đo riêng hai DB khi kiểm tra recreate trên Windows. |
| Chấp thuận chuyển Phase 3 | **CHỜ NHÓM** | Nhóm nghiệm thu Phase 2 trước khi bắt đầu Loan Service. |

## Checklist nghiệm thu Phase 2 trên Windows

Các bước dưới đây dành cho ZIP Phase 2. Bảng bằng chứng ở đầu báo cáo ghi những mục nhóm đã thực hiện.

- [ ] Giải nén ZIP vào thư mục riêng, mở PowerShell tại `f168`. Chạy `docker version` và `docker compose version`. Tạo hoặc dùng `.env` đúng với project test. Dùng project name `f168_p2test` trong cùng cửa sổ. Dừng stack khác đang giữ cổng 8080 trước khi chạy.
- [ ] Chạy `docker compose config -q`, `docker compose up --build -d --wait --wait-timeout 180` và `docker compose ps` theo [README](../README.md#chạy-lần-đầu-trên-windows). Kiểm 7/7 Healthy và chỉ Gateway publish ra localhost.
- [ ] Chạy `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify.ps1`. Kỳ vọng 35 User + 5 Loan + 5 Payment + 32 Gateway. Ghi kết quả từng bộ.
- [ ] Kiểm tra bốn bảng bằng `docker compose exec -T user-db psql -U f168_user -d f168_user -c '\dt'`. Điền Admin vào `.env`, recreate User Service nếu đã chạy và seed hai lần. Dùng form login Admin từ Swagger kiểm HTTP 200.
- [ ] B cấu hình Gmail App Password theo [README](../README.md#cấu-hình-gmail-và-admin). Đăng ký Customer bằng email đang truy cập được, xác nhận đã nhận thư thật. Trước verify thử login để nhận 403. Verify bằng mã 6 chữ số, rồi login nhận HTTP 200. Ghi thời gian, HTTP status và kết quả nhận thư. Ẩn địa chỉ email, OTP, token và credential khi chia sẻ bằng chứng.
- [ ] A dùng Authorize trong Swagger cho Customer. Thử GET/PATCH profile, xóa số điện thoại bằng JSON null, thử HTTP 401 khi bỏ Bearer. Từ Swagger, thử resend cho account khác sau 60 giây để kiểm OTP cũ bị từ chối và OTP mới xác minh được. Thử hai request resend đồng thời qua bộ test tự động.
- [ ] Xác nhận `X-Request-ID` giống nhau trong response, log Gateway và User Service. Thay đường dẫn Loan trong [lệnh tra log](../README.md#kiểm-thử-tra-log-và-restart) bằng `/health/user` và đổi `loan-service` thành `user-service`.
- [ ] Từ host gọi internal của User với UUID Customer, kỳ vọng 403 `INTERNAL_ROUTE_FORBIDDEN`. Gọi riêng từ container cùng mạng để kiểm token thiếu/sai/đúng theo ví dụ bên dưới.
- [ ] Thực hiện `docker compose down` rồi `docker compose up -d --wait` trong cùng project test. Kiểm 7/7 Healthy và login lại Customer đã verify. Có thể kiểm `system_identifier` của cả ba DB bằng cách lặp lệnh trong README, đổi cả tên container và DB/user (`user-db` + `f168_user`, `loan-db` + `f168_loan`, `payment-db` + `f168_payment`).
- [x] Nhóm báo kết quả thực tế cho checklist rút gọn và xác nhận chốt kỹ thuật Phase 2 ngày 30/11/2026.

Ví dụ kiểm hai internal API. Dán UUID Customer từ response register vào `$userId`. Token đúng được đọc bên trong container.

```powershell
$userId = '<CUSTOMER_UUID>'
curl.exe -i "http://localhost:8080/api/v1/internal/users/$userId/verification"
@'
import os, sys
import httpx

base = f"http://user-service:8000/api/v1/internal/users/{sys.argv[1]}"
modes = [
    ("missing", {}),
    ("wrong", {"X-Internal-Token": "test-invalid-token"}),
    ("correct", {"X-Internal-Token": os.environ["INTERNAL_TOKEN"]}),
]
with httpx.Client(trust_env=False, timeout=5) as client:
    for route in ("verification", "verified-email"):
        for label, headers in modes:
            reply = client.get(f"{base}/{route}", headers=headers)
            body = reply.json()
            code = body.get("error", {}).get("code", "OK")
            print(route, label, reply.status_code, code)
'@ | docker compose exec -T user-service python - "$userId"
```

Với Customer ACTIVE đã verify, mỗi route phải lần lượt trả 403, 403 và 200. Lệnh trên chỉ in trạng thái và mã lỗi.

## File tạo mới và chỉnh sửa

| Trạng thái | File | Lý do |
|---|---|---|
| Mới | `services/user_service/app/security.py` | Argon2, ký/xác minh JWT, lỗi xác thực. |
| Mới | `services/user_service/app/routers/auth.py`, `users.py`, `internal.py` | Ba nhóm route theo hợp đồng HTTP, schema lỗi và Swagger. |
| Mới | `services/user_service/app/services/auth_service.py`, `otp_service.py`, `mailer.py` | Tách account/profile, transaction và khóa OTP, kết nối Gmail SSL. |
| Mới | `services/user_service/seed.py` | Seed Admin ACTIVE/verified cùng profile, idempotent theo email. |
| Mới | `services/user_service/tests/test_phase2.py` | Test schema, nghiệp vụ, concurrent requests, SMTP lỗi, quyền và seed. |
| Mới | `docs/TEST_REPORT_PHASE2.md` | Kết quả, vấn đề còn mở, checklist Windows và danh sách file. |
| Sửa | `services/user_service/app/models.py`, `schemas.py`, `database.py` | Bốn ORM models, DTO/validation và mô tả startup schema. |
| Sửa | `services/user_service/app/main.py`, `config.py`, `dependencies.py`, `errors.py` | Nối router, kiểm tra secret, dependency phân quyền, mã lỗi và request ID. |
| Sửa | `services/user_service/requirements.txt` | Khai báo IDNA là dependency trực tiếp, giữ pin 3.20 đã có. |
| Sửa | `services/user_service/Dockerfile`, `docker-compose.yml`, `.env.example` | Đóng gói seed, truyền env JWT/internal/SMTP/Admin, hướng dẫn placeholder. |
| Sửa | `tests/test_gateway.py` | Thay 404 của User bằng hợp đồng mới, kiểm toàn bộ User OpenAPI và chặn internal. |
| Sửa | `README.md`, `docs/TEST_REPORT_PHASE1.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/CODE_WALKTHROUGH.md` | Hướng dẫn, minh chứng nghiệm thu Windows của nhóm, tiến độ và lộ trình học A/B. |

`PROJECT_SPEC.md` trong source được đối chiếu từng byte với v1.2 được cung cấp. Mọi pin dependency Foundation tiếp tục được sử dụng.
