# F168 · Báo cáo kiểm thử Phase 7.8

Ngày **08/12/2026**. Bản dùng để triển khai là `F168_Final_Stable_UI_Baseline(1).zip`, SHA-256 `09cc7bc40c91fb34ee82531ce8e533f8db4e2ed60827bb722207357b4678a961`. ZIP có 200 file và 33 tài liệu Markdown trong docs, CRC hợp lệ. Commit `1e866f2` và nhánh `feature/final-phase6-7` là thông tin nhóm cung cấp. Việc triển khai lấy source từ ZIP.

Kết quả **209/209 Pytest, 24/24 nhóm Windows, 7/7 Gmail Payment, 18/18 Final UI**, Gmail OTP đăng ký và thanh toán là bằng chứng **Final baseline do nhóm cung cấp**. Bằng chứng này được giữ trong [biên bản Final](FINAL_ACCEPTANCE_RECORD.md).

## Kết quả Phase 7.8

| Gate | Môi trường và cách kiểm | Kết quả |
|---|---|---|
| Cài và build | Node 22.16.0, Vite theo lockfile. `npm ci --prefer-offline --no-audit --no-fund`, `npm run test:formats`, `npm run build`. | **PASS**. 4/4 Node tests. TypeScript, Vite, Swagger local build thành công. |
| Hồi quy nghiệp vụ | Python 3.13.5, 3 PostgreSQL 16.11, Nginx 1.28.0, HTTPX. Chạy nhóm tương đương runner hiện có, trên ba DB và service thực. | **209/209 PASS**. 72 User (35+26+11), 56 Loan (26+7+1+22), 34 Payment (28+2+4), 47 Gateway/Frontend (34+9+4). |
| Browser gốc | Chạy `tests/browser_phase5.py` nguyên byte, Chromium 158.0.8127.88 với API/Gateway/DB thật và SMTP capture của test. | **PASS**. Guest gate, Login/Register, APPROVED/REJECTED, tự tải lại đơn, hồ sơ PATCH/null/F5, Admin, Payment retry cùng key/body và F5 không gửi thêm POST. |
| Ảnh và bố cục | Lượt bổ sung trên cùng stack cô lập, ở desktop 1440 và mobile 390. Xem lại các ảnh và kiểm overflow, focus, đóng/mở nav và bảng cuộn trong khung. | **PASS**. 23 trường hợp và 43 ảnh, gồm các luồng desktop/mobile và ảnh trạng thái tải, lỗi, 404. |
| Compose/runtime | Compose 2.39.4 `config -q` cho base, từng override và gộp. Parse PowerShell 7.5.2. | **PASS** cho config và parser. `up --build -d --wait` bị chặn socket. Runner thật trả exit 2 với Docker CLI không sẵn ở Work. |
| Windows Docker Desktop Phase 7.8 | Runner giữ nguyên, chưa có lượt nhóm chạy ZIP mới. | **BLOCKED trong Work, PENDING tại nhóm**. Kỳ vọng 209 Pytest, 24 nhóm PASS. |
| Gmail thật và UI Windows Phase 7.8 | Work dùng SMTP capture trong test. | **Gmail thật BLOCKED trong Work, PENDING tại nhóm**. Checklist UI Windows 18 mục đang PENDING. |

Trình duyệt giữ kết nối cùng origin. Fixture tạo qua service và PostgreSQL riêng, kể cả case OTP lỗi và các kỳ thanh toán. SMTP capture thay việc gửi thư bên ngoài. Work kiểm Loan/User outage, restore, request ID xuyên các service và đối chiếu settlement Loan DB. Sau hai lần trả kỳ của regression, DB nhất quán một settlement mỗi kỳ, tổng 2.230.000 ₫, gốc 12 triệu còn 10 triệu.

## Bằng chứng thị giác

Bố cục được đối chiếu với các ảnh Phase 5.2 đã có, nhất là Guest, Login, Gói vay và Hồ sơ. So với ảnh cũ, phân cấp hero/form đậm hơn, các trang có sidebar theo vai, khu vực tiền tách theo khoản/kỳ và thanh toán có bước rõ. Lượt rà soát đầu phát hiện Guest xuống dòng không cân và hai nút tài khoản bị dồn ở mobile. Đã cân chỉnh cỡ tiêu đề và topbar qua CSS, chạy lại build, hồi quy và chụp lại. Không đổi test selector hoặc assertion.

- Guest/Login/Register/Verify, lỗi OTP, cảnh dashboard trống và có khoản, đơn và chi tiết khoản, gói và preview, hồ sơ, lịch sử và chi tiết, bốn bước Payment, Admin và form, Health, 404. [Ảnh minh chứng](evidence/phase7_8/README.md).
- Mobile kiểm thao tác Space/Enter trên menu, focus ring, không overflow toàn trang và bảng kỳ scroll trong vùng riêng. Guest cũng kiểm chiều rộng 1366 và 1920 px. CSS có `prefers-reduced-motion`.
- Đối chiếu màu mẫu bằng tỷ lệ tương phản: trắng và primary 5,17:1, chữ phụ và trắng 6,30:1, navy và nền 16,46:1. Đây là phép kiểm màu đã chọn, chưa có audit accessibility toàn diện hay kiểm screen reader thực.

## Kiểm SHA-256 và file thay đổi

| Bằng chứng | Kết quả |
|---|---|
| File gốc | Đọc SHA-256 đủ 200 file trước khi chỉnh sửa. |
| Phần giữ nguyên | **186/186 file gốc khớp SHA-256**. Gồm 85 file `services/`, 2 `infra/`, 12 `scripts/`, 4 `tests/`, 3 OpenAPI, 1 Node test và các file giữ nguyên khác. Không thêm/xóa file trong các vùng khóa. |
| Cấu hình bảo vệ | Compose, `.env.example`, file cấu hình root, SPEC v1.2.2, package/lockfile, Vite config, main/api/auth/types/formats và `formFields.tsx` giữ byte. |
| Logic frontend | Đối chiếu 24 khai báo hoặc callback trọng yếu qua cây cú pháp TypeScript. Các callback/hook được đối chiếu bao gồm OTP, profile, preview/submit, payment/retry/marker, Admin action, health và route gate. |
| Test | Không sửa selector, fixture, assertion, skip hoặc số ca của Pytest, test định dạng Node và browser baseline. |
| Release | ZIP root `f168/`, CRC hợp lệ, đọc lại toàn bộ archive và so byte sau khi giải nén. Không có `.env` thật, dump, raw log, cache, build dư hoặc file ZIP lồng. |

**14 file gốc chỉnh sửa** gồm `README.md`, `frontend/src/{App.tsx,Health.tsx,ui.tsx,styles.css}`, `frontend/src/pages/{Account,Admin,History,Loans,Payment,Products}.tsx` và `frontend/public/illustrations/{welcome,login,products}.svg`. **File mới** gồm `frontend/src/Icons.tsx`, 4 Markdown Phase 7.8 và bộ ảnh/checksum trong `docs/evidence/phase7_8/`. Không xóa file gốc.

[Manifest 200 file baseline](evidence/phase7_8/SHA256_BASELINE.txt) · [Trước sửa](evidence/phase7_8/SHA256_PROTECTED_BEFORE.txt) · [Sau sửa](evidence/phase7_8/SHA256_PROTECTED_AFTER.txt) · [Hướng dẫn Windows/Gmail](HUONG_DAN_NGHIEM_THU_PHASE7_8.md).
