# F168 · Báo cáo kiểm thử Phase 5.1

Ngày 05/12/2026. Baseline xác minh trực tiếp tại GitHub, nhánh `feature/phase5-frontend-integration`, commit `9ca4c835244ee5a2eb467211419e0195637efb5f`, đối chiếu ZIP do nhóm gửi. Bản refinement theo **SPEC v1.2.1**. Kết quả Phase 5 trên Windows do nhóm cung cấp được bổ sung riêng ở [TEST_REPORT_PHASE5.md](TEST_REPORT_PHASE5.md).

## Nghiệm thu Windows do nhóm cung cấp

Windows Docker Desktop chạy runner Phase 5.1 và báo **168/168 Pytest**, **21/21 nhóm PASS**, `FAIL=0 SKIP=0 BLOCKED=0`. Dòng cuối chỉ rõ checklist trình duyệt Windows là bước riêng.

Ảnh nhóm kiểm cho thấy Guest Welcome, danh sách Gói vay sau login Customer, link Hồ sơ trực tiếp, Admin còn menu Gói vay, mã KH mở được UUID, dấu thời gian có giây. Phạm vi ảnh này chưa đủ để xác nhận toàn bộ checklist UI Windows. Kết quả tự động Windows và kết quả native/SMTP capture của Work là hai lượt riêng. Kết quả phục hồi Gateway và nghiệm thu Windows ở bản kế tiếp được lưu trong [TEST_REPORT_PHASE5_2.md](TEST_REPORT_PHASE5_2.md).

## Môi trường và kết quả

| Lượt Work | Môi trường, lệnh và phạm vi | Kết quả |
|---|---|---|
| Build frontend | Node 22.16.0, npm 10.9.2. `npm ci --prefer-offline --no-audit --no-fund`, `npm run test:formats`, `npm run build` (TypeScript, Vite và Swagger assets) | Build PASS, 4/4 test Node PASS |
| Hồi quy | Python 3.13.5, 3 PostgreSQL 16.11, Uvicorn, Nginx 1.28.0 native, HTTPX. `python -m pytest -q -p no:cacheprovider` cho các target Phase 5 | 146/146 gồm User 35, Loan 34, Payment 34, Gateway 34, frontend delivery 9 |
| BR-01 | Thêm **Loan** `tests/test_phase5_1_terms.py` với `F168_PHASE51_ISOLATED=1`, qua Gateway thật và audit PostgreSQL | 22/22. Tổng Pytest **168/168** |
| Chromium | `python tests/browser_phase5.py` với Playwright sẵn có, viewport 1390 và 390. Ba service thật, SMTP capture test-only. | PASS · Guest, Customer và Admin. Chromium 158.0.8127.88 |
| Compose và Windows runner | Compose standalone 2.39.4 `config -q` và `config --services` với cả hai override, PowerShell 7.5.2 Linux parse và diễn tập CLI giả trả 5.7.1 | 7 service. CLI giả kiểm Phase51 (168/21 kỳ vọng), Phase3/4/5 và Gmail. Kiểm exit 1 khi ép test lỗi, exit 2 khi thiếu CLI; không dùng các kết quả giả để chốt Windows |

Bản source khi giải nén đã chạy lại 168 Pytest, 4 test Node và Chromium. Giữ 146 ca hồi quy. Không xóa hoặc giảm coverage. Kịch bản browser Phase 5 được mở rộng và cập nhật tương ứng với welcome, hồ sơ trực tiếp và các trường form đã chốt. Test Node dùng công cụ có sẵn trong Node 22 và chạy ở stage build Node của Gateway, không thêm dependency.

## Bằng chứng theo mã

