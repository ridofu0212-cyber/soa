# F168 · Ôn vấn đáp theo vai

Đọc source theo thứ tự router → schema/dependency → service → model/DB → test. Hỏi lẫn nhau và trả lời bằng giá trị trước/sau, sau đó mở hàm thực. [Code Walkthrough](CODE_WALKTHROUGH.md).

## A · JWT, Profile và Loan

| Câu hỏi ôn | Trả lời ngắn từ source |
|---|---|
| User login kiểm gì trước lúc ký token? | `auth_service.login` chuẩn hóa email, kiểm hash Argon2, ACTIVE và email_verified. `create_access_token` ký sub UUID, role, iat và exp 3.600 giây bằng HS256. |
| Tại sao không nhận `user_id` khi PATCH hồ sơ? | `require_customer` xác thực bearer rồi dùng chính user đó để truy vấn profile. Email từ users. Vắng field giữ cũ, null xóa phone/date/address. |
| Tại sao xét duyệt gọi User nếu JWT còn hạn? | JWT chứng minh claim lúc cấp. Trạng thái/verify có thể đổi. Loan gọi verification ở User trước lúc gửi đơn, qua HTTP, không đọc User DB. |
| Lãi kỳ đầu của khoản 12 triệu, 12 tháng, 12%? | Gốc 1 triệu/kỳ. Lãi kỳ đầu 12 triệu × 12% / 12 = 120.000; tổng 1.120.000. Sau trả gốc còn 11 triệu, lãi kỳ 2 là 110.000. |
| Nếu gói vay đổi lãi sau duyệt? | Lãi snapshot lưu trong đơn/khoản và lịch được ghi sẵn. Preview của gói mới dùng cấu hình mới; lịch khoản cũ giữ. |
| Vì sao cùng lúc hai đơn vẫn chỉ có một ACTIVE? | Precheck giúp trả lỗi sớm; partial unique index là ràng buộc SQL cuối. Request thua rollback toàn bộ phần APPROVED rồi ghi REJECTED. |
| Hai kỳ khác nhau cần khóa gì chung? | Cả hai cập nhật cùng `outstanding_principal`. Lock loan trước kỳ để request thứ hai đọc dư gốc đã cập nhật. |
| Tại sao replay C1 trả 8 triệu dù gốc đã về 0? | Trả snapshot của đúng operation, số đó thuộc lần transaction kết thúc. Muốn số hiện tại gọi GET Loan. |

## B · Register, OTP và Payment

| Câu hỏi ôn | Trả lời ngắn từ source |
|---|---|
| SMTP gửi lỗi có xóa tài khoản không? | Register commit tài khoản/profile/challenge trước khi gửi. Gửi lỗi mở transaction khác để vô hiệu challenge còn phù hợp; giữ account cho resend. |
| Tại sao không rollback khi nhập sai OTP? | Service phải giữ số lần thử để ngưỡng 5 có hiệu lực. Commit attempts rồi trả lỗi. |
| Cửa sổ OTP và vé Payment? | OTP 5 phút, chờ 60 giây, tối đa 5 gửi/15 phút, 5 lỗi nhập. Payment tính chung theo user qua các kỳ. Verify sinh vé 5 phút, gắn owner/kỳ, chỉ dùng một lần. |
| Khác nhau giữa Idempotency-Key và operation_id? | Key/cùng fingerprint nhận diện HTTP yêu cầu của Customer ở Payment. Operation ID nhận diện settle đã commit tại Loan; retry giữ cả hai nhận diện đúng lớp. |
| Nếu hai request dùng khác key nhưng cùng vé? | Khóa row PaymentOtp, request thắng tiêu vé trong cùng commit ghi PENDING. Request còn lại thấy vé không hợp lệ hoặc kỳ đã chuyển trạng thái. |
| Mất response sau Loan commit xử lý thế nào? | Loan có PAID/dư gốc/snapshot. Payment ghi UNKNOWN, retry cùng operation hoặc đưa về REQUIRES_RECONCILIATION. Reconcile đọc kết quả cũ rồi chốt SUCCESS. |
| Tiền thanh toán từ đâu? | Số tiền tính từ kỳ do Loan sở hữu. Đây là mô phỏng ghi nhận giao dịch, không ghi nợ ví/tài khoản ngân hàng thật, không tích hợp cổng thu tiền. |

## Cả hai · Ranh giới và phản biện

| Câu hỏi ôn | Trả lời ngắn |
|---|---|
| Via Gateway khác internal ở đâu? | Nginx expose prefix công khai, chặn prefix internal trước FastAPI. HTTPX dùng hostname trong mạng service cùng X-Internal-Token và X-Request-ID. DB có ba mạng storage riêng. |
| Loan và Payment có commit chung không? | Mỗi DB commit local. C5 cho thấy trạng thái có thể lệch ngắn hạn, sau đó hội tụ bằng retry cùng operation. |
| Phân biệt lỗi 422, 201 REJECTED, 503? | 422 sai cấu trúc, 201 là đơn hợp lệ được lưu với quyết định REJECTED, 503 là phụ thuộc/lifecycle không sẵn sàng. |
| Vì sao 7 container Healthy vẫn có thể thấy 503 qua Gateway? | Health container và route Gateway là hai điểm đo. Lượt Windows quan sát một độ trễ phục hồi. Runner chờ public health 200. Nguyên nhân gốc DNS chưa được xác nhận. |
| Bằng chứng nào là Gmail thật? | Receipt Gmail và kết quả verify của lượt chạy thật; SMTP capture chỉ kiểm luồng ứng dụng. Nêu phiên bản/gate tương ứng. |
| Unit nào gắn với phần nào? | 18 dependency/JWT, 19 REST qua mạng service, 20 tích hợp SMTP và xử lý lỗi, 21 Compose, 22 đối chiếu E2E. Đọc tài liệu bài giảng cùng phần source để chuẩn bị câu hỏi. |
