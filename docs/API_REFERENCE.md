# F168 · API Reference

Origin demo `http://localhost:8085`, origin mặc định Compose `http://localhost:8080`. API nghiệp vụ có prefix `/api/v1`; bỏ prefix trong các bảng cho dễ đọc. Đường dẫn nội bộ ở cuối dành cho service. [Kiến trúc](ARCHITECTURE.md).

| Service | Swagger tại Gateway | OpenAPI runtime | Bản xuất từ API đang chạy |
|---|---|---|---|
| User | `/docs/user` | `/openapi/user.json` | [user.json](openapi/user.json) |
| Loan | `/docs/loan` | `/openapi/loan.json` | [loan.json](openapi/loan.json) |
| Payment | `/docs/payment` | `/openapi/payment.json` | [payment.json](openapi/payment.json) |

Health HTTP gồm `GET /health/gateway` và `GET /health/user`, `GET /health/loan`, `GET /health/payment`. Gateway trả `service,status`; service có thêm `database`. DB mất kết nối trả 503 `DATABASE_UNAVAILABLE`; upstream HTTP không sẵn sàng có thể trả 503 `SERVICE_UNAVAILABLE`.

### Quy ước

- Dùng bearer JWT do User cấp từ login, HS256 và hạn 60 phút. Customer đọc dữ liệu của mình. Admin đọc danh sách quản trị và các route chi tiết được phân quyền. Tài nguyên của Customer khác trả 404 theo owner check. Trạng thái tài khoản mới nhất được kiểm ở hành động nhạy cảm.
- List trả `items,total,limit,offset`. Query `limit` mặc định 20 (1–100), `offset` mặc định 0 (0–2.147.483.647); xem schema per route. UUID dùng chuỗi, thời điểm ISO-8601 UTC, ngày YYYY-MM-DD, tiền VND số nguyên, lãi là chuỗi thập phân như `"0.12"`.
- `X-Request-ID` trong header response khớp `error.request_id`; ID đầu vào đúng định dạng được giữ, Gateway tự sinh nếu thiếu/sai. Tra ID qua Gateway, User, Loan và Payment. JSON lỗi có `error.code/message/details/request_id`.
- 401 là bearer thiếu/sai/hết hạn hoặc login sai; 403 là sai vai, tài khoản không đủ điều kiện hoặc route internal public bị chặn; 404 là resource/owner/route; 422 là input sai (ví dụ UUID, body hoặc query). 400 có thể là lỗi nghiệp vụ của action; 409 là xung đột hoặc trạng thái không còn phù hợp; 429 là giới hạn OTP; 500 lỗi nội bộ và 503 phụ thuộc hoặc gửi mail. Các mã nghiệp vụ và request schemas theo từng nhóm dưới đây; xem OpenAPI cho kiểu cụ thể. Gateway phát một số lỗi ngoài OpenAPI của service.

## User Service

| Method/path | Quyền | Request | Success và lỗi chính |
|---|---|---|---|
| POST `/auth/register` | Public | JSON `email,password,full_name` | 201 `OtpSentResponse` gồm user ID, email, purpose và hết hạn; 409 email đã tồn tại, 503 gửi mail lỗi. |
| POST `/auth/verify-email` | Public | JSON `email,otp,purpose="EMAIL_VERIFICATION"` | 200 `VerificationResponse`; mã sai/hết hạn hoặc đã dùng trả lỗi OTP. |
| POST `/auth/resend-verification` | Public | JSON `email` | 201 `OtpSentResponse`; cooldown/quota 429, tình trạng tài khoản hoặc email đã verify có thể 403/409. |
| POST `/auth/login` | Public | Form URL-encoded `username` = email, `password` | 200 `TokenResponse` (`access_token,token_type`); 401 `INVALID_CREDENTIALS`; 403 nếu Inactive hoặc email chưa xác minh. |
| GET `/users/me` | Customer | Bearer | 200 `ProfileResponse` gồm `user_id,email,full_name,phone,date_of_birth,address,updated_at`. |
| PATCH `/users/me` | Customer | JSON `full_name,phone,date_of_birth,address` đều có thể vắng | 200 `ProfileResponse`. Bỏ qua field giữ giá trị; null xóa phone/date/address; email readonly, null cho tên và field lạ bị 422. |

Ví dụ PATCH synthetic `{"date_of_birth":"2004-02-29","address":"12 Đường Mẫu"}`. Ngày sinh phải hợp lệ và không sau hôm nay tại Việt Nam. Address 1–255 ký tự sau trim, không control character.

## Loan Service

