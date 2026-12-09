# F168 · Changelog Phase 7.8

Baseline là `F168_Final_Stable_UI_Baseline(1).zip`, SHA-256 `09cc7bc40c91fb34ee82531ce8e533f8db4e2ed60827bb722207357b4678a961`. Nhóm cho biết bản Final đã được push ở nhánh `feature/final-phase6-7`, commit `1e866f2`. Đợt này triển khai từ ZIP.

| File | Thay đổi trình bày |
|---|---|
| `frontend/src/App.tsx` | Hero Guest, lợi ích và quy trình. Header công khai, sidebar/topbar Customer và Admin, nút mobile disclosure. Phần route, Gate và điều hướng logout giữ logic gốc. |
| `frontend/src/pages/Account.tsx` | Login, Register và Verify dạng split. Phần hồ sơ có identity band, form 5 trường và chỉ báo đang tải. |
| `frontend/src/pages/Products.tsx` | Banner gọn, thẻ có lãi suất trọng tâm, tách điều kiện gói và form preview. Lịch và dữ liệu đơn đến từ API cũ. |
| `frontend/src/pages/Loans.tsx` | Thẻ khoản của Customer, tiến độ từ gốc thực, Loan detail rõ dư gốc và bảng kỳ. Admin vẫn dùng bảng. |
| `frontend/src/pages/Payment.tsx` | Tóm tắt kỳ và bước theo state, biểu diễn gốc/lãi/tổng. Gửi OTP, verify, pay, marker, retry/reload và xử lý response giữ nguyên. |
| `frontend/src/pages/History.tsx` | Bảng và empty state, chi tiết kết hợp thẻ số tiền với thời gian và định danh. |
| `frontend/src/pages/Admin.tsx` | Menu 4 mục theo query, bố cục bảng/form và trạng thái. Ràng buộc VND, lãi suất, kỳ hạn và thao tác Admin giữ nguyên. |
| `frontend/src/Health.tsx` | Thẻ service và Swagger, sử dụng đúng trạng thái từ các request health hiện hữu. |
| `frontend/src/ui.tsx` và `styles.css` | Thành phần trình bày và token. Giữ hook gọi tài nguyên, lock submit và countdown hiện hành. |
| `frontend/src/Icons.tsx` | Thêm icon local SVG, dùng chung để thống nhất kích thước và nét. |
| `frontend/public/illustrations/{welcome,login,products}.svg` | Vẽ lại SVG nguyên bản và giữ đường dẫn tĩnh cùng contract. |
| `README.md`, `docs/*PHASE7_8.md`, `docs/evidence/phase7_8/` | Hướng dẫn, thiết kế, báo cáo, đối chiếu và hình từ UI đang chạy. |

[Hash và phạm vi test](TEST_REPORT_PHASE7_8.md) · [Hướng dẫn Windows](HUONG_DAN_NGHIEM_THU_PHASE7_8.md).
