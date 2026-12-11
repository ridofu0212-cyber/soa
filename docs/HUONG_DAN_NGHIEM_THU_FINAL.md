# F168 · Nghiệm thu cuối trên Windows

Mở Docker Desktop ở chế độ Linux containers. Cần Docker Compose major ≥2 có `up --wait`; 5.7.1 đã được nhóm dùng ở Phase 5.2. Giải nén ZIP cuối vào thư mục mới, mở PowerShell tại `f168` có `docker-compose.yml`. Thành viên không đóng gói thực hiện lượt này để kiểm khả năng chạy từ bản sạch.

## 1 · Gate tự động, một lệnh

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5_2.ps1
```

Kỳ vọng `Pytest passed: 209`, `Groups: PASS=24 FAIL=0 SKIP=0 BLOCKED=0`. Runner tạo project `f168_phase52_test_…` / cổng / secret test riêng, build UI và Node tests, chờ 7 Healthy, seed, chạy Suite, rồi cleanup đúng project. Lượt này không cần .env hay Gmail thật. Exit 0 đạt, 1 FAIL, 2 SKIP/BLOCKED. Dòng `… via Gateway: HTTP 503` sau khi phục hồi có thể xuất hiện trước 200. Runner có giới hạn chờ; nếu không đến 200, giữ tóm tắt và nhóm lỗi, kiểm Docker rồi thử lại với project test mới. Ghi log tóm tắt, phiên bản Windows/Compose và tên test đã chạy khi gửi xác nhận.

## 2 · Dựng demo và kiểm Gmail thật

**Demo sạch.** Chạy init một lần, sau đó tự điền các biến trong `.env` cục bộ.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\init-env.ps1
```

Điền `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `DEMO_CUSTOMER_EMAIL`, `DEMO_CUSTOMER_PASSWORD`; hai email khác nhau, mật khẩu tối thiểu 8 ký tự. Với Gmail, bật xác minh hai bước cho tài khoản thử nghiệm được phép, tạo App Password và điền `SMTP_USERNAME`, `SMTP_APP_PASSWORD`. Mặc định SMTP SSL 465. Dùng hộp thư nhận mã mà nhóm kiểm soát. [Trang quản lý Google App Password](https://myaccount.google.com/apppasswords).

**Demo đang có dữ liệu.** Làm backup cả ba DB từ thư mục cũ theo hướng dẫn Phase 5.2; kiểm archive bằng `pg_restore --list` và file ngoài repo khác rỗng. Sao chép `.env` hiện hữu sang bản mới, giữ giá trị khớp volume, project và cổng. Nếu cần rollback code, chạy lại bản cũ với đúng cấu hình; hai cột nullable có thể giữ. Phục hồi dump khi cần thì thử trên project mới rỗng và đối chiếu trước. [Lệnh backup/restore và nâng cấp dữ liệu](HUONG_DAN_TEST_PHASE5_2.md#2-sao-lưu-demo-cũ-trước-khi-đổi-bản).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_phase5_demo.ps1
```

Mở **http://localhost:8085**, vào **Trạng thái hệ thống & Swagger**. Với demo độc lập có thể thêm `-Project f168_demo_final_review -Port 18085`, dùng lại đúng hai tham số khi restart. Nếu dự án đang dùng cổng khác, kiểm origin đúng. Admin/Customer demo và gói/khoản vay seed chạy lại giữ dữ liệu đã có. [Swagger và API](API_REFERENCE.md).

Thực hiện hai xác nhận về Gmail, từ bản ZIP này:

1. **Register User qua UI.** Dùng email thử nghiệm chưa đăng ký (khác Admin và Customer seed), đăng ký, nhận mã Gmail, verify rồi login và vào hồ sơ. Chỉ ghi mốc giờ và kết quả đã che email, mật khẩu, OTP, token.
2. **Payment qua runner riêng.** Lệnh dưới đọc cấu hình SMTP và recipient từ `.env` hoặc hỏi qua prompt cục bộ. Runner tạo fixture Customer đã xác minh và một khoản test khác trong project riêng. Đợi mail, chỉ nhập OTP vào prompt đã che, kiểm đủ 7 nhóm PASS, bao gồm settle, replay, Loan DB audit và cleanup. Runner này không kiểm Register. Nếu buổi demo yêu cầu Payment bằng UI, thực hiện thêm luồng kỳ seed ở mục 3.

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase4_gmail.ps1
   ```

Nếu mail không đến, kiểm Spam, sender/App Password (cùng tài khoản), recipient, biến process đang ghi đè `.env`, cooldown và trace ID. Trường hợp SMTP bị chặn ghi BLOCKED, tiếp tục diễn tập với phần tự động và bằng chứng SMTP capture đã ghi. Không nhập OTP có sẵn từ lượt khác.

## 3 · Checklist UI và diễn tập ngắn

- [ ] Login desktop và mobile khoảng 390 px; minh họa local, mắt mật khẩu, Guest deep link và Logout.
- [ ] Customer mới verify thật, login, lưu ngày sinh/địa chỉ synthetic, F5 thấy dữ liệu, xóa hai ô và lưu. Email chỉ đọc.
- [ ] Preview và nộp đơn Customer mới, vào chi tiết khoản. Nộp đơn hợp lệ lần hai khi còn ACTIVE để xem REJECTED. Admin xem Gói vay, đơn, khoản/lịch và giao dịch; form gói dùng 3/6/12.
- [ ] Demo Payment với Customer seed có kỳ đến hạn chưa PAID. Từ gốc ban đầu 12 triệu, kỳ 1 là 1.120.000 ₫, dư gốc còn 11 triệu. Nếu kỳ 1 đã PAID, chọn kỳ đến hạn khác và so dư gốc trước/sau. F5 đọc history một lần ghi. Hoạt động là mô phỏng.
- [ ] Thành viên còn lại trình bày C1/C2 từ chứng cứ runner cô lập và bảng trước/sau, kiểm 7 Healthy, ghi lại các gate trên đã đạt. [Kịch bản demo](DEMO_SCRIPT.md).

## 4 · Kiểm health và dừng demo giữ volume

Ví dụ project mặc định, cổng mặc định. Nếu đã dùng project/cổng riêng thì dùng đúng cấu hình lúc chạy.

```powershell
$compose = @('compose','-p','f168_demo_phase5','-f','docker-compose.yml','-f','scripts/compose.phase5-demo.yml')
docker @compose ps
foreach ($name in 'gateway','user','loan','payment') {
    (Invoke-WebRequest -UseBasicParsing "http://localhost:8085/health/$name").StatusCode
}
```

Khi kết thúc chạy `docker @compose down` để giữ named volumes. Chỉ lệnh cleanup của runner dùng xóa volume thuộc project test mới của chính nó. Với project kiểm tra thất bại, trước khi thao tác thủ công đối chiếu tên trong dòng `Testing ...` và nhãn project. [Tổng hợp gate và quy trình Git](FINAL_HANDOVER.md).
