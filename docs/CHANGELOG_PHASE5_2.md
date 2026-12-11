# F168 · Phase 5.2 — Visual Enhancement & Customer Profile

Baseline: ZIP Phase 5.1 đã bàn giao, SHA-256 `6510796ae401154d5c299a65970964c63231c7f6379908b642d7e4e4ff3fb5e7`, trùng byte với file nhóm đính kèm. Phát triển từ ZIP. Trạng thái nhánh Phase 5.1 trên Git chưa được nhóm xác nhận.

| Mã | File chính | Tiêu chí kiểm |
|---|---|---|
| UI-16 | `pages/Account.tsx`, `login.svg`, CSS | Login hai cột, form ưu tiên trên mobile, ảnh local, toggle và deep link |
| UI-17 | `pages/Products.tsx`, `products.svg`, CSS | Banner nhỏ có ảnh, card ngay dưới, vai Customer/Admin giữ quyền cũ |
| UI-18 | `App.tsx`, `welcome.svg`, CSS | Guest có minh họa, hai CTA, không fetch danh sách gói |
| UI-19 | `pages/Account.tsx`, `types.ts`, CSS | Hồ sơ năm trường, email chỉ đọc, lưu/F5/xóa các giá trị tùy chọn |
| BR-02 | User `models.py`, `schemas.py`, `services/auth_service.py` | DATE + VARCHAR(255), validation, null/absent, quyền và lỗi giữ chuẩn |
| DB-01 | User `database.py`, test PostgreSQL, hướng dẫn backup | Fresh, legacy, upgrade lặp, cột thiếu một phần, xung đột và rollback |
| BR-03 | Test User/Chromium, docs | Register 3 trường, OTP, đăng nhập và vay khi hồ sơ tùy chọn còn trống |

Các SVG tự vẽ cho F168, kèm trong `frontend/public/illustrations`, không dùng font/logo/ảnh nguồn ngoài. Metadata giữ bốn bảng User. Khóa giao dịch PostgreSQL đặt trước `create_all` để hai lần startup đồng thời chạy tuần tự, kiểm tra actual schema rồi thêm cột còn thiếu. Bản bổ sung giữ kiến trúc, dependency, role và nghiệp vụ tài chính.

Nhánh đề xuất `feature/phase5-2-visual-profile`, commit `feat: enhance F168 visuals and customer profile`. Đối chiếu nhánh nhóm và review diff tích lũy nếu Phase 5.1 chưa đưa lên Git.

## Bổ sung nghiệm thu Windows sau bàn giao

Nhóm thay riêng `scripts/acceptance.ps1` để chờ health User/Loan qua Gateway HTTP 200 trước C4/C5, sau khi container đã Healthy. ZIP Windows tích lũy giữ code và test. Lượt chính thức 209 Pytest, 24 nhóm, 7 Healthy. Lượt FAIL ban đầu và việc giữ dữ liệu sau nâng cấp ghi ở [báo cáo Phase 5.2](TEST_REPORT_PHASE5_2.md).
