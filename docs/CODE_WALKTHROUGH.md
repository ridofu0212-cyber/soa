# F168 · Đọc source Foundation, User, Loan và Payment

Bắt đầu bằng một câu hỏi: **khi trang trạng thái báo Loan Service “Sẵn sàng”, ai đã kiểm tra điều đó?** Mở `/he-thong`, nhấn **Kiểm tra lại**, rồi lần lượt đọc các file bên dưới. Toàn bộ đường đi này đã có trong Phase 1.

## 1. Phần chung — từ trình duyệt đến PostgreSQL

```mermaid
flowchart TD
    B["Trình duyệt"] --> G["Nginx · localhost:8080"]
    G --> A["React build và Swagger assets"]
    G --> U["User · FastAPI"]
    G --> L["Loan · FastAPI"]
    G --> P["Payment · FastAPI"]
    U --> UD[("f168_user")]
    L --> LD[("f168_loan")]
    P --> PD[("f168_payment")]
```

Ba mũi tên xuống DB là ba kết nối riêng. Trong Compose, mỗi DB nằm trên một mạng storage riêng với service sở hữu nó. Ba backend và Gateway cùng tham gia mạng service. PostgreSQL chỉ lắng nghe bên trong cụm. Loan xác minh account qua REST tới User; Payment đọc email từ User và gọi Loan để validate/settle. Các lời gọi này chạy đồng bộ qua HTTP nội bộ.

| Thứ tự đọc | File và điểm dừng | Theo dõi điều gì? |
|---|---|---|
| 1 | [Health.tsx](../frontend/src/Health.tsx), `ServiceRow` và `check` | Với dòng Loan, biến `service.id` bằng `loan`. Browser gọi GET `/health/loan`. Mỗi dòng có state riêng. |
| 2 | [nginx.conf](../infra/nginx.conf), `location = /health/loan` | `proxy_pass` chọn upstream `loan_api`. Trong mạng Compose, địa chỉ đích là `loan-service:8000`. Gateway chuyển tiếp request ID. |
| 3 | [main.py](../services/loan_service/app/main.py), `health` | FastAPI ghép endpoint với dependency `get_db`; tham số `db` là một SQLAlchemy Session của Loan. |
| 4 | [dependencies.py](../services/loan_service/app/dependencies.py), `get_db` | `with SessionLocal() as session` tạo session riêng. `yield` trao nó cho endpoint. Khi request xong, thoát khối with và trả kết nối về pool. |
| 5 | [database.py](../services/loan_service/app/database.py), [config.py](../services/loan_service/app/config.py) | `engine` nhận URL được tạo từ host, port, user, password và DB name của Loan. Password lấy từ env, URL.create xử lý phần mã hóa. |
| 6 | Quay lại `health` và [schemas.py](../services/loan_service/app/schemas.py) | Query `SELECT 1` nhận giá trị 1 từ DB. Hàm trả `HealthResponse(service="loan", status="ok", database="ok")`. Browser kiểm tra cả ba trường rồi đổi state sang ready. |

**DB trước và sau.** `SELECT 1` trả một giá trị. Số hàng trong cả ba DB giữ nguyên sau health check. Vì vậy health không có bước commit nghiệp vụ. Khi truy vấn ném `SQLAlchemyError`, hàm rollback session lỗi và trả 503. Browser vẫn có thể báo User và Payment sẵn sàng.

**Khi app vừa khởi động.** FastAPI vào `lifespan` → `initialize_database` mở kết nối, chạy `SELECT 1` và `Base.metadata.create_all`. Khối `engine.begin()` tự kết thúc transaction khi thành công hoặc rollback khi lỗi. Metadata của User có 4 bảng, Loan có 5 và Payment có 3. Nếu kết nối đầu tiên thất bại, startup thất bại. Đây là lý do Compose đợi `pg_isready` của DB trước, rồi dùng health HTTP để kiểm tra cả quyền đăng nhập DB của app. Ngay cả sau startup, health vẫn truy vấn lại DB ở từng lượt.

**Truy vết lỗi.** Trong [errors.py](../services/loan_service/app/errors.py), `trace_request` nhận hoặc tạo mã request, đo thời gian, ghi service/method/status và gắn ID vào response. Dùng `docker compose -p <project> logs gateway loan-service | Select-String <request-id>` từ thư mục stack để tìm cùng ID tại hai nơi. Lỗi trả `error.code/message/details/request_id`. Log tránh body, query string thô và giá trị exception. Đường dẫn internal public bị Gateway chặn trước FastAPI, vì vậy response 403 chỉ có ID của Gateway và không có header `X-Service-Name`.

**Thử đọc hai kết quả gần giống nhau.** Gọi `GET /api/v1/loans` khi thiếu JWT nhận 401 `INVALID_TOKEN` cùng header `X-Service-Name: loan`. Gọi `/api/v1/missing` nhận 404 ngay từ Nginx, mã `ROUTE_NOT_FOUND`. Hai mã cho biết request đã đến Loan hay dừng ở Gateway.

