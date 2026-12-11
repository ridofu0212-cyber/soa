# F168 · Hệ thống thiết kế Phase 7.8

## Hướng thị giác

Giao diện theo phong cách Premium Fintech / Modern Digital Banking. Màn hình 1366–1920 px dành chỗ cho số liệu và bảng khi trình diễn. Ở 390 px, các cụm nội dung xếp một cột, thanh điều hướng thu gọn được và bảng cuộn riêng trong vùng có thể lấy focus bằng bàn phím.

| Thành phần | Quyết định |
|---|---|
| Màu | Nền `#F4F7FB`, panel trắng, navy `#0B1830`, primary `#2563EB`, accent `#0D9488`. Các nhãn nhỏ trên nền sáng dùng màu đậm hơn. |
| Thứ bậc chữ | System UI hỗ trợ tiếng Việt. Heading trang khoảng 26–42 px. Dư nợ và số tiền kỳ có cỡ chữ lớn hơn phần mô tả. Bảng, OTP và tiền dùng chữ số dễ so hàng. |
| Khoảng cách | Khoảng cách cơ bản 8/12/16/24/32 px. Thẻ chính bo 16–20 px, control bo 9–10 px. Viền nhẹ đánh nhóm cho thẻ, form và bảng. |
| Trạng thái | Badge có chấm màu và nhãn chữ. Lỗi có thông báo và mã yêu cầu khi API trả ID. Loading giữ vai trò status. Trang trống chỉ dẫn bước tiếp theo khi có hành động liên quan. |
| Tương tác | Nút chính có min-height 44 px, focus ring 3 px, hover khoảng 150 ms. Chế độ giảm chuyển động tắt transition và spinner animation. OTP dùng một input kiểu chữ, có autofill và paste, giữ số 0 đầu. |
| Hình | SVG tài chính và icon được vẽ riêng cho Phase 7.8 và đi cùng source bàn giao. Ba đường dẫn `/illustrations/{welcome,login,products}.svg` và toàn bộ icon dùng tại chỗ. Asset minh họa để alt rỗng vì nội dung và thao tác nằm trong HTML. |

## Điều hướng và màn hình

| Màn hình | Bố cục và ưu tiên |
|---|---|
| Guest | Hero navy, minh họa thẻ/lịch trả góp, hai CTA. Ba điểm sử dụng và quy trình ngắn giải thích những chức năng sẵn có. |
| Login, Register, Verify | Form nền trắng ở trái, minh họa ở phải. Mobile giữ form trước. Verify giữ một ô 6 chữ số, hướng dẫn kiểm hộp thư và hiển thị countdown gốc. |
| Customer | Sidebar navy và topbar vai trò, Hồ sơ và Đăng xuất. Mobile chuyển sidebar thành thanh có một cụm link duy nhất. Mặc định mở để vào nhanh các trang demo, nút hỗ trợ thu gọn và mở bằng bàn phím. |
| Gói vay và chi tiết | Banner ngang nhỏ. Thẻ lấy số lãi suất làm điểm đọc chính. Trang chi tiết tách điều kiện gói và form, sau đó đặt lịch và tổng gốc/lãi/tổng của Loan Service bên dưới. |
| Khoản vay và đơn | Customer có thẻ từng khoản và bảng đơn. Admin giữ bảng nghiệp vụ. Tiến độ là tỷ lệ gốc đã trả tính từ gốc ban đầu và dư gốc của đúng khoản, kẹp trong 0–100% và có guard khi gốc bằng 0. Không gom dữ liệu của nhiều trang. |
| Chi tiết khoản | Tóm tắt tài chính nền navy, tiến độ, trạng thái và bảng kỳ. Tiền đến hạn và ngày kỳ được nhấn. CTA lấy điều kiện `is_payable` trong DTO hiện hữu. |
| Thanh toán | Stepper hiển thị gửi OTP, xác minh, xác nhận và kết quả. Thẻ kỳ tách tổng/gốc/lãi, ghi rõ “Thanh toán mô phỏng”. Nhãn kết quả dùng nguyên trạng thái máy chủ. |
| Lịch sử và chi tiết giao dịch | Bảng giữ cột thời gian, số tiền và trạng thái. Chi tiết tách thẻ số tiền và panel thông tin với thời gian, UUID và mã lỗi khi có. |
| Hồ sơ | Header tài khoản có initials, form 5 trường có độ rộng đọc tốt. Email readonly, trường tùy chọn giữ cách lưu null sẵn có. |
| Admin | Sidebar theo vai và menu riêng cho bốn mục nghiệp vụ. Máy nhỏ dùng dải tab. Giữ bảng và các hành động tạo, sửa, bật/tắt, tra mã KH/UUID. |
| Trạng thái, 404 | Ba thẻ health cùng nhãn thật, nút kiểm tra lại và Swagger. 404 có đích quay về phù hợp vai. |

Ảnh từ bản chạy qua Gateway và dữ liệu PostgreSQL synthetic nằm trong [danh mục ảnh](evidence/phase7_8/README.md). Chỉ minh họa dùng hình vector. Dữ liệu hiển thị trong app vẫn do API cung cấp.
