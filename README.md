# F168 · Vay trả góp

Phase 5 tích hợp sáu nhóm màn hình trên API thật của User, Loan và Payment. React/TypeScript/Tailwind chạy dưới Nginx. Ba FastAPI service, ba PostgreSQL độc lập. [PROJECT_SPEC.md v1.2](docs/PROJECT_SPEC.md).

**Kiểm thử độc lập cho thành viên nhóm:** [Hướng dẫn nghiệm thu Phase 5 trên Windows](docs/HUONG_DAN_TEST_PHASE5.md).

## Nghiệm thu tự động trên Windows

Mở Docker Desktop ở chế độ Linux containers, PowerShell tại thư mục `f168` vừa giải nén, rồi chạy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5.ps1
```

Cần Compose major ≥2 có `up --wait` (bao gồm 5.7.1). Script dùng cổng loopback trống, tên project ngẫu nhiên và secrets tạm, nên không cần `.env`. Nó build, chờ 7 Healthy, chạy seed hai lần, kiểm frontend static/deep link/API, chạy lại 137 tests Phase 4 và dọn project test. Kết quả tự động đạt khi in `Pytest passed: 146` và `Groups: PASS=20 FAIL=0 SKIP=0 BLOCKED=0`. Exit 0 đạt mọi nhóm tự động, exit 1 có FAIL, exit 2 môi trường chặn hoặc nhóm chưa chạy. Lượt xem trình duyệt trên Windows thực hiện theo checklist bên dưới. [Bằng chứng và phiên bản runner](docs/TEST_REPORT_PHASE5.md).

Các runner `verify_phase3.ps1`, `verify_phase4.ps1` và `verify_phase4_gmail.ps1` vẫn dùng được. Nhóm đã nghiệm thu Gmail User thật ở Phase 2 và Gmail Payment thật ở Phase 4. [Bằng chứng Phase 4](docs/TEST_REPORT_PHASE4.md).

## Dựng stack demo giữ dữ liệu

1. Tại thư mục **Phase 5** chạy script tạo `.env` một lần. Script sinh mật khẩu cho ba DB và hai secret ngẫu nhiên.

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

| Vai | Thao tác liên tục | Kết quả |
|---|---|---|
| Customer | Đăng nhập bằng Customer demo. Vào **Khoản vay của tôi → Xem khoản vay → Thanh toán kỳ 1**. Gửi mã, nhập OTP nhận trong Gmail, xác minh rồi xác nhận. Xem lịch sử và tải lại trang chi tiết khoản vay. | Giao dịch Thành công, kỳ Đã trả, dư gốc từ 12 triệu còn 11 triệu ở dữ liệu mới. Reload không ghi giao dịch mới. |
| Admin | Đăng xuất, đăng nhập bằng Admin. Vào **Quản trị**, mở **Khoản vay** và **Giao dịch**, kiểm kỳ và giao dịch vừa thanh toán. Có thể tạo một gói thử, tắt rồi bật lại ngay từ bảng gói. | Admin nhìn thấy kết quả vừa ghi và các gói đã tắt. |
| Hai vai | Giữ bảng Terminal và vài ảnh UI đã che email riêng, mật khẩu, OTP và token. | Dùng **Trạng thái hệ thống & Swagger** ở chân trang nếu cần đối chiếu health/API. |

Ca mất phản hồi và retry cùng key nằm trong kiểm thử trình duyệt tự động native ở [báo cáo Phase 5](docs/TEST_REPORT_PHASE5.md). Trong demo thật chỉ xin OTP cho kỳ đã chọn. Khi trạng thái chưa rõ, dùng **Gửi lại cùng giao dịch** nếu trang vẫn đang mở, hoặc tra trạng thái/lịch sử sau khi reload. Người vận hành đối soát trong đúng Payment container của project bằng `python reconcile.py` hoặc `python reconcile.py <transaction-id>`.

## Giữ hoặc dừng demo

Dùng lệnh sau trong thư mục Phase 5 để dừng và giữ volume của demo mặc định:

```powershell
docker compose -p f168_demo_phase5 -f docker-compose.yml -f scripts/compose.phase5-demo.yml down
```

Có thể chạy lại script demo để phục hồi stack và dữ liệu. Chỉ thêm `--volumes` khi chủ động bỏ toàn bộ dữ liệu của đúng project demo đã xác nhận. Runner nghiệm thu Phase 5 tự dọn project ngẫu nhiên của riêng nó. Tên project hiện trong dòng `Testing ...`; khi lần chạy bị ngắt, đối chiếu tên này qua `docker compose -p <tên-test> ps -a` trước khi dọn.

## Swagger và xử lý lỗi

- Các đường dẫn cùng origin gồm `/docs/user`, `/docs/loan`, `/docs/payment` và trang trạng thái `/he-thong`. Ticket và OTP chỉ tồn tại trong bộ nhớ UI. JWT dùng sessionStorage và được xóa khi đăng xuất hoặc API trả 401.
- Không thấy email? Kiểm SMTP/App Password, hộp Spam và đúng địa chỉ Customer demo. Sau khi sửa cấu hình, chạy lại demo với cùng project và đợi đủ cooldown. Lỗi 429 áp dụng chung các kỳ của cùng Customer.
- API báo 503? Xem health rồi dò mã yêu cầu. Dùng `docker compose -p f168_demo_phase5 logs payment-service` trong project mặc định. Log mặc định ghi ID, method, status. Dùng `docker compose config -q` để kiểm cấu hình kín.
- API yêu cầu đăng nhập? Kiểm tra phiên hết hạn và đúng vai Customer/Admin. Nếu thông tin seed không khớp tài khoản đã tạo, script báo xung đột để tránh đổi mật khẩu ngoài ý muốn.

[Implementation Plan](docs/IMPLEMENTATION_PLAN.md) · [Code Walkthrough](docs/CODE_WALKTHROUGH.md) · [Báo cáo Phase 1](docs/TEST_REPORT_PHASE1.md) · [Phase 2](docs/TEST_REPORT_PHASE2.md) · [Phase 3](docs/TEST_REPORT_PHASE3.md) · [Phase 4](docs/TEST_REPORT_PHASE4.md) · [Phase 5](docs/TEST_REPORT_PHASE5.md).
