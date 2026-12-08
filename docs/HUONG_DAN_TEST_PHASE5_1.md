# F168 · Nghiệm thu Phase 5.1 trên Windows

Làm việc trong thư mục bản mới có `docker-compose.yml`. Mở Docker Desktop ở chế độ Linux containers. Dùng Compose major ≥2 có `up --wait` (bao gồm 5.7.1).

## Gate tự động

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5_1.ps1
```

Một lệnh chạy trên project, cổng và volume riêng. Không cần cài Node, Python hay Chromium bên ngoài Docker và không cần `.env` hoặc Gmail. Runner build UI, chạy test Node trong build, seed hai lần, chạy 146 Pytest hồi quy và 22 Pytest BR-01. Kỳ vọng `Pytest passed: 168` và `Groups: PASS=21 FAIL=0 SKIP=0 BLOCKED=0`. Exit 0 đạt gate tự động, 1 có nhóm FAIL, 2 bị chặn hoặc bỏ qua. Script chỉ dọn project test của lượt hiện tại.

## Kiểm UI ngắn

Dùng `.env` local theo [README](../README.md), rồi chạy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_phase5_demo.ps1
```

Demo ở `http://localhost:8085`. Muốn chạy song song với demo cũ, thêm `-Project f168_demo_refinement -Port 18085`. Nếu giữ volume đang dùng, sao lưu và chạy với cùng project, cùng mật khẩu DB và `.env` phù hợp. Khi dừng demo, dùng `down` với đúng project và hai file Compose như README. Để nguyên volume demo.

| Lượt | Kiểm liên tục |
|---|---|
| Guest + Customer | Welcome → login (thử nút mắt) → Hồ sơ trực tiếp → Gói vay → Preview → nộp → quay về Khoản vay và thấy đơn mới ngay. |
| Admin | Login → xem Gói vay → Quản trị → tạo/sửa gói bằng 3/6/12, lãi suất % và VND nhóm nghìn → tắt rồi sửa vẫn tắt → xem/copy UUID qua mã KH ở một bảng. |
| Gmail UI nếu cần | Chọn một kỳ đến hạn chưa trả, gửi và nhập một OTP. So gốc trước/sau, trạng thái PAID và lịch sử sau reload. Lượt này chỉ cần nếu nhóm cần minh chứng Gmail riêng trên UI. |

Giữ bảng tổng kết PowerShell và vài ảnh đã che email riêng, OTP, token và bí mật. Windows Phase 5.1 được chốt khi nhóm có bằng chứng. Hướng dẫn [Phase 5](HUONG_DAN_TEST_PHASE5.md) được giữ làm lịch sử.

## Kiểm gói cũ khi dùng lại dữ liệu demo

Nếu cần kiểm tra tất cả gói trong project demo đã có dữ liệu, chạy truy vấn chỉ đọc sau với đúng tên project:

```powershell
docker compose -p f168_demo_phase5 -f docker-compose.yml -f scripts/compose.phase5-demo.yml exec -T loan-db psql -U f168_loan -d f168_loan -c "SELECT id, name, allowed_terms_months FROM loan_products WHERE NOT allowed_terms_months <@ '[3,6,12]'::jsonb;"
```

Nếu có gói cũ, Admin thấy danh sách kỳ hạn đã lưu và chủ động tick lại trước khi lưu chỉnh sửa. Khoản vay cũ và lịch kỳ vẫn giữ nguyên.

## Đưa bản đã kiểm vào Git

Bắt đầu từ bản clone sạch, kiểm trạng thái trước khi chép các file trong ZIP vào. Nếu nhánh chung đã có thay đổi mới sau `9ca4c83`, xem diff và phối hợp với đồng đội để giữ các chỉnh sửa đó.

```powershell
git status --short
git fetch origin
git switch -c feature/phase5-1-refinement origin/feature/phase5-frontend-integration
git rev-parse --short HEAD
# Chép source từ thư mục f168 đã giải nén vào checkout sạch.
git diff --check
git diff --stat
git status --short
# Chỉ stage các file đã review rồi kiểm lại.
git diff --cached --name-only
git diff --cached --check
git diff --cached
```

Đối chiếu danh sách staged với [changelog](CHANGELOG_PHASE5_1.md) và rà từng diff tìm `.env`, mật khẩu, App Password, JWT, token và dữ liệu thật trước commit. Commit đề xuất `fix: refine F168 frontend and restrict loan terms`. Khi nhóm duyệt, push nhánh mới bằng thao tác thường và mở PR. Giữ quy trình review của nhóm, tránh force push.
