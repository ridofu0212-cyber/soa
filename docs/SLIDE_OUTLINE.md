# F168 · Dàn ý bảo vệ

| Phần | Người | Trên slide và phần nói |
|---|---|---|
| 1 · Bài toán | A | Ai dùng F168, mục đích vay và trả góp mô phỏng, ba vai. |
| 2 · Kiến trúc | A | Chèn `diagrams/architecture.svg` hoặc PNG. Chỉ hướng network, ba DB, User/Loan/Payment. |
| 3 · Dữ liệu | A + B | Chèn ERD theo DB; chỉ partial ACTIVE index, snapshot và vé cùng transaction owner. |
| 4 · Luồng A | A | JWT → Loan xác minh User → APPROVED/REJECTED → lịch. Tính tay gốc/lãi kỳ đầu. |
| 5 · Luồng B | B | Register/OTP, Payment OTP/vé, giữ key và operation, mô phỏng tiền. |
| 6 · Demo | A → B | Theo [kịch bản](DEMO_SCRIPT.md), chọn kỳ demo đến hạn. Chỉ giữ số liệu nghiệp vụ trên màn hình. |
| 7 · C1/C2 và C5 | A + B | Bảng một kỳ/hai kỳ, HTTP trước/sau và SQL; C5 thêm khi đủ thời gian. |
| 8 · Evidence và giới hạn | B | Hồi quy 209, Node 4, Chromium, môi trường và gate thực đã xác nhận, nêu phần còn mở. |
| 9 · Hỏi đáp | A + B | Ranh giới DB, vì sao OTP, local transaction, tại sao retry không trừ lần hai. [Viva Guide](VIVA_GUIDE.md). |

Nếu cần rút gọn, gộp ERD với kiến trúc, giữ demo lái qua một khoản APPROVED, một Payment và phần C1/C2. Điều chỉnh số slide và thời lượng theo hướng dẫn thực tế của giảng viên.
