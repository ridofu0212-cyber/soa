# F168 · Biên bản nghiệm thu Final trên Windows

Ngày ghi nhận: **08/12/2026**. Bản source nhóm sử dụng: `F168_Final_Phase6_7(1).zip`, SPEC v1.2.2, feature freeze Phase 5.2. Nguồn: kết quả PowerShell do thành viên nhóm gửi trong phiên nghiệm thu và xác nhận UI của thành viên. Không phải lượt chạy độc lập của người biên tập tài liệu.

## 1. Nghiệm thu tự động

Lệnh: `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5_2.ps1`.

Môi trường Docker Desktop Linux Engine, Compose 5.7.1. Lượt đầu BLOCKED Docker, PASS=0 FAIL=0 SKIP=23 BLOCKED=1. Sau khi Docker sẵn sàng, lượt chính thức đạt:

```text
Pytest passed: 209
Groups: PASS=24 FAIL=0 SKIP=0 BLOCKED=0
```

24 nhóm PASS: Docker; Compose/7 Healthy; Seed/fixtures; User regression; Loan schema/schedule/rollback/C3; Payment regression; Gateway regression; Loan HTTP/C1-C2-C3; Request-ID Gateway-Loan-User; User outage/recovery; Payment PostgreSQL; Payment fixtures; Payment HTTP C4/C5; Payment User outage; Payment Loan outage; Loan DB audit; Request-ID across four services; Demo seed repeat; SPA routes/demo APIs; BR-01; User Profile API; User schema upgrade; Financial SVG assets; Test project cleanup.

Runner chỉ dọn project test mới. Không ghi nhận lỗi nghiệp vụ cần sửa trong lượt đạt.

## 2. Gmail Payment thật

Lệnh: `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase4_gmail.ps1`.

```text
Groups: PASS=7 FAIL=0 SKIP=0 BLOCKED=0
```

Bảy nhóm: Docker; Compose/7 Healthy; Payment fixtures; Gmail delivery (mã nhận thật, xác minh qua Gateway); Payment and replay (một giao dịch, một successful attempt, đúng dư nợ/history); Loan DB audit; Test project cleanup.

## 3. Demo và UI

Project `f168_demo_phase5`: 7/7 Healthy; lần seed lại Admin/Customer/products/loan đều created=0. Cổng demo ban đầu 8085; sau khi nhóm khởi động lại trực tiếp bằng Compose, Gateway publish 8080. Không chạy xóa volume.

Thành viên xác nhận nguyên văn: “Tôi xác nhận Final UI Checklist 18/18 PASS, Gmail Register và Payment thành công.” Phạm vi checklist xác nhận:

| Nhóm | Số mục | Nội dung |
|---|---:|---|
| Guest/Login | 2 | Chào mừng, đăng nhập |
| Register/OTP | 3 | Đăng ký lại, nhận Gmail thật, verify và login |
| Profile | 3 | Cập nhật ngày sinh/địa chỉ, F5, email chỉ đọc |
| Loan | 4 | Preview 6 triệu/3 tháng, APPROVED, 3 kỳ, REJECTED khi đã ACTIVE |
| Payment | 3 | Customer demo, kỳ đến hạn bằng OTP, dư nợ/history sau F5 |
| Admin | 3 | Gói, đơn/khoản vay, giao dịch |
| **Tổng** | **18** | **PASS theo xác nhận của nhóm** |

Không ghi thêm kết quả mobile Windows hoặc thao tác xóa trường hồ sơ về null vì checklist xác nhận không có hai mục này; có bằng chứng Chromium native trong báo cáo Work. Không lưu email cá nhân, OTP, JWT, mật khẩu hay dump trong biên bản.

## 4. Kết luận và giới hạn

- Phase 6: PASS trên Work native và Windows theo phạm vi đã ghi; không cần lặp lại suite chỉ vì cập nhật tài liệu.
- Phase 7: tài liệu kỹ thuật đã bàn giao; còn kiểm tra độc lập của thành viên thứ hai, diễn tập C1/C2 và các vai, Git/PR, báo cáo/slide theo giảng viên. Chưa xác nhận đầy đủ checklist mở rộng mobile/xóa profile trên Windows, nếu cần thực hiện lúc diễn tập.
- C1–C5 đã được assertion trong test; không đồng nghĩa đã diễn tập trực tiếp trước hội đồng. Payment là mô phỏng, không chuyển tiền thật. Backup không phải bằng chứng đã restore thử.
- Không đánh giá điểm rubric thay giảng viên.

Tham chiếu: [Test Report Phase 6](TEST_REPORT_PHASE6.md), [Coverage Matrix](TEST_COVERAGE_MATRIX.md), [Final Handover](FINAL_HANDOVER.md).
