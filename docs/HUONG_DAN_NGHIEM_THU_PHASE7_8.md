# F168 · Nghiệm thu Windows Phase 7.8

Giải nén ZIP mới vào thư mục khác bản Final. Mở PowerShell tại `f168/`. Docker Desktop dùng Linux containers, Compose hỗ trợ `up --wait`.

## 1 · Gate tự động

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5_2.ps1
```

Kỳ vọng `Pytest passed: 209` và `Groups: PASS=24 FAIL=0 SKIP=0 BLOCKED=0`. Runner dùng project, volume và cổng thử riêng, tự dọn các tài nguyên của lượt thử. Bước này chạy được khi chưa có `.env`. Kết quả Final do nhóm ghi tại [biên bản cũ](FINAL_ACCEPTANCE_RECORD.md), cần xác nhận riêng cho Phase 7.8.

## 2 · Chạy demo cô lập và kiểm Gmail

Với thư mục sạch, tạo `.env` rồi điền biến Admin, Customer demo và Gmail cục bộ theo [hướng dẫn Final](HUONG_DAN_NGHIEM_THU_FINAL.md).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\init-env.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_phase5_demo.ps1 -Project f168_demo_ui78 -Port 18085
```

Mở **http://localhost:18085**. Nếu `.env` đã có, dùng file hiện có và bỏ bước init. Nếu cần dùng lại dữ liệu cũ, sao lưu trước và giữ đúng project, cổng và cấu hình volume. [Quy trình backup](HUONG_DAN_TEST_PHASE5_2.md#2-sao-lưu-demo-cũ-trước-khi-đổi-bản).

Gmail Payment trên project thử riêng dùng runner cũ. Kỳ vọng **7 nhóm PASS**. OTP nhập trong prompt cục bộ.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase4_gmail.ps1
```

Trên UI kiểm bổ sung hai thư thật: một mã đăng ký của tài khoản mới và một mã trả kỳ chưa PAID của Customer seed. Runner Gmail chỉ xác nhận Payment. Che email, OTP và giá trị bí mật khi lưu hình.

## 3 · Checklist nhanh cho live demo và mobile

- [ ] Guest có hero, CTA Đăng nhập/Đăng ký và link trạng thái, deep link gói đưa về login.
- [ ] Login 1440 px có hai cột, bật/tắt mật khẩu, sai mật khẩu hiện lỗi.
- [ ] Register giữ đúng 3 trường, nhận Gmail OTP với tài khoản được phép.
- [ ] Verify có thể dán 6 ký tự gồm số 0 đầu, countdown/resend và login sau xác minh.
- [ ] Gói vay hiển thị hạn mức, lãi và kỳ hạn, banner không che thẻ.
- [ ] Preview có tổng gốc/lãi/tổng và bảng kỳ, chỉnh input phải preview lại.
- [ ] Customer mới thấy trạng thái trống và có thể quay về gói.
- [ ] Customer nộp đơn, xem APPROVED hoặc REJECTED và list tự cập nhật.
- [ ] Customer seed nhìn được dư gốc, tiến độ và ngày đến hạn.
- [ ] Kỳ đến hạn mở màn thanh toán, hiển thị đúng gốc/lãi/tổng và ghi rõ mô phỏng.
- [ ] Gửi Gmail OTP, xác minh, xác nhận, xem SUCCESS và mức giảm gốc.
- [ ] Nếu request đã gửi mà phản hồi bị mất, dùng nút gửi lại cùng giao dịch khi có. F5 để xem trạng thái, không chủ động tạo giao dịch lần nữa. Hồi quy tự động tái hiện lỗi kết nối trong project thử.
- [ ] Lịch sử và chi tiết cùng số tiền, trạng thái và mốc giờ.
- [ ] Hồ sơ có 5 trường, email readonly. Lưu, F5 và xóa trường tùy chọn về null.
- [ ] Admin đủ 4 mục, tạo/sửa theo 3/6/12, bật/tắt riêng, mở và copy UUID. Admin không có thao tác nộp khoản vay.
- [ ] Mobile 390 px có thể đóng/mở menu bằng bàn phím. Kiểm toàn trang không tràn ngang, bảng cuộn trong khung.
- [ ] Trang hệ thống kiểm tra lại được, mở Swagger User, Loan, Payment.
- [ ] Đăng xuất về Welcome, đường dẫn không tồn tại có lối quay về.

## 4 · Quay lại Final ổn định

Giữ bản ZIP Final nguyên gốc ở thư mục riêng hoặc lấy commit `1e866f2` từ repo đã có và đã fetch. Có thể tạo worktree riêng bằng `git worktree add --detach ../f168-final-stable 1e866f2` sau khi xác minh commit tồn tại. Dựng bản ổn định từ thư mục đó bằng script demo, dùng project và cổng riêng. Để mở lại volume demo cũ đã được sao lưu, dùng đúng project, cổng và `.env` đã ghi nhận. Giữ nguồn và volume của cả hai bản trong lúc đối chiếu.
