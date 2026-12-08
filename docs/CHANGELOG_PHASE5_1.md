# F168 · Phase 5.1 — Frontend Refinement & Bug Fixes

Baseline xác minh: nhánh `feature/phase5-frontend-integration`, HEAD `9ca4c835244ee5a2eb467211419e0195637efb5f`. Đối chiếu ZIP Ready For GitHub nhóm gửi. Nhánh có thêm ba tài liệu thiết kế, phiên bản hướng dẫn Windows khác và chỉnh khoảng trắng ở hai file. Dùng HEAD của nhánh để giữ các thay đổi đó.

| Mã | File/hàm chính | Bằng chứng kiểm thử native |
|---|---|---|
| UI-01 | `App.tsx` · Home | Guest ở `/`, CTA login/register, không gọi API gói |
| UI-02 | `App.tsx` · Layout/Gate | Menu gói theo phiên và chặn deep links Guest |
| UI-03 | `Account.tsx` · Login | Customer vào Khoản vay, Admin vào Quản trị, tiếp tục deep link phù hợp |
| UI-04 | `App.tsx`, `Products.tsx` | Link, logo, logout, 404 nhất quán. Admin xem và preview gói, không nộp |
| UI-05 | `formFields.tsx` · PasswordField | Toggle bằng chuột/bàn phím, không submit, giữ giá trị |
| UI-07 | `Admin.tsx` · EditProduct | Checkbox 3/6/12, mặc định 3/6, cảnh báo rỗng và gói cũ |
| UI-08 | `formats.ts` · percentToRate/rateToPercent | Chuyển đổi chuỗi Decimal và kiểm precision |
| UI-09 | `formFields.tsx` · VndField | Gõ/paste, sửa tại caret, gửi integer, bỏ preview cũ |
| UI-10 | `Admin.tsx` · EditProduct/ManageProducts | PATCH metadata giữ inactive, Bật/Tắt độc lập |
| UI-11 | `ui.tsx` · CustomerCode | Ba bảng Admin, hai UUID trùng prefix, mở/copy giá trị đầy đủ |
| UI-12 | `App.tsx` · Layout | Customer có link Hồ sơ trực tiếp |
| UI-13 | `Products.tsx` · Products | Danh sách card gọn, bỏ banner |
| UI-14 | `formats.ts` · day/stamp | Giờ Việt Nam có giây, kiểm date-only/invalid |
| BR-01 | Loan `schemas.py`, `loan_service.py`, SPEC | POST/PATCH và preview/apply 3/6/12, legacy, snapshot |
| BUG-01 | `auth.tsx`, `Products.tsx`, `Loans.tsx`, `ui.tsx` | Quay về sau approve/reject, kể cả bảng tải trước POST commit |

Branch đề xuất `feature/phase5-1-refinement` từ nhánh Phase 5. Commit đề xuất `fix: refine F168 frontend and restrict loan terms`.

Hai file hạ tầng build và khai báo npm chỉ nối test định dạng vào stage Node. Giữ package-lock, runtime và luồng OTP/Payment. Xem [kết quả từng mã và gate Windows](TEST_REPORT_PHASE5_1.md).
