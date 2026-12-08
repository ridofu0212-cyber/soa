# F168 · Kịch bản demo và phân vai

Chuẩn bị Docker Desktop, Gmail App Password riêng, Admin, một email Customer mới và Customer demo seed có kỳ đến hạn. Dùng project demo và project test độc lập. Thực hiện gate tự động trước buổi trình bày. [Lệnh Windows](HUONG_DAN_NGHIEM_THU_FINAL.md).

| Mốc | Người | Thao tác trực tiếp và kết quả để chỉ vào |
|---|---|---|
| 1 · Hệ thống | A | Mở trang trạng thái và Swagger, chỉ sơ đồ Nginx → 3 API → 3 DB, User/Payment gửi Gmail. Dùng 7 container Healthy để liên hệ deployment. |
| 2 · Register/OTP | B | Từ Welcome, Register bằng email thử chưa tồn tại. Mở hộp thư ngoài màn hình chia sẻ, nhập mã, verify. Nêu commit tài khoản + OTP hash trước gửi SMTP. Chuyển cho A tại màn login. |
| 3 · Loan và Profile | A | Login Customer mới, vào Hồ sơ năm trường, chỉ email readonly. Mở gói 12%, preview 6 triệu/3 tháng: gốc 2 triệu/kỳ, tổng lãi 120.000 ₫. Nộp và xem quyết định APPROVED, ba kỳ ở chi tiết. Gửi lại đơn hợp lệ khi khoản đang ACTIVE để thấy REJECTED, giữ số khoản/kỳ. |
| 4 · Payment | B | Đăng xuất, đăng nhập **Customer đã seed**. Chọn kỳ đã đến hạn và chưa trả. Xin OTP Gmail, verify, xác nhận trả. Nếu là kỳ đầu của khoản 12 triệu/12 kỳ/12%, UI hiện 1.120.000 ₫; sau trả Loan còn gốc 11 triệu, kỳ PAID. Vào lịch sử thấy giao dịch SUCCESS, F5 giữ kết quả. |
| 5 · Admin | A | Mở quản trị bằng Admin, xem gói (checkbox 3/6/12), đơn, loan/lịch trả góp; B chỉ bảng giao dịch ở Admin. Mã KH mở UUID, hồ sơ Customer nằm ở đúng vai. |
| 6 · C1 và C2 | A + B | Chạy hoặc trình bày kết quả runner cô lập và bảng SQL trước/sau. A giải thích thứ tự lock; B nối với lý do Payment giữ operation ID cố định. |
| 7 · Recovery (nếu còn thời lượng) | B | Trình bày trace C5, Loan đã commit dù Payment chưa thấy response; reconcile và replay vẫn dùng cùng ID. Trỏ chứng cứ trong báo cáo, tránh gây lỗi trên demo đang trình bày. |

Câu chuyển B → A: “Email đã xác minh. Bây giờ Customer đăng nhập và gửi đơn để Loan kiểm trạng thái thật qua User.” A → B: “Khoản vừa cấp có lịch tương lai. Để thanh toán kỳ đã đến hạn, mình chuyển sang tài khoản demo đã seed.”

**Nguồn tiền.** Ứng dụng mô phỏng một khoản trả góp: số tiền lấy từ lịch trên Loan, OTP chứng minh xác nhận trong ứng dụng, Payment ghi lịch sử và Loan ghi PAID/giảm gốc. F168 không kết nối ví, ngân hàng hay cổng chuyển tiền. Gốc giảm bằng phần gốc đến hạn, không giảm thêm phần lãi. Kỳ của khoản mới chưa đến hạn, chọn kỳ do seed chuẩn bị; giữ nguyên due_date của demo.

## Demo bắt buộc C1/C2 bằng fixture thật

Từ root, dùng runner Loan ngắn (tên project ngẫu nhiên, 108 Pytest / 11 nhóm) hoặc chiếu chính lượt runner final (209 / 24, đã bao gồm nhóm Loan HTTP). Giữ lại summary. Các assertions cụ thể trong [test_live.py](../services/loan_service/tests/test_live.py), hàm `test_internal_validate_then_c1_c2_and_replay_snapshot`. Runner chạy case từ mạng nội bộ, với test data riêng.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase3.ps1
```

| Ca | Hai request thật trong test | Response và Loan DB được khẳng định |
|---|---|---|
| C1 | Hai POST settle trực tiếp Loan cùng một kỳ, **hai operation ID và hai transaction ID khác nhau**. Barrier thả đồng thời. Trước đó gốc 12.000.000 ₫. | Một 201, một 409 `INSTALLMENT_ALREADY_PAID`. Kỳ PAID, gốc 8.000.000 ₫, một dòng `settlement_operations`. Replay cùng operation/matching payload trả 200 và snapshot gốc 8 triệu. |
| C2 | Hai POST settle hai kỳ còn lại của **cùng loan**, mỗi kỳ gốc 4.000.000 ₫, bắt đầu từ dư gốc 8 triệu sau C1. | Hai 201, dư gốc theo hai response 4 triệu và 0. DB có ba kỳ PAID, ba operation tính cả C1, gốc 0, khoản CLOSED. |
| C5 bổ sung | Bài `test_payment_http_and_postgres[lost_response]` giữ Loan thật và bỏ response sau commit ở HTTP client thử. | Attempt UNKNOWN, UNKNOWN, SUCCESS; Payment REQUIRES_RECONCILIATION → SUCCESS; dư gốc 8 triệu giữ nguyên sau reconcile, một Loan operation. |

Các con số trên được kiểm bằng test/vết DB, không cần mở port API nội bộ hay chụp secret. Để chỉ output cụ thể khi nói, mở [bảng C1–C5](TEST_REPORT_PHASE6.md#bằng-chứng-c1c5-đã-kiểm) cùng code assertion. Runner tóm tắt PASS, snapshot test đã được diễn giải trong báo cáo vì runner tự dọn project.

**Nếu thiếu thời gian**, giữ kiến trúc → một APPROVED → một Payment → C1/C2. **Nếu Gmail hoặc Docker không sẵn**, trình bày ảnh đã che và kết quả theo đúng môi trường, dùng [bằng chứng Phase 6](TEST_REPORT_PHASE6.md). Nêu phần live chưa trình diễn để nhóm hẹn kiểm chứng. Không diễn OTP capture như Gmail thật.