| Mã | Kỳ vọng và bằng chứng | Work |
|---|---|---|
| UI-01 | Guest thấy Chào mừng, CTA và link trạng thái. Ghi nhận request của Chromium từ lần load đầu; không có GET danh sách gói. | PASS |
| UI-02 | Guest vào cả danh sách/chi tiết qua deep link được đưa tới login. Cả Customer và Admin có menu Gói vay sau login. | PASS |
| UI-03 | Customer vào Khoản vay của tôi, Admin vào Quản trị. Deep link gói đã yêu cầu được tiếp tục sau login. | PASS |
| UI-04 | Admin mở gói ACTIVE và preview thật, không có nút nộp. Logout về Guest, deep link khoản vay yêu cầu đăng nhập lại. Ba API gói/preview vẫn public. | PASS |
| UI-05 | Chromium ở login và register, Space/Enter đổi trạng thái mắt, giữ giá trị và focus ở nút. Mặc định type=password. | PASS |
| UI-07 | Checkbox mặc định 3/6, bỏ cả hai báo lỗi, lưu [3,12] theo thứ tự tăng. Form sửa tick đúng. Gói legacy cảnh báo và cần lựa chọn lại rõ ràng. | PASS |
| UI-08 | Node kiểm chuỗi thập phân và dữ liệu mơ hồ. Browser gửi 12 → "0.12", 8 → "0.08", 0 → "0", 12,3456 → "0.123456"; mở lại và lưu giữ chuỗi. Precision dư bị chặn. | PASS |
| UI-09 | Gõ/paste, kiểm số nhóm nghìn, dấu thập phân sai, xóa cạnh dấu nhóm, caret, số an toàn. Theo dõi request gửi số nguyên; thay amount hủy preview và nút nộp cũ. | PASS |
| UI-10 | Gói mới có tick kích hoạt. Sửa gói inactive gửi PATCH không có `is_active`, backend giữ false. Bật/Tắt phản ánh trong danh sách public. | PASS |
| UI-11 | Cùng một user cho cùng mã ở Đơn/Khoản vay/Giao dịch. Fixture có hai UUID chung prefix. Mở bằng keyboard, copy đúng UUID đầy đủ của row, thử cả chọn UUID khi clipboard bị từ chối. | PASS |
| UI-12 | Link Hồ sơ của tôi trực tiếp. API xác nhận cập nhật phone và xóa thành null. Admin không thấy link. | PASS |
| UI-13 | Trang authenticated chỉ có tiêu đề, mô tả, card và trạng thái tải. Kiểm mobile không tràn ngang toàn trang. | PASS |
| UI-14 | Kiểm timestamp số có giây, chuyển qua nửa đêm ở Việt Nam và date-only không đổi ngày. Browser đối chiếu giờ giao dịch từ API. | PASS |
| BR-01 | POST/PATCH hợp lệ cho [3], [6,12], [3,6,12]; 422 cho 10 nhóm input sai, DB không đổi. Term 5/24 trên legacy hoặc 12 ngoài gói trả preview 400 và application 201 REJECTED, chỉ thêm đơn. Kiểu sai/âm/0 trả 422. Khoản legacy 5 kỳ và snapshot giữ nguyên sau sửa gói, settle kỳ cũ thành công. | PASS |
| BUG-01 | Tái hiện baseline khi GET dashboard chạy trước POST hoàn tất. Sau sửa, browser giữ rồi thả một POST thật, danh sách tự đọc lại dù trang cũ đã mở. Hai ca thông thường APPROVED/REJECTED kiểm trở về dashboard và double click chỉ phát một POST. | PASS |

Payment giữ nguyên luồng. Chromium dùng OTP capture để thanh toán hai kỳ. Lượt thứ nhất bỏ response HTTP sau khi backend commit rồi gửi lại cùng key/JSON. Lượt thứ hai reload sau khi mất response, chỉ GET lại trạng thái. Audit DB xác nhận hai giao dịch SUCCESS cho hai kỳ, tổng 2.230.000 đồng, đúng hai settlement operation và dư gốc từ 12 triệu còn 10 triệu đồng.

**Ảnh Chromium.** [Trang gói trước tinh chỉnh](evidence/F168_Phase5_Goi_vay.png) · [Guest sau tinh chỉnh](evidence/F168_Phase5_1_Chao_mung.png) · [Form Admin mobile](evidence/F168_Phase5_1_Form_Admin.png) · [Khoản vay sau hai kỳ](evidence/F168_Phase5_1_Khoan_vay.png).

## Phát hiện và điều chỉnh khi kiểm thử

- BUG-01 được tái hiện với thứ tự GET trước POST. Điều này chứng minh tình huống race trong baseline, không khẳng định đây là nguyên nhân duy nhất của mọi quan sát Windows. Dùng revision theo Customer cập nhật sau POST 201, kể cả REJECTED. Hai nút tải lại vẫn riêng.
- Lượt TypeScript đầu phát hiện kiểu kết quả hook chưa rõ ở nhánh đang tải. Sửa return có `data/error/loading` tường minh. Ca BR-01 đầu vướng scope fixture GET; đổi sang module fixture chỉ cho test mới. Hai ca browser sửa kỳ vọng caret theo vị trí chữ số và chọn đúng ô 2 triệu, tránh nhầm với 12 triệu. Browser còn phát hiện điều hướng logout tranh với redirect của Gate. Layout ưu tiên về Welcome khi người dùng chủ động đăng xuất.
- Gói legacy đã được kiểm với fixtures trong PostgreSQL riêng. Work không kiểm trực tiếp các volume demo của nhóm. [Có truy vấn chỉ đọc để nhóm tự tra](HUONG_DAN_TEST_PHASE5_1.md#kiểm-gói-cũ-khi-dùng-lại-dữ-liệu-demo).
- Sự cố SMTP demo được nhóm báo ở Phase 5: TCP/TLS/EHLO đạt, AUTH trả SMTPServerDisconnected. Sau cập nhật cấu hình và recreate, thanh toán thành công. Chưa có bằng chứng xác định nguyên nhân gốc. Kiểm đúng cặp sender/App Password và biến shell ghi đè `.env` trước khi recreate. Việc thu hồi bí mật đã lộ và xoay secret do nhóm thực hiện riêng.

## Giới hạn môi trường trong lượt Work Phase 5.1

Docker Engine từ chối socket trong Work khi thử `up --build -d --wait`. Work chưa chạy PowerShell 5.1/7 trên Windows hoặc Gmail thật cho Phase 5.1. Kết quả Windows do nhóm chạy được ghi phía trên. Lượt Gmail SMTP capture và bằng chứng Windows/Gmail của Phase 5 được ghi riêng.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5_1.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_phase5_demo.ps1
```

Gate tự động kỳ vọng 168 Pytest, 21 nhóm, exit 0. Exit 1 có FAIL, exit 2 có SKIP/BLOCKED. Sau đó làm [checklist UI ngắn](HUONG_DAN_TEST_PHASE5_1.md#kiểm-ui-ngắn). Gate tự động Windows đạt theo xác nhận của nhóm; checklist UI có bằng chứng một phần.
