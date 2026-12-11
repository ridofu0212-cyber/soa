# F168 · Vay trả góp

F168 mô phỏng vay và thanh toán trả góp bằng React/TypeScript, Nginx, ba FastAPI service và ba PostgreSQL độc lập. Feature freeze ở Phase 5.2. Bản final bổ sung kiểm chứng và bàn giao kỹ thuật theo [SPEC v1.2.2](docs/PROJECT_SPEC.md).

[Hướng dẫn nghiệm thu Windows](docs/HUONG_DAN_NGHIEM_THU_FINAL.md) · [Kịch bản demo](docs/DEMO_SCRIPT.md) · [Bàn giao cuối](docs/FINAL_HANDOVER.md)

## Phase 7.8 · Premium Fintech UI

Bản này nâng cấp giao diện Guest, Authentication, Customer, Payment và Admin. Các kết quả Final ghi bên dưới thuộc bản baseline do nhóm xác nhận. [Hướng dẫn Windows Phase 7.8](docs/HUONG_DAN_NGHIEM_THU_PHASE7_8.md) · [Thiết kế](docs/UI_DESIGN_SYSTEM_PHASE7_8.md) · [Báo cáo test](docs/TEST_REPORT_PHASE7_8.md).

## Nghiệm thu tự động trên Windows

Mở Docker Desktop ở chế độ Linux containers, PowerShell tại thư mục `f168` vừa giải nén, rồi chạy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5_2.ps1
```

Cần Compose major ≥2 có `up --wait` (bao gồm 5.7.1). Script dùng cổng loopback trống, tên project ngẫu nhiên và secrets tạm, nên không cần `.env`. Nó build, chờ 7 Healthy, chạy seed hai lần, kiểm frontend static/deep link/API, chạy 168 ca nền và 41 ca bổ sung Profile/schema/ảnh local, rồi dọn project test. Kết quả tự động đạt khi in `Pytest passed: 209` và `Groups: PASS=24 FAIL=0 SKIP=0 BLOCKED=0`. Exit 0 đạt mọi nhóm tự động, exit 1 có FAIL, exit 2 môi trường chặn hoặc nhóm chưa chạy. Lượt Windows của baseline và ZIP Final đều đã đạt theo nhóm; ngày 08/12/2026 bản Final đạt 209/209 và 24/24. Thành viên còn lại vẫn cần chạy sạch độc lập. Bản final giữ poll Gateway, source và test. [Báo cáo Phase 6](docs/TEST_REPORT_PHASE6.md).

Các runner `verify_phase3.ps1`, `verify_phase4.ps1` và `verify_phase4_gmail.ps1` vẫn dùng được. Nhóm đã nghiệm thu Gmail User thật ở Phase 2 và Gmail Payment thật ở Phase 4; trên Final ngày 08/12/2026, Gmail Register thật, Gmail Payment 7/7 và UI 18/18 đều PASS theo nhóm. [Biên bản nghiệm thu](docs/FINAL_ACCEPTANCE_RECORD.md). [Bằng chứng Phase 4](docs/TEST_REPORT_PHASE4.md).

## Dựng stack demo giữ dữ liệu

**Demo đang có dữ liệu:** [sao lưu ba PostgreSQL từ bản cũ](docs/HUONG_DAN_TEST_PHASE5_2.md#2-sao-lưu-demo-cũ-trước-khi-đổi-bản), chuyển `.env` cục bộ và chạy bản mới với đúng project, cổng và mật khẩu DB. Startup User tự bổ sung hai cột nullable trước khi seed.

1. Với demo mới, tại thư mục **f168** chạy script tạo `.env` một lần. Script sinh mật khẩu cho ba DB và hai secret ngẫu nhiên.

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\init-env.ps1
   ```

2. Điền `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `DEMO_CUSTOMER_EMAIL`, `DEMO_CUSTOMER_PASSWORD` trong file cục bộ. Dùng hai email khác nhau, mỗi mật khẩu dài ít nhất 8 ký tự. Dùng hộp thư Customer mà nhóm mở được. Muốn thanh toán bằng Gmail thật, điền thêm `SMTP_USERNAME`, `SMTP_APP_PASSWORD`. Tạo App Password tại [Google Account](https://myaccount.google.com/apppasswords) sau khi bật xác minh hai bước. SMTP mặc định Gmail SSL 465. Nếu tài khoản trường không cho tạo App Password, dùng tài khoản thử nghiệm mà nhóm được phép cấu hình. Giữ `.env` riêng và che các giá trị này khi chụp minh chứng.
3. Dựng stack và seed qua một lệnh.

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_phase5_demo.ps1
   ```

   Mở **http://localhost:8085**. Nếu cổng bận, thêm `-Port 18085`. Project mặc định `f168_demo_phase5`; để bắt đầu một bộ dữ liệu khác, dùng project được đặt tên riêng, ví dụ `-Project f168_demo_review -Port 18085`. Dùng lại đúng project, cổng và `.env` cho các lượt tiếp theo. Không chia sẻ mật khẩu của volume sang project Phase cũ. Login dùng email/mật khẩu đã cấu hình, script chỉ in trạng thái seed. Customer demo đã verified, có khoản vay 12.000.000 ₫ / 12 tháng / 12% và ít nhất hai kỳ đến hạn ở lần tạo đầu. Seed chạy lặp giữ nguyên password, gói đã chỉnh và số dư đã thanh toán. Nếu báo xung đột, kiểm tra tài khoản/điều kiện gói hoặc tạo project demo mới cho lượt trình diễn.