**Liên hệ Unit.** Unit 19 minh họa hai service độc lập gọi REST; nhóm có thể chỉ ra process, URL và chủ DB tương ứng trong F168. Unit 21 nằm ngay trong Compose, Dockerfile và cách phân giải service name. Unit 18 nằm ở form login, JWT và dependency role của User. Unit 20 nằm ở Gmail SMTP và cách xử lý khi gửi OTP lỗi. [Đường dẫn bài giảng](IMPLEMENTATION_PLAN.md#đối-chiếu-bài-giảng).

## 2. Lộ trình A — Loan, JWT, Login và Profile

**Đọc được ngay.** Mở [test_foundation.py của Loan](../services/loan_service/tests/test_foundation.py). `test_database_identity_and_version` hỏi PostgreSQL tên DB hiện tại, đối chiếu `f168_loan` và kiểm tra phiên bản 16. `test_health_uses_real_postgres` đi qua lifecycle và session thật. So sánh `SERVICE_NAME` trong Loan với [config của User](../services/user_service/app/config.py). Dù hai service dùng cùng kiểu code, chúng có process, metadata, mật khẩu DB và vòng đời độc lập.

**Bài thực hành.** Trước khi dừng Loan DB, đo `/health/loan`. Trên project kiểm thử có thể dừng `loan-db`, đo lại Loan và User rồi khởi động lại DB; tránh chạy khi demo đang xử lý giao dịch. Điểm cần giải thích khi vấn đáp: Nginx còn sống, Loan vẫn nhận HTTP nhưng truy vấn DB lỗi. Vì vậy response 503 này từ Loan có mã `DATABASE_UNAVAILABLE`. Nếu dừng hẳn Loan API, Nginx tự trả `SERVICE_UNAVAILABLE`.

**Các mốc đọc source theo SPEC.**

| Mốc | Luồng A phụ trách | Ví dụ để kiểm tra hiểu đúng |
|---|---|---|
| Phase 2 | Form login → kiểm tra hash → account ACTIVE/verified → JWT HS256 → dependency role/profile. Bàn giao contract với B. | Đăng ký xong mà email chưa verify: account chưa đủ điều kiện login. |
| Phase 3 | Models/schemas Loan → schedule dùng chung cho preview và tạo loan → approval, snapshot → flush IDs → commit cả bộ hoặc rollback → router/HTTPX xác minh User. | 12 triệu / 12 tháng, rate “0.12”: gốc kỳ đầu 1 triệu, lãi 120.000, tổng 1.120.000. Cuối kỳ đầu còn 11 triệu. |
| Phase 3–4 | Settlement khóa loan rồi kỳ → kiểm tra operation và owner → đánh dấu PAID → giảm riêng gốc → lưu snapshot → commit. | Cùng operation được replay theo snapshot. Operation mới gặp kỳ đã trả phải conflict, dư nợ không giảm thêm. |
| Phase 5–7 | UI gói/preview/đơn/My Loans/Admin, các test rate/date/rollback, C1/C2/C3, phần diagram và demo Loan. | Giải thích vì sao hai kỳ khác nhau vẫn cần khóa chung trên hàng loan. |

## 3. Lộ trình B — Payment, Register, OTP và SMTP

**Đọc được ngay.** Mở [main.py của Payment](../services/payment_service/app/main.py) và [test_gateway.py](../tests/test_gateway.py). Tìm `test_reserved_resource_reaches_owner`. Request `/api/v1/payment-transactions` đã đến đúng process; test kiểm tra header `X-Service-Name: payment` và ID người gọi truyền vào. Mở [test_foundation.py của Payment](../services/payment_service/tests/test_foundation.py), xem cách test 422/500 bằng app chỉ dùng cho test. Lỗi trả về và log đều không lộ chuỗi đầu vào thử nghiệm.

**Bài thực hành.** Gọi `/health/payment` rồi gọi `/api/v1/internal/installments/example` qua cổng 8080. So sánh nơi tạo response, mã lỗi và request ID. Payment dùng hostname Loan trong mạng Compose và `X-Internal-Token`; frontend luôn dùng Gateway.

**Các mốc đọc source theo SPEC.**

| Mốc | Luồng B phụ trách | Điểm kiểm tra khi vấn đáp |
|---|---|---|
| Phase 2 | Register + profile → khóa user, kiểm tra giới hạn → tạo challenge → commit → Gmail SMTP → verify/resend. | Nếu gửi lỗi thì vô hiệu đúng challenge bằng transaction mới. Nếu nhập sai, attempts phải được commit. |
| Phase 4 | Kiểm tra account/kỳ qua User/Loan → khóa advisory theo user → OTP thanh toán → verify dưới row lock và cấp authorization 5 phút. | Giới hạn resend tính chung các kỳ của user; đổi kỳ không làm quota bắt đầu lại. |
| Phase 4 | Tìm giao dịch cũ bằng key/fingerprint → với giao dịch mới khóa vé, xóa hai cột authorization và tạo PENDING trong cùng commit → cấp attempt → gọi Loan với operation_id. | Retry cùng key/payload tìm được giao dịch dù vé đã dùng. Cùng key mà đổi vé gây 409. |
| Phase 4–7 | Retry, reconcile, history → UI thanh toán/lịch sử/Admin → test C4/C5 và demo. | Loan có thể đã commit trước khi Payment timeout. Giữ operation_id, đối soát lại rồi mới kết luận trạng thái. |

### Cả hai ghép luồng thanh toán ở Phase 4

User xác minh danh tính và email bằng OTP/JWT. Payment quản lý vé, giao dịch và lượt gọi. Loan là nơi duy nhất thay đổi kỳ và dư nợ. Trong ví dụ kỳ đầu 1.120.000 đồng, Payment lưu số tiền thanh toán 1.120.000, còn Loan giảm 1.000.000 đồng gốc. Hai DB commit độc lập, nên Payment phải giữ căn cứ để retry đúng operation.

| Case | A quan sát tại Loan | B quan sát tại Payment/User |
|---|---|---|
| C1 · hai operation khác nhau, cùng kỳ | Một PAID; operation khác conflict; gốc giảm một lần | B cùng A gọi trực tiếp internal API trong môi trường test để tranh chấp thực sự đến Loan |
| C2 · hai kỳ đến hạn cùng loan | Cả hai PAID; dư nợ giảm tổng hai phần gốc | Đối chiếu hai kết quả độc lập |
| C3 · hai đơn đồng thời | Một ACTIVE, đơn còn lại REJECTED; không orphan | Kiểm tra account của cùng user và kết quả API |
| C4 · hai request cùng key/vé | Cùng operation không trừ hai lần | Một giao dịch logic, một lần consume vé, kiểm tra fingerprint |
| C5 · mất phản hồi sau Loan commit | Replay trả snapshot cũ | PENDING hoặc REQUIRES_RECONCILIATION → reconcile cùng operation → SUCCESS |

Xem số liệu và môi trường cho từng ca tại [báo cáo Phase 3](TEST_REPORT_PHASE3.md) và [báo cáo Phase 4](TEST_REPORT_PHASE4.md).

## 4. Phase 2 · Thành viên A đọc JWT, Login và Profile

Đường dẫn bên dưới tính từ [`services/user_service`](../services/user_service/).

| Thứ tự | Mở file và hàm | Lần theo dữ liệu |
|---|---|---|
| 1 | [`app/routers/auth.py`](../services/user_service/app/routers/auth.py) · `login` | `OAuth2PasswordRequestForm` tách `form.username` và `form.password` từ body URL-encoded. Gọi `auth_service.login` rồi trả JWT với `Cache-Control: no-store`. |
| 2 | [`app/services/auth_service.py`](../services/user_service/app/services/auth_service.py) · `login`, `require_active_verified` | Ví dụ nhập `" A@Example.com "`: chuẩn hóa thành `a@example.com`, tìm hàng `users`, rồi gọi `password_hash.verify(password, stored_hash)`. Nếu email vắng mặt, vẫn đối chiếu với hash giả để giảm khác biệt thời gian. Sai thông tin trả 401. Mật khẩu đúng nhưng account thiếu xác minh hoặc INACTIVE trả 403. |
| 3 | [`app/security.py`](../services/user_service/app/security.py) · `create_access_token`, `decode_access_token` | `sub` lấy UUID trong DB. `role` lấy từ hàng vừa tìm. Ví dụ `iat=1000` thì `exp=4600`. User ký HS256 bằng `JWT_SECRET_KEY`. Khi nhận lại token, decode kiểm chữ ký, thuật toán, UUID, role và thời hạn. Các giá trị đủ để diễn giải token trên giấy, không cần in JWT thật. |
| 4 | [`app/dependencies.py`](../services/user_service/app/dependencies.py) · `get_current_user`, `require_admin`, `require_customer` | Tách Bearer khỏi header, xác minh JWT, đọc lại user bằng `sub`, so role hiện tại với claim và kiểm ACTIVE/verified. Đổi account thành INACTIVE sau lúc login thì token cũ đi đến đây vẫn nhận 403. `require_admin` và `require_customer` lấy kết quả đã kiểm để xét quyền. |
| 5 | [`app/routers/users.py`](../services/user_service/app/routers/users.py) và `auth_service.py` · `get_profile`, `update_profile` | ID duy nhất đi vào câu SQL là `user.id` từ dependency. PATCH với `{"phone":"0901234567"}` chỉ sửa phone. PATCH `{"phone":null}` xóa phone. `model_fields_set` phân biệt trường vắng mặt với trường gửi null. Sau `flush`, tạo response có `updated_at`, rồi commit. |

**Tự trace khi vấn đáp.** Customer A gửi kèm `user_id` của B trong PATCH → schema từ chối 422 vì payload chỉ nhận các trường profile cho phép. Nếu A gửi các trường hợp lệ, query luôn dùng ID từ JWT của A. Mở `test_profile_ownership_patch_and_forbidden_fields` để xem hồ sơ B giữ nguyên qua từng bước.

**Admin seed.** [`seed.py`](../services/user_service/seed.py) lấy email/mật khẩu từ env và gọi `seed_admin`. PostgreSQL xử lý trùng địa chỉ bằng `ON CONFLICT DO NOTHING`. Lần đầu script ghi hàng ADMIN/ACTIVE/verified và profile trong cùng transaction. Lần sau tìm lại Admin hiện có và kết thúc mà không đổi password hash. `test_seed_idempotent_and_admin_dependency` kiểm tra password cũ vẫn login được và Customer nhận 403 ở một route dành riêng cho test gắn `require_admin`.

## 5. Phase 2 · Thành viên B đọc Register, OTP và SMTP

| Thứ tự | Mở file và hàm | Lần theo dữ liệu |
|---|---|---|
| 1 | [`app/schemas.py`](../services/user_service/app/schemas.py) · `normalize_email`, `RegisterRequest` | Strip/lowercase rồi kiểm cú pháp email. Full name được trim, mật khẩu tối thiểu tám ký tự. `SecretStr` che giá trị khi đối tượng được biểu diễn dưới dạng text. Khi hash thì service lấy chuỗi thực bằng `get_secret_value()`. |
| 2 | [`app/services/auth_service.py`](../services/user_service/app/services/auth_service.py) · `register` | Tạo user CUSTOMER/ACTIVE, `email_verified` mặc định false và password dạng hash Argon2. `flush()` gửi INSERT, nhận UUID để làm FK profile. PostgreSQL báo đúng unique constraint của email thì rollback và trả 409. Register thành công ghi user, profile và challenge trong một transaction. |
| 3 | [`app/services/otp_service.py`](../services/user_service/app/services/otp_service.py) · `get_user_for_otp`, `create_email_challenge`, `resend_verification` | Khóa hàng `users` bằng `FOR UPDATE`, rồi đếm challenge cùng user/purpose trong 15 phút, gồm cả hàng consumed và gửi lỗi. Kiểm tra khoảng cách 60 giây. Khóa challenge cũ chưa consumed rồi đánh dấu consumed. Sinh số bằng `secrets.randbelow` và format sáu chữ số, ví dụ 12345 → `"012345"`. DB chỉ có hash và thời hạn năm phút. |
| 4 | `otp_service.py` · `commit_and_send_email`, [`app/services/mailer.py`](../services/user_service/app/services/mailer.py) · `send_verification_otp` | Sao chép ID challenge và DTO kết quả trước `commit`. Commit giải phóng row lock trước khi Gmail xử lý. Mailer tạo TLS context xác minh chứng chỉ, kết nối SSL 465, login bằng App Password, gửi mã trong nội dung mail. Response API chỉ chứa email, user ID, purpose, thời hạn. |
| 5 | `otp_service.py` · `verify_email` | Khóa user rồi khóa challenge mới nhất. Kiểm tra consumed, thời hạn và attempts. Nhập sai thì tăng attempts và commit ngay trước HTTP 400. Nhập đúng thì cùng lúc cập nhật `consumed=true` và `email_verified=true`, commit rồi trả HTTP 200. Verify lần hai trả 409. |

**Ví dụ hai request resend đến cùng lúc.** Ban đầu có một challenge tạo cách đây 70 giây. Request thứ nhất lấy được khóa user, đọc `count=1`, tạo challenge thứ hai và commit. Request thứ hai chờ khóa, sau đó đọc `count=2` và khoảng cách gần 0 giây, nhận 429 `OTP_RESEND_TOO_SOON`. Số hàng cuối cùng là hai, chỉ challenge mới nhất còn dùng được. Mở `test_concurrent_resend_creates_only_one_new_challenge` để xem cả HTTP response lẫn PostgreSQL.

**Ví dụ lỗi SMTP đến muộn.** Request đầu đã commit challenge A, rồi chờ SMTP. Nếu một request resend sau đổi sang challenge B trong lúc đó, nhánh lỗi của A chỉ khóa đúng `challenge_id` A và giữ B dùng được. Nếu verify A đã commit trước nhánh lỗi, A đã consumed và account vẫn verified. Mở hai ca `test_late_smtp_failure_*`. Với lỗi xảy ra trước commit, đóng session hủy transaction hiện tại, nên chưa có account/profile/challenge nào tồn tại để mailer gửi.

**Ví dụ sai attempts.** Nếu `attempts=4`, nhập sai → `attempts=5` → commit → HTTP 400 `INVALID_OTP`. Sau đó có nhập đúng cũng nhận HTTP 400 `OTP_ATTEMPTS_EXCEEDED`. `test_wrong_otp_persists_attempts_and_locks_out` mở session mới sau từng lần sai để đọc giá trị thực trong DB.

## 6. Phase 2 · Hợp đồng HTTP và dữ liệu để A/B cùng review

Dùng prefix `/api/v1`. Dữ liệu thành công được trả trực tiếp. Lỗi dùng `{"error":{"code":"…","message":"…","details":{},"request_id":"…"}}`. Các route User có Swagger tại `/docs/user` và schema tại `/openapi/user.json`.

| API | Input | Kết quả và mã nghiệp vụ chính |
|---|---|---|
| POST `/auth/register` | JSON email, password, full_name | 201 user_id, email, purpose, expires_at. 409 `EMAIL_ALREADY_REGISTERED`, 503 `EMAIL_DELIVERY_FAILED`. |
| POST `/auth/verify-email` | JSON email, otp chuỗi sáu số, purpose `EMAIL_VERIFICATION` | 200 user_id, status, email_verified. 400 `INVALID_OTP` / `OTP_EXPIRED` / `OTP_ATTEMPTS_EXCEEDED`, 403 `ACCOUNT_INACTIVE`, 404 `USER_NOT_FOUND` / `OTP_NOT_FOUND`, 409 `OTP_ALREADY_USED` / `EMAIL_ALREADY_VERIFIED`. |
| POST `/auth/resend-verification` | JSON email | 201 cùng DTO như register. 403 `ACCOUNT_INACTIVE`, 404 `USER_NOT_FOUND`, 409 `EMAIL_ALREADY_VERIFIED`, 429 `OTP_RESEND_TOO_SOON` / `OTP_RATE_LIMIT`, 503 `EMAIL_DELIVERY_FAILED`. |
| POST `/auth/login` | Form URL-encoded username=email và password | 200 access_token, token_type. 401 `INVALID_CREDENTIALS`, 403 `EMAIL_NOT_VERIFIED` / `ACCOUNT_INACTIVE`. |
| GET/PATCH `/users/me` | JWT Customer. PATCH nhận full_name, phone, date_of_birth, address | 200 user_id, email, full_name, phone, date_of_birth, address, updated_at. 401 `INVALID_TOKEN`, 403 `CUSTOMER_REQUIRED` / `ACCOUNT_INACTIVE` / `EMAIL_NOT_VERIFIED`, 404 `PROFILE_NOT_FOUND`. |
| GET `/internal/users/{user_id}/verification` | UUID và `X-Internal-Token` | 200 user_id, status, email_verified của account hiện tại, kể cả chưa verify hoặc inactive. 404 `USER_NOT_FOUND`. |
| GET `/internal/users/{user_id}/verified-email` | UUID và `X-Internal-Token` | 200 user_id, email khi ACTIVE và verified. 403 `ACCOUNT_INACTIVE` / `EMAIL_NOT_VERIFIED`, 404 `USER_NOT_FOUND`. |

Hai route internal trả 403 `INVALID_INTERNAL_TOKEN` khi gọi thẳng với token thiếu/sai. Nginx từ chối cùng đường dẫn với mã `INTERNAL_ROUTE_FORBIDDEN`. Input sai trả 422 `VALIDATION_ERROR`; sự cố kết nối DB trả 503 `DATABASE_UNAVAILABLE`; lỗi ngoài dự kiến trả 500 `INTERNAL_ERROR`. [`app/errors.py`](../services/user_service/app/errors.py) gắn request ID vào log và response, lọc input/exception khỏi thông báo gửi client. `app/main.py` đăng ký router và khởi tạo bảng khi kết nối PostgreSQL thành công.

### Data dictionary · User DB

| Bảng | Cột và ràng buộc |
|---|---|
| `users` | `id` UUID PK; `email` VARCHAR(255) UQ `uq_users_email`; `password_hash` VARCHAR(255); `role`, `status` VARCHAR(32) có CHECK CUSTOMER/ADMIN và ACTIVE/INACTIVE; `email_verified` BOOLEAN mặc định false; `created_at`, `updated_at` TIMESTAMPTZ. |
| `user_profiles` | `id` UUID PK; `user_id` UUID FK/UNIQUE (một profile mỗi user); `full_name` VARCHAR(150); `phone` VARCHAR(20), `date_of_birth` DATE và `address` VARCHAR(255) cho phép NULL; `updated_at` TIMESTAMPTZ. |
| `otp_codes` | `id` UUID PK; `user_id` UUID FK; `purpose` VARCHAR(32); `otp_hash` VARCHAR(255); `expires_at`, `created_at` TIMESTAMPTZ; `attempts` INTEGER mặc định 0, CHECK không âm; `consumed` BOOLEAN mặc định false. Index theo `user_id, purpose, created_at` phục vụ tra challenge mới và đếm theo cửa sổ. |
| `refresh_tokens` | `id` UUID PK; `user_id` UUID FK; `token_hash` VARCHAR(255); `expires_at` TIMESTAMPTZ; `revoked_at` TIMESTAMPTZ nullable. Bảng dự phòng theo ERD. |

Mỗi cột còn lại đều bắt buộc. FK dùng hành vi mặc định PostgreSQL NO ACTION. UUID tạo trong ứng dụng. Các timestamp mặc định lấy `now()` ở PostgreSQL, trừ thời điểm challenge tạo/hết hạn được tính bằng cùng mốc UTC trong nghiệp vụ. `updated_at` cập nhật bằng UTC khi ORM sửa hàng. Email chấp nhận local part ASCII dạng dot-atom, giữ dấu `+` và dấu chấm, đổi domain Unicode sang IDNA và kiểm chiều dài địa chỉ tối đa 254 ký tự. Xác nhận quyền sở hữu hộp thư bằng OTP. Profile phone là chuỗi tùy chọn dài 1–20 ký tự sau trim.

Cả hai đọc [`tests/test_phase2.py`](../services/user_service/tests/test_phase2.py) và [báo cáo Phase 2](TEST_REPORT_PHASE2.md) để phân biệt bằng chứng transaction/role từ PostgreSQL thật với bước gửi thư phải nghiệm thu bằng Gmail trên Windows.

## 7. Phase 3 · Thành viên A đọc Loan Service

### Đọc theo thứ tự request và dữ liệu

| Bước | File / hàm | Khi vấn đáp |
|---|---|---|
| 1. Public preview | [`app/routers/products.py`](../services/loan_service/app/routers/products.py) → [`loan_service.py`](../services/loan_service/app/services/loan_service.py) · `preview` → [`schedule.py`](../services/loan_service/app/services/schedule.py) | Tìm gói ACTIVE, kiểm hạn mức và kỳ hạn, chuẩn bị ngày Việt Nam rồi tính lịch trong bộ nhớ. Theo dõi `outstanding`, `principal_due`, `interest_due`, `total_due`. |
| 2. Nộp đơn | [`applications.py`](../services/loan_service/app/routers/applications.py) · `submit` → [`dependencies.py`](../services/loan_service/app/dependencies.py) → [`user_client.py`](../services/loan_service/app/services/user_client.py) | JWT xác định UUID và role ký bởi User. Request nộp đơn kiểm ACTIVE/verified hiện tại bằng HTTPX Sync 5 giây, chuyển token nội bộ và request ID. Loan chưa query DB khi gọi User. |
| 3. Xét duyệt | `loan_service.py` · `submit_application`, `store_approved_loan` → [`models.py`](../services/loan_service/app/models.py) | Gói được đọc dưới khóa chia sẻ để ghép snapshot với quyết định. Gói inactive, amount/term ngoài chính sách hoặc đã có loan ACTIVE → 201 REJECTED. Data sai cấu trúc → 422. FK và một commit gắn app/loan/kỳ. |
| 4. Truy vấn | [`loans.py`](../services/loan_service/app/routers/loans.py), [`admin.py`](../services/loan_service/app/routers/admin.py) → `loan_service.py` | Owner ID đi từ JWT tới điều kiện SELECT. Admin xem cả hai trạng thái gói và theo dõi đơn/loan. Xem kỳ quá hạn cập nhật UNPAID → OVERDUE dưới khóa loan, giữ nguyên PAID. |
| 5. Nội bộ | [`internal.py`](../services/loan_service/app/routers/internal.py) → [`settlement_service.py`](../services/loan_service/app/services/settlement_service.py) · `read_internal_installment`, `settle` | Token riêng. GET tính `is_payable` tại thời điểm đọc. POST khóa loan trước kỳ, kiểm lại quyền sở hữu/số tiền/ngày, lưu PAID, trừ gốc và snapshot trong một commit. |

**Tính tay.** Vay 12.000.000 VND trong 12 tháng, rate năm 0.12. Gốc mỗi kỳ 1.000.000. Kỳ 1 lãi `12.000.000 × 0.12 ÷ 12 = 120.000`, tổng 1.120.000. Sang kỳ 2, dư đầu kỳ 11.000.000, lãi 110.000, tổng 1.110.000. Tổng lãi cả lịch 780.000. Với 150 VND chia 4 kỳ, ROUND_HALF_UP cho gốc 38 ở ba kỳ đầu; kỳ cuối bù phần còn lại 36, nên tổng bằng 150. Ngày gốc 31/01/2026 cho hai kỳ đầu 28/02 và 31/03. `due_date_for` luôn tính từ ngày gốc.

**Auto approval và rollback.** `flush()` gửi INSERT tới DB để lấy ID cho FK nhưng các session khác chưa nhìn thấy dữ liệu. Khi app, loan và toàn bộ kỳ ghi xong mới commit. Test cố ý gây lỗi sau flush và mở session khác để kiểm cả ba không tồn tại. Ở C3, hai request cùng thấy số loan ACTIVE bằng 0. Partial index `uq_active_loan_per_user` chỉ cho một INSERT thành công. Branch bắt đúng SQLSTATE 23505 và đúng tên index, rollback transaction thua rồi lưu đơn REJECTED mới, không để sót app PENDING hay kỳ.

**Settlement và operation ID.** `settle` dùng request identity gồm user, installment, amount và payment transaction ID. Một ID cũ cùng identity trả HTTP 200 và result đã lưu, kể cả loan đã CLOSED. Đổi bất kỳ trường identity nào trả 409. Một operation mới trả 201. Hai request khác operation cùng thấy kỳ payable qua GET vẫn phải xếp hàng khi POST khóa loan/kỳ (C1). Thao tác đầu trả 201 và đặt PAID; thao tác sau thấy PAID và trả 409. Hai kỳ khác nhau của cùng loan cũng xếp hàng ở row loan (C2), nên request tiếp theo đọc dư nợ sau commit. Chỉ trừ `principal_due`, giữ riêng `interest_paid`; đóng loan khi dư gốc bằng 0 và số kỳ chưa PAID bằng 0.

**Đọc test.** [`test_schedule.py`](../services/loan_service/tests/test_schedule.py) chạy tính tay/ràng buộc. [`test_transactions.py`](../services/loan_service/tests/test_transactions.py) ép tranh chấp partial index và chèn lỗi sau flush. [`test_live.py`](../services/loan_service/tests/test_live.py) đăng nhập qua User, gọi Gateway và Loan API, đọc DB để chứng minh C1/C2/C3 và replay. Unit 18 là claims/JWT; Unit 19 là HTTP xác minh User và ownership DB; Unit 20 là timeout/lỗi phụ thuộc và khóa DB tách khỏi HTTP; Unit 21 là Compose, mạng riêng và Gateway; Unit 22 bổ trợ cách bố trí bộ test qua API thật.

### Hợp đồng Loan mà Payment đang gọi

| Endpoint | Kỳ vọng |
|---|---|
| GET `/api/v1/internal/installments/{installment_id}` | 200 với installment_id, loan_id, user_id, loan_status, status, due_date, principal_due, interest_due, total_due, is_payable. 404 `INSTALLMENT_NOT_FOUND`. |
| POST `/api/v1/internal/installments/{installment_id}/settlements` | Body operation_id, user_id, amount (VND integer), payment_transaction_id. 201 operation mới / 200 replay. Trả settlement_status, installment_status, principal_paid, interest_paid và outstanding_principal. |
| Lỗi settle | 400 `INSTALLMENT_NOT_DUE` hoặc `SETTLEMENT_AMOUNT_MISMATCH`; 404 khi kỳ vắng hoặc không đúng owner; 409 `OPERATION_ID_CONFLICT`, `INSTALLMENT_ALREADY_PAID`, `INSTALLMENT_NOT_PAYABLE` hoặc `INSUFFICIENT_OUTSTANDING_PRINCIPAL`. |
| Xác thực | Thiếu/sai token internal nhận 403 `INVALID_INTERNAL_TOKEN` khi gọi trực tiếp. Gateway chặn public với 403 `INTERNAL_ROUTE_FORBIDDEN`. |

Các list dùng limit=20, offset=0 mặc định, limit 1–100. Preview policy ngoài hạn mức/kỳ hạn trả 400; product vắng hoặc inactive public trả 404. Application chính sách không đạt vẫn 201 và có `rejection_code`. User không thể xác minh do timeout/lỗi dependency → 503 `USER_SERVICE_UNAVAILABLE`; account đã xác định thiếu điều kiện → 403. Swagger khai báo DTO, role và error envelope.

**Data dictionary.** Năm Loan models nằm cùng `models.py`. UUID phát sinh ở app, FK nội bộ dùng NO ACTION. User ID là tham chiếu logic, không có FK sang User DB. Tiền BIGINT, rate NUMERIC(10,6), terms JSONB số nguyên dương, timestamp TIMESTAMPTZ, ngày DATE. Tên gói VARCHAR(150), mã từ chối VARCHAR(64), trạng thái VARCHAR(32) với CHECK. `decided_at`, `rejection_code/reason` và `paid_at` nullable theo vòng đời. UNIQUE application_id, cặp loan_id/installment_number và operation_id. `result_snapshot` JSONB có hai khóa `request` và `result`; DTO replay đọc trực tiếp result đã lưu. Seed dùng hai UUID ổn định để giữ các gói Admin đã chỉnh sửa.

## 8. Thành viên B đọc Payment Service

| Bước | Mở file và lần theo biến | Điều cần giải thích |
|---|---|---|
| 1. Xin OTP | [payments.py](../services/payment_service/app/routers/payments.py) gọi `request_otp` trong [otp_service.py](../services/payment_service/app/services/otp_service.py). [user_client.py](../services/payment_service/app/services/user_client.py) lấy email đã verified. [loan_client.py](../services/payment_service/app/services/loan_client.py) đọc chủ kỳ, tiền và `is_payable`. | JWT xác định người gọi. Form chỉ nhận ID kỳ. Nếu User hoặc Loan ngắt kết nối, service trả 503 trước khi tạo OTP. |
| 2. Ghi challenge | Trong `request_otp`, 8 byte đầu SHA-256 của UUID user tạo khóa advisory signed int64. Bên trong transaction, đếm mọi kỳ của user trong 15 phút và kiểm mốc 60 giây. | Khi hai request đầu cùng tới, request thứ hai đợi khóa rồi đọc thấy challenge vừa commit. Challenge cũ cùng kỳ mất cả vé lẫn expiry. DB lưu hash Argon2 của chuỗi sáu số. |
| 3. Gửi và verify | [mailer.py](../services/payment_service/app/services/mailer.py) gửi sau commit. `verify` khóa một challenge đúng user/kỳ. | Gửi lỗi chỉ vô hiệu đúng challenge chưa dùng. Nhập sai lần thứ năm làm OTP mất hiệu lực. Nhánh sai ra khỏi transaction rồi mới báo lỗi HTTP. Nhánh đúng commit consumed và vé UUID cùng expiry năm phút rồi trả vé một lần. |
| 4. Đặt chỗ cho giao dịch | [payment_service.py](../services/payment_service/app/services/payment_service.py), `fingerprint` → `existing` → `reserve`. | Cùng user/key/ba UUID chuẩn hóa tìm lại đúng giao dịch. Với key mới, đọc User/Loan, khóa vé và tra key lần nữa. Một commit xóa hai cột vé và ghi PENDING. Nếu commit lỗi, cả hai thay đổi cùng rollback. |
| 5. Quyết toán | `process_payment` khóa row transaction, cấp số attempt kế tiếp rồi commit. `loan_client.settle` gửi operation ID, payment transaction ID, owner và amount đã lưu. | HTTP chạy ngoài lock. Loan trả 201 hoặc replay 200 đúng snapshot thì SUCCESS. Từ chối xác định thì FAILED. Sau hai kết quả chưa rõ, cách nhau một giây, trạng thái là REQUIRES_RECONCILIATION. Response muộn chỉ hoàn tất attempt tương ứng khi transaction đã terminal. |
| 6. Đọc lại và đối soát | [reconcile.py](../services/payment_service/reconcile.py) gọi lại `process_payment`. [payments.py](../services/payment_service/app/routers/payments.py) lọc lịch sử theo owner, [admin.py](../services/payment_service/app/routers/admin.py) yêu cầu Admin. | Retry giữ nguyên operation ID và dữ liệu tài chính đã lưu. Hai header có mục đích riêng. Request ID để ghép log, Idempotency-Key để nhận ra cùng yêu cầu nghiệp vụ. |

### A và B đối chiếu kết quả ở hai DB

Với fixture 12 triệu, 3 kỳ, lãi suất năm 0,12, kỳ đầu có 4 triệu tiền gốc và 120.000 tiền lãi. B thấy Payment ghi 4.120.000 đồng. A thấy Loan đổi kỳ từ OVERDUE sang PAID, dư gốc còn 8 triệu và lưu đúng một settlement operation với snapshot. C1 thử hai operation khác nhau cùng kỳ. C2 thử hai kỳ cùng loan. C3 thử hai đơn cạnh tranh giới hạn một loan ACTIVE. Ba ca nằm trong [test_live.py của Loan](../services/loan_service/tests/test_live.py).

Ở C4, đọc `winner.request.headers` trong [test_live_payment.py](../services/payment_service/tests/test_live_payment.py) để biết key nào thực sự thắng. Ở C5, A thấy Loan đã PAID dù B chỉ thấy hai attempt UNKNOWN. Chạy CLI reconcile tạo attempt thứ ba SUCCESS bằng operation cũ. [phase4_fixture.py](../services/loan_service/tests/phase4_fixture.py) so từng trường identity/amount của snapshot với giao dịch Payment truy vấn qua Gateway. Hai service tự quản DB. Runner kiểm cùng một X-Request-ID trong bốn log của request xin OTP.

Unit 18 thể hiện ở JWT và quyền Customer/Admin. Unit 19 nằm ở hai HTTP client và ranh giới ba DB. Unit 20 nằm ở Gmail SSL và xử lý gửi lỗi sau commit. Unit 21 nằm ở Compose project/volume riêng từng lượt. Unit 22 bổ trợ qua E2E, C1–C5 và fixture outage.

### Dữ liệu B cần tìm khi debug

[models.py của Payment](../services/payment_service/app/models.py) dùng UUID cho định danh, BIGINT cho VND và TIMESTAMPTZ cho mọi thời điểm. Trên bảng OTP, PostgreSQL chỉ cho phép token và expiry cùng vắng hoặc cùng có giá trị trên challenge đã consumed. `attempts` đếm **lần nhập sai OTP**. Trên bảng giao dịch, key và fingerprint là VARCHAR(64), `operation_id` unique, `failure_code` và `completed_at` cho phép NULL. Trên bảng `payment_attempts`, `attempt_number` đếm **lần gọi Loan** từ 1 trong từng giao dịch. `STARTED` đã commit trước HTTP, tiếp theo là SUCCESS, FAILED hoặc UNKNOWN. Crash có thể để attempt STARTED cho người vận hành truy vết. FK duy nhất của Payment là từ attempt đến transaction trong cùng DB.

## 9. Phase 5 · Đọc frontend theo vai

| Người học | File và hàm | Theo dõi biến nào |
|---|---|---|
| Cả hai | [App.tsx](../frontend/src/App.tsx) · `Layout`, `Gate`; [api.ts](../frontend/src/api.ts) · `api` | URL trang quyết định component. Native fetch nối prefix `/api/v1`. Gateway chọn backend. Mã HTTP và `requestId` đi vào `Notice`. |
| A | [auth.tsx](../frontend/src/auth.tsx) · `login`, `readSession`, `AuthProvider`; [Account.tsx](../frontend/src/pages/Account.tsx) · `Login`, `ProfileForm` | Form URL-encoded chuyển email vào `username`. JWT trong sessionStorage; claim role chọn trang, backend kiểm quyền. 401, timeout phiên hoặc logout xóa JWT. Profile trống số gửi `phone: null`. |
| A | [Products.tsx](../frontend/src/pages/Products.tsx) · `requestPreview` và `submit`; [Loans.tsx](../frontend/src/pages/Loans.tsx) · `LoanPage` | `preview.schedule` đến từ Loan, chỉnh input thì bỏ preview cũ. 201 chứa APPROVED hoặc REJECTED của đơn. `is_payable` trong từng kỳ quyết định có hiện link thanh toán. |
| B | [Account.tsx](../frontend/src/pages/Account.tsx) · `Register`, `VerifyEmail` | OTP giữ dạng chuỗi. `expires_at` từ User, cooldown phục vụ UI. API vẫn kiểm giới hạn và trả 429. |
| B | [Payment.tsx](../frontend/src/pages/Payment.tsx) · `requestCode`, `pay`, `refreshStatus` | Challenge ID và installment ID cùng lên verify. Vé và body nằm trong component/ref. Lần bấm xác nhận đầu gọi `crypto.randomUUID()`; bấm gửi lại dùng cùng object trong ref. Dấu đang đối chiếu chỉ lưu key, kỳ và ID giao dịch nếu đã biết, dưới tên chứa UUID người dùng. |
| B | [History.tsx](../frontend/src/pages/History.tsx) · `TransactionTable` và `TransactionPage` | History phân trang bằng offset do server trả. UI hiển thị trạng thái thật, kể cả Cần đối soát. |
| Cả hai | [Admin.tsx](../frontend/src/pages/Admin.tsx) · `ManageProducts`, `EditProduct` | PATCH chỉ chạy với Admin. Lãi suất vẫn là chuỗi Decimal như `"0.12"`. Các tab còn lại dùng đúng endpoint monitoring. |
| Cả hai | [seed_demo.py của User](../services/user_service/seed_demo.py), [seed_demo.py của Loan](../services/loan_service/seed_demo.py) | User tạo profile/identity trong User DB. Loan lấy ID qua login/profile, dùng ID đơn ổn định và hàm tạo lịch hiện có. Chạy lại giữ số dư và các kỳ đã trả. |

**Thử theo dấu một ca timeout.** Mở [browser_phase5.py](../tests/browser_phase5.py), tìm `lose_response`: trình duyệt vẫn gửi POST thật tới Gateway, Loan và Payment commit xong, rồi test bỏ phản hồi đến trang. Nút gửi lại gửi đúng key và JSON, server trả 200 cùng giao dịch. Nếu reload trước khi gửi lại, biến chứa vé đã mất; `refreshStatus` đọc kỳ và chỉ tra GET Payment để hiện kết quả. Với kết quả chưa rõ, người vận hành đối soát bằng CLI trong Payment, người dùng theo dõi lịch sử. Dư nợ mới được lấy qua GET Loan khi quay về khoản vay.

[Ánh xạ UI → API và kiểm chứng](TEST_REPORT_PHASE5.md#ánh-xạ-api-từ-giao-diện).

## 10. Phase 5.1 · Đọc bản tinh chỉnh

| Vai | File và điểm đọc |
|---|---|
| A | [schemas.py](../services/loan_service/app/schemas.py) · `validate_product_terms` giữ số nguyên strict và chỉ cho 3/6/12. [loan_service.py](../services/loan_service/app/services/loan_service.py) · `product_rejection` kiểm thêm tập toàn cục vì gói cũ có thể vẫn chứa kỳ hạn khác. Payload sai kiểu → 422, policy miss → preview 400 hoặc application 201 REJECTED. |
| A | [Products.tsx](../frontend/src/pages/Products.tsx) · `submit` gọi `applicationSaved` sau phản hồi. [auth.tsx](../frontend/src/auth.tsx) giữ revision riêng theo user. [Loans.tsx](../frontend/src/pages/Loans.tsx) dựng lại hai bảng ở trang đầu nếu revision đổi. [ui.tsx](../frontend/src/ui.tsx) chỉ hiển thị response khớp path/token/revision. |
| B | [App.tsx](../frontend/src/App.tsx) · `Home/Gate` quyết định Guest Welcome hay gói vay. [Account.tsx](../frontend/src/pages/Account.tsx) giữ login next cho deep link phù hợp. [formFields.tsx](../frontend/src/formFields.tsx) có PasswordField tái sử dụng, bật/tắt bằng nút riêng. Payment và OTP theo đường đọc cũ. |
| Cả hai | [formats.ts](../frontend/src/formats.ts) xử lý VND, lãi suất bằng chuỗi, giờ Việt Nam và mã KH. [Admin.tsx](../frontend/src/pages/Admin.tsx) tách PATCH metadata với PATCH trạng thái. [ui.tsx](../frontend/src/ui.tsx) · `CustomerCode` hiển thị prefix, còn nút copy lấy UUID đầy đủ. |

Tái hiện BUG-01 bằng hai request: GET bảng trả về trước khi POST đơn ghi xong. Ngay khi POST trả 201, trang phải GET lại thay vì đợi thao tác Tải lại đơn. Browser tự động giữ POST rồi mở Khoản vay, thả POST và xác nhận đơn 2 triệu hiện ngay. Bộ test cũng nộp APPROVED và REJECTED rồi quay lại, kiểm chỉ gửi một POST khi bấm hai lần.

[Chi tiết theo 15 mã](CHANGELOG_PHASE5_1.md) · [Báo cáo kiểm thử](TEST_REPORT_PHASE5_1.md).

## 11. Phase 5.2 · Visual, luồng Hồ sơ và startup User

| Bước | File và ý nghĩa |
|---|---|
| 1. Hiển thị | `Home`, `Login` và `Products` gắn SVG local ở `frontend/public/illustrations`. Nginx trả bản static. Điều hướng vẫn dùng gate cũ. |
| 2. Sửa hồ sơ | `ProfileForm` trong [Account.tsx](../frontend/src/pages/Account.tsx) giữ bản đọc và bản đang sửa trong state. Lúc submit so sánh hai bản, gửi field đổi. Xóa ngày sinh, địa chỉ hoặc điện thoại gửi `null`; ngày sinh giữ chuỗi YYYY-MM-DD xuyên suốt. |
| 3. Xác thực và validate | [users.py](../services/user_service/app/routers/users.py) dùng `require_customer` Unit 18. JWT và User DB xác định chủ hồ sơ. [schemas.py](../services/user_service/app/schemas.py) kiểm kiểu/ngày/địa chỉ trước khi ghi. |
| 4. Lưu và đọc lại | [auth_service.py](../services/user_service/app/services/auth_service.py) dùng `model_fields_set`, sửa đúng profile 1–1, flush và commit. GET đọc lại từ PostgreSQL; email lấy từ `users`. Các API liên service Unit 19 giữ DTO nội bộ. |
| 5. Chạy lên từ dữ liệu cũ | [database.py](../services/user_service/app/database.py) khóa startup trong một transaction rồi `create_all`. Bảng User Profile cũ còn thiếu cột thì dùng DDL cố định, kiểm lại kiểu và NULL. PostgreSQL rollback nếu một DDL lỗi. Compose chờ health User theo Unit 21. |
| 6. Hồi quy OTP | Unit 20 giữ đăng ký 3 trường, mail và Payment/OTP theo luồng cũ. Pytest/Gateway/Chromium dùng kiểm thử Unit 22 như phần bổ trợ. |

Dùng thử PATCH `{"date_of_birth":"2004-02-29","address":"  Địa chỉ minh họa  "}`. Service lưu DATE và chuỗi đã trim. PATCH tiếp `{"address":null}` chỉ xóa địa chỉ. F5 gọi GET và ngày sinh vẫn giữ. [Báo cáo Phase 5.2](TEST_REPORT_PHASE5_2.md).

## 12 · Đọc source để demo và vấn đáp

Đọc qua các phần phía trên rồi dành một lượt lần dấu theo vai. Mở [Demo Script](DEMO_SCRIPT.md), [Viva Guide](VIVA_GUIDE.md) và [bằng chứng E2E/C1–C5](TEST_REPORT_PHASE6.md) khi luyện. Mỗi chặng kể thành một chuỗi đầu vào, quyết định, DB/HTTP và đầu ra.

| Thành viên | Đường đọc và giá trị cần theo |
|---|---|
| A · JWT | `frontend/src/auth.tsx` → User `routers/auth.py::login` → `auth_service.login` → `security.create_access_token` → dependencies từng service. `username` là email; account ACTIVE + verified và hash đúng mới ký JWT. So `sub` UUID, `role`, `exp-iat=3600`; frontend điều hướng bằng role, backend mới kiểm quyền. |
| A · Profile | `Account.tsx::ProfileForm` → PATCH `users/me` → `ProfilePatchRequest` → `auth_service.update_profile` → SQLAlchemy UserProfile → GET lại. Lần dấu vắng key và null, vì sao rule date theo ngày Việt Nam, và trong `initialize_database` vì sao cần DDL bên cạnh create_all. |
| A · Loan | `applications.py::submit` → `user_client.require_verified_account` → `loan_service.submit_application` → `store_approved_loan`. Xem `requested_amount=12000000`, `term_months=12`, rate Decimal 0.12, `application.id` được flush rồi dùng làm FK cho loan. 201 APPROVED đi cùng snapshot; lỗi flush rollback; request thua khi tranh ACTIVE được ghi REJECTED. |
| A · Settlement | `settlement_service.settle`: identity gồm owner, kỳ, transaction và amount. Đọc snapshot nếu operation đã tồn tại. Khóa loan rồi kỳ, kiểm lại operation và PAID, trừ gốc, flush và commit `SettlementOperation`. C1: 12 → 8 triệu một lần. C2: 8 → 0 triệu qua hai kỳ fixture. |
| B · Register | `Register` → `routers/auth.py::register` → `auth_service.register` → `create_email_challenge` → `commit_and_send_email` → `mailer.send_verification_otp`. Track user/profile/otp IDs, hash trước commit, SMTP sau commit, challenge nào bị vô hiệu nếu gửi lỗi. |
| B · Verify và vé | `VerifyEmail` → `otp_service.verify_email` của User. Payment tương tự về khóa nhưng tạo vé qua `otp_service.verify`. `authorization_token` và `authorization_expires_at` chỉ có khi mã consumed, theo đúng user/kỳ; lúc reserve cả hai về null. |
| B · Payment | `Payment.tsx` → `payments.py::create` → `payment_service.reserve` và `process_payment` → `loan_client.settle`. Nhìn `key/digest` → một PENDING và `operation_id` ổn định. Attempt STARTED commit trước HTTP; kết quả cập nhật sau đó. Nếu UNKNOWN kéo dài, `reconcile.py` đọc ID giao dịch và dùng lại cùng đường xử lý. |
| Cả hai · Giao tiếp và kiểm thử | `docker-compose.yml`, `infra/nginx.conf`, ba `dependencies.py`, `errors.py` và `scripts/acceptance.ps1`. Theo cùng request ID, phân biệt health container với health qua Gateway. Giải thích internal REST chỉ chạy phía service. |

**Tính tay trước khi chiếu demo.** Với 12.000.000 ₫ / 12 kỳ / 12% năm, dư đầu kỳ 1 là 12 triệu, gốc 1 triệu, lãi 120.000, tổng đến hạn 1.120.000. Sau kỳ 1, `principal_paid=1000000`, `interest_paid=120000`, trạng thái PAID và `outstanding_principal=11000000`. Kỳ 2 gốc 1 triệu, lãi 110.000, tổng 1.110.000. Sau hai kỳ còn 10 triệu, tổng tiền đã trả 2.230.000 ₫. C1/C2 dùng **fixture ba kỳ**, nên gốc mỗi kỳ là 4 triệu.

**Bài giảng và source.** Unit 18 đối chiếu form OAuth2, pwdlib và dependency JWT. Unit 19 đối chiếu ownership cùng HTTPX nội bộ theo SPEC; lượt này trang Unit 19 chưa truy xuất được. Unit 20 dùng mô hình tích hợp bên thứ ba và idempotency để giải thích SMTP và Payment, ví dụ môn học dùng provider REST. Unit 21 gắn image/Dockerfile, Compose, service name và env. Unit 22 dùng để liên hệ E2E trên nhiều process, fixture và dữ liệu kiểm thử. [Unit 18](https://fastapi-docs.duonghuuphuc.com/unit-18-jwt-authentication-with-fastapi) · [Unit 20](https://fastapi-docs.duonghuuphuc.com/unit-20-integrating-third-party-services) · [Unit 21](https://fastapi-docs.duonghuuphuc.com/unit-21-containerizing-and-deploying-microservices) · [Unit 22](https://fastapi-docs.duonghuuphuc.com/unit-22-end-to-end-microservice-integration-and-testing).