| Method/path | Quyền | Request | Success và lỗi chính |
|---|---|---|---|
| GET `/loan-products` | Public | Pagination | 200 `Page[ProductResponse]`, chỉ gói đang ACTIVE. |
| GET `/loan-products/{product_id}` | Public | UUID gói | 200 `ProductResponse`; 404 nếu ẩn/không có. |
| POST `/loan-products/{product_id}/preview` | Public | `requested_amount,term_months` | 200 `PreviewResponse` có schedule, total_interest, total_payable; 400 nếu trượt policy, 404 nếu không tìm thấy. |
| POST `/loan-applications` | Customer | `product_id,requested_amount,term_months` | 201 `ApplicationResponse`; APPROVED có loan ID/lịch, REJECTED có lý do và loan ID null. 422 input sai; 403 account không đủ điều kiện. |
| GET `/loan-applications` | Customer | Pagination | 200 `Page[ApplicationSummary]` của caller. |
| GET `/loan-applications/{application_id}` | Owner/Admin | UUID đơn | 200 `ApplicationResponse`; 404 khác owner/không có. |
| GET `/loans` | Customer | Pagination | 200 `Page[LoanResponse]` của caller. |
| GET `/loans/{loan_id}` | Owner/Admin | UUID loan | 200 `LoanResponse`; 404 khác owner/không có. |
| GET `/loans/{loan_id}/installments` | Owner/Admin | UUID loan, pagination | 200 `Page[InstallmentResponse]` gồm `is_payable`; 404 khác owner/không có. |
| GET `/installments/{installment_id}` | Owner/Admin | UUID kỳ | 200 `InstallmentResponse`; 404 khác owner/không có. |
| GET `/admin/loan-products` | Admin | Pagination | 200 `Page[ProductResponse]` gồm cả gói inactive. |
| POST `/admin/loan-products` | Admin | `ProductCreate` | 201 `ProductResponse`; kiểm VND, rate, limits, danh sách kỳ hợp lệ. |
| PATCH `/admin/loan-products/{product_id}` | Admin | `ProductPatch` | 200 `ProductResponse`; không ghi đè field bỏ qua, 404/422 theo ID hoặc validation. |
| GET `/admin/loan-applications` | Admin | Pagination | 200 `Page[ApplicationSummary]`. |
| GET `/admin/loans` | Admin | Pagination | 200 `Page[LoanResponse]`. |

Ví dụ preview `{"requested_amount":12000000,"term_months":12}` trên gói 12% đã seed. Kỳ đầu 1.120.000 ₫, tổng lãi 780.000 ₫. UI yêu cầu login để truy cập gói/preview; ba API public vẫn giữ quyền Public. Gói tạo/sửa chỉ nhận tập kỳ hạn 3/6/12 theo BR-01, khoản đã cấp trước đó dùng snapshot.

## Payment Service

| Method/path | Quyền | Request | Success và lỗi chính |
|---|---|---|---|
| POST `/payment-otp-requests` | Customer | JSON `installment_id` | 201 `Challenge` với ID và hạn; 409 kỳ chưa thể thanh toán, 404 sai owner, 429 hạn gửi, 503 phụ thuộc/SMTP. |
| POST `/payment-otp-verifications` | Customer | JSON `challenge_id,installment_id,otp` | 200 `Authorization` có vé và hạn, `Cache-Control: no-store`; mã sai/đã dùng/hết hạn trả lỗi kiểm soát. |
| POST `/payment-transactions` | Customer | JSON `installment_id,payment_authorization`; UUID header `Idempotency-Key` bắt buộc | 201 khi tạo, 200 khi replay/tiếp tục; đọc `status` của giao dịch. 409 `IDEMPOTENCY_KEY_CONFLICT` khi cùng key khác nội dung; 409 khi vé không hợp lệ. |
| GET `/payment-transactions` | Customer | Pagination | 200 `History` của caller. |
| GET `/payment-transactions/{transaction_id}` | Owner/Admin | UUID giao dịch | 200 `Transaction`; 404 nếu không thuộc Customer hoặc không có. |
| GET `/admin/payment-transactions` | Admin | Pagination | 200 `History`. |

Payload giao dịch không nhận số tiền từ UI; Payment đọc số chính thức từ Loan. Trạng thái response có thể là PENDING, SUCCESS, FAILED hoặc REQUIRES_RECONCILIATION. Với lỗi kết nối UI có thể gửi lại **cùng key và cùng payload** còn trong bộ nhớ; tải lại trang thì tra cứu lịch sử, không tạo POST tự động. Listing/chi tiết không có vé, key, fingerprint hoặc OTP hash.

## API nội bộ · đường dẫn đầy đủ

| Owner | Method/path | Consumer | Body / kết quả |
|---|---|---|---|
| User | GET `/api/v1/internal/users/{user_id}/verification` | Loan | 200 `VerificationResponse` (status, verified); 404 nếu không có account. |
| User | GET `/api/v1/internal/users/{user_id}/verified-email` | Payment | 200 `VerifiedEmailResponse` khi tài khoản đạt điều kiện; 403 nếu không đạt, 404 nếu không có. |
| Loan | GET `/api/v1/internal/installments/{installment_id}` | Payment | 200 `InternalInstallmentResponse` với owner, số tiền, ngày và is_payable. |
| Loan | POST `/api/v1/internal/installments/{installment_id}/settlements` | Payment | `SettlementRequest` gồm `operation_id,user_id,amount,payment_transaction_id`. 201 commit hoặc 200 replay `SettlementResponse`; khác payload/cùng ID hoặc kỳ đã PAID → 409. |

Caller nội bộ dùng `X-Internal-Token` và `X-Request-ID`. Qua Gateway luôn 403 `INTERNAL_ROUTE_FORBIDDEN` cho prefix nội bộ; thử các route này từ fixture cô lập trong mạng service. Đường dẫn và schema nội bộ có trong OpenAPI vì FastAPI export router của service.