## Kiểm tra trình duyệt trên Windows

1. Mở **http://localhost:8085**. Kiểm minh họa ở Chào mừng, Đăng nhập và banner nhỏ ở Gói vay sau login Customer.
2. Mở **Hồ sơ của tôi**. Lưu thử ngày sinh và địa chỉ, F5 xác nhận còn, rồi xóa và lưu lại nếu dùng dữ liệu minh họa. Email chỉ đọc. Admin còn menu Gói vay và không có hồ sơ Customer.
3. Giữ bảng tổng kết tự động và một vài ảnh UI đã che thông tin cá nhân. Gmail cuối cần cả Register trực tiếp và Payment bằng runner riêng. [Các bước Gmail](docs/HUONG_DAN_NGHIEM_THU_FINAL.md#2--dựng-demo-và-kiểm-gmail-thật).

## Giữ hoặc dừng demo

Dùng lệnh sau trong thư mục f168 để dừng và giữ volume của demo mặc định:

```powershell
docker compose -p f168_demo_phase5 -f docker-compose.yml -f scripts/compose.phase5-demo.yml down
```

Có thể chạy lại script demo để phục hồi stack và dữ liệu. Giữ nguyên project, `.env` và mật khẩu DB khớp volume. Sao lưu trước khi nâng bản demo. Để chạy song song, chọn tên project và cổng mới. Runner nghiệm thu Phase 5.2 tự dọn project ngẫu nhiên của riêng nó. Tên project hiện trong dòng `Testing ...`; khi lần chạy bị ngắt, đối chiếu tên này qua `docker compose -p <tên-test> ps -a` trước khi dọn.

## Swagger và xử lý lỗi

- Các đường dẫn cùng origin gồm `/docs/user`, `/docs/loan`, `/docs/payment` và trang trạng thái `/he-thong`. Ticket và OTP chỉ tồn tại trong bộ nhớ UI. JWT dùng sessionStorage và được xóa khi đăng xuất hoặc API trả 401.
- Không thấy email? Kiểm đúng cặp sender/App Password, hộp Spam và địa chỉ Customer demo. Biến trong PowerShell có thể ghi đè `.env`; kiểm tên biến và recreate service bằng script demo để nhận cấu hình mới. Thu hồi App Password hoặc xoay secret đã lộ theo quy trình riêng của nhóm. Lỗi 429 áp dụng chung các kỳ của cùng Customer.
- API báo 503? Xem health rồi dò mã yêu cầu. Dùng `docker compose -p f168_demo_phase5 logs payment-service` trong project mặc định. Log mặc định ghi ID, method, status. Dùng `docker compose config -q` để kiểm cấu hình kín.
- API yêu cầu đăng nhập? Kiểm tra phiên hết hạn và đúng vai Customer/Admin. Nếu thông tin seed không khớp tài khoản đã tạo, script báo xung đột để tránh đổi mật khẩu ngoài ý muốn.

[Implementation Plan](docs/IMPLEMENTATION_PLAN.md) · [Code Walkthrough](docs/CODE_WALKTHROUGH.md) · [Báo cáo Phase 1](docs/TEST_REPORT_PHASE1.md) · [Phase 2](docs/TEST_REPORT_PHASE2.md) · [Phase 3](docs/TEST_REPORT_PHASE3.md) · [Phase 4](docs/TEST_REPORT_PHASE4.md) · [Phase 5](docs/TEST_REPORT_PHASE5.md) · [Phase 5.1](docs/TEST_REPORT_PHASE5_1.md) · [Phase 5.2](docs/TEST_REPORT_PHASE5_2.md).

[Kiến trúc](docs/ARCHITECTURE.md) · [ERD](docs/ERD.md) · [Data Dictionary](docs/DATA_DICTIONARY.md) · [API Reference](docs/API_REFERENCE.md) · [Coverage Matrix](docs/TEST_COVERAGE_MATRIX.md) · [Rubric](docs/RUBRIC_TRACEABILITY.md).
