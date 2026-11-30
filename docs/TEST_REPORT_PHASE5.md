# F168 · Báo cáo kiểm thử Phase 5 — Frontend Integration

Ngày 30/11/2026. Phase 5 tích hợp sáu nhóm màn hình từ SPEC v1.2 trên API thật của cả ba service. Bản Phase 4 đã nghiệm thu trên Windows với 137/137 Pytest, 18/18 nhóm runner và 7/7 nhóm Gmail OTP Payment thật. [Nguồn bằng chứng do nhóm cung cấp](TEST_REPORT_PHASE4.md).

## Môi trường và lệnh đã chạy

| Hạng mục | Thiết lập và phép kiểm |
|---|---|
| Build | Node 22.16.0, npm 10.9.2. Chạy `npm ci --prefer-offline --no-audit --no-fund` và `npm run build` từ `frontend/`. Build gồm `tsc --noEmit`, Vite và copy Swagger static. Lockfile giữ nguyên. |
| Native | Python 3.13.5, ba PostgreSQL 16.11, Uvicorn, Nginx 1.28.0. Nginx trỏ service về loopback thay DNS Compose. Cùng static build, route Gateway và business code từ ZIP. |
| Browser | Chromium 158 headless qua Playwright có sẵn trong Work. `tests/browser_phase5.py` chạy desktop 1390 px và mobile 390 px, với API và DB thật. Hai luồng OTP lấy mã từ hộp thư capture chỉ bật trong test. Test mất phản hồi làm Payment/Loan commit thật, sau đó bỏ response ở biên trình duyệt. |
| Runner | PowerShell 7.5.2 trên Linux parse script. Diễn tập CLI giả trả phiên bản 5.7.1 và các nhánh exit 0/1/2. Đây là kiểm logic script. Compose standalone 2.39.4 đọc được cấu hình chính và overrides, liệt kê đủ 7 service. |

Work chạy `python -m pytest -q -p no:cacheprovider` với các target đã có của Phase 4 và target mới dưới đây, trên dữ liệu cô lập.

| Nhóm | Target | Actual |
|---|---|---:|
| User | User `tests` | 35 PASS |
| Loan | Loan foundation/schedule/transactions, live C1–C3 và User outage | 34 PASS |
| Payment | Payment foundation/core, live C4/C5, User và Loan outage | 34 PASS |
| Gateway | `tests/test_gateway.py` | 34 PASS |
| Frontend delivery | `tests/test_frontend_delivery.py` | 9 PASS |
| **Tổng** | **137 regression + 9 frontend delivery** | **146 PASS** |

Chín ca mới gồm bảy deep-link lấy lại HTML và script sau reload, một ca chặn API/internal/missing assets, một ca đăng nhập demo và kiểm hai gói seed, đúng một khoản vay, đúng một đơn, 12 kỳ và có ít nhất hai kỳ thanh toán được. User/Loan seed chạy hai lần, mỗi tài khoản demo/loan tạo đúng một lần. Cả 137 test nền giữ nguyên. Kết quả 146/146 và các ca Chromium đã chạy lại từ bản giải nén.

## Phạm vi browser

| Nhóm | Thao tác trên trình duyệt và quan sát |
|---|---|
| Authentication | Mobile đăng ký, thấy cooldown resend, mở verify từ link đăng nhập rồi thử resend trong cooldown nhận 429 từ User, mã sai hiển thị lỗi và mã yêu cầu, mã đúng xác minh rồi đăng nhập. Customer sửa phone rồi xóa về null; GET Profile xác nhận server đã lưu. Logout và phản hồi 401 đều xóa JWT. |
| Products & Application | Preview 12 triệu / 12 tháng nhận lịch 12 kỳ và 780.000 tiền lãi từ HTTP. UI hiển thị tổng 12.780.000 đồng. Customer mới nộp đơn được APPROVED. Customer đã có ACTIVE loan nhận REJECTED HTTP 201 cùng lý do. |
| My Loans | User mới thấy trạng thái trống. Customer demo vào chi tiết, thấy các kỳ đến hạn và số dư từ Loan. Bảng trên mobile không làm tràn chiều ngang toàn trang. |
| Payment | Xin mã thật qua Gateway và verify bằng mã capture. Hai kỳ được thanh toán trên dữ liệu mới. Lượt 1 mất phản hồi rồi gửi lại cùng UUID key và JSON, API replay HTTP 200. Lượt 2 mất phản hồi rồi reload; UI đọc lại kỳ và history, không phát POST thêm và không có vé trong sessionStorage. |
| History | Trang trống và trang có dữ liệu. Customer mở chi tiết giao dịch rồi reload deep link. Hai giao dịch SUCCESS có số tiền 1.120.000 và 1.110.000 đồng cho hai kỳ riêng. |
| Admin | Mobile login Admin, tạo gói với rate chuỗi Decimal, sửa tên, tắt rồi bật. Gói tắt còn trong danh sách Admin, biến mất ở public. Admin xem đơn, khoản vay, kỳ và giao dịch. Customer vào Quản trị bị chuyển về Khoản vay của tôi; Admin vào danh sách Customer chuyển về Quản trị. |
| Foundation | Từ trang trạng thái mở ba Swagger. Gateway vẫn trả JSON lỗi cho API sai và 403 cho internal. |

Ảnh Chromium trên dữ liệu test, không chứa OTP hoặc thông tin đăng nhập. [Danh sách gói vay](evidence/F168_Phase5_Goi_vay.png) · [Khoản vay sau hai kỳ đã trả](evidence/F168_Phase5_Khoan_vay.png).

**Audit DB sau browser.** Payment có hai transaction SUCCESS cho hai kỳ, tổng 2.230.000 đồng. Loan có đúng hai kỳ PAID và hai settlement operation, dư gốc từ 12 triệu còn 10 triệu. Tiền gốc giảm đúng một triệu mỗi kỳ. Chạy lại seed giữ nguyên dữ liệu. Số 146 chỉ tính Pytest. Chromium và audit ghi riêng.

**Lỗi và bản sửa.** Lượt native đầu chạy kiểm seed sau regression Admin tạo thêm một gói. Assertion đếm đúng hai gói seed thấy ba gói. Đã đưa bài kiểm tra seed về thời điểm trước regression ghi gói, giống thứ tự runner Windows. Chromium phát hiện nút gửi lại không gọi API ở đường vào verify trực tiếp. Bỏ phụ thuộc DOM query trong handler, đọc email từ state của form. Lượt kiểm lại đã nhận 429 đúng từ User.

## Ánh xạ API từ giao diện

Các route dưới đây có prefix `/api/v1`. GET danh sách dùng `limit/offset`, nhận `items/total/limit/offset`. Hành động Admin/Customer còn được service kiểm JWT và ownership.

| UI | Method và route | Dữ liệu chính / kết quả / vai |
|---|---|---|
| Đăng ký và xác minh | POST `/auth/register`, `/auth/verify-email`, `/auth/resend-verification` | Email, tên, mật khẩu khi đăng ký; verify dùng OTP chuỗi và `EMAIL_VERIFICATION`; 201 gửi mã, 200 verify. Public. |
| Đăng nhập, hồ sơ | POST `/auth/login`, GET/PATCH `/users/me` | OAuth2 form `username=email`, `password`; bearer token; PATCH chỉ `full_name/phone`. Login public, profile Customer. |
| Gói và preview | GET `/loan-products`, `/loan-products/{id}`; POST `/loan-products/{id}/preview` | Preview nhận amount nguyên VND và term, trả lịch dự kiến HTTP 200. Public. |
| Đơn và khoản vay | POST/GET `/loan-applications`; GET `/loan-applications/{id}`, `/loans`, `/loans/{id}`, `/loans/{id}/installments`, `/installments/{id}` | Tạo đơn Customer, truyền product ID, amount và term, nhận 201 APPROVED/REJECTED. List riêng Customer; detail Owner/Admin. |
| Thanh toán | POST `/payment-otp-requests`, `/payment-otp-verifications`, `/payment-transactions` | Xin theo installment ID, verify theo challenge ID/OTP/kỳ, tạo theo vé/kỳ và header UUID. 201 challenge/tạo giao dịch; 200 verify/replay. Customer. |
| Lịch sử | GET `/payment-transactions`, `/payment-transactions/{id}` | List Customer; detail Owner/Admin, amount, thời gian và trạng thái. |
| Quản trị | GET/POST `/admin/loan-products`; PATCH `/admin/loan-products/{id}`; GET `/admin/loan-applications`, `/admin/loans`, `/admin/payment-transactions` | Admin, rate là chuỗi Decimal. GET dùng hợp đồng phân trang hiện có. |

## Windows và Gmail

- **Windows Docker Desktop: chờ nhóm chạy.** Work gọi thử `up --build -d --wait`, hệ điều hành từ chối kết nối Docker socket. PowerShell 5.1/7 trên Windows chưa đo trực tiếp với ZIP này.
- **Gmail trong UI: chờ nhóm xác nhận nếu dùng ở lượt demo.** Lượt browser Work dùng SMTP capture test-only. Hai lượt Gmail thật của nhóm ở Phase 2 và 4 giữ giá trị nghiệm thu tương ứng.
- Chạy `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5.ps1` từ root. Sau khi kiểm 146 Pytest và 20 nhóm tự động, dùng `start_phase5_demo.ps1` rồi kiểm hai vai qua [checklist ngắn](../README.md#kiểm-tra-trình-duyệt-trên-windows). Báo cáo Phase 5 chưa ghi DONE kỹ thuật cho Windows.
- Cập nhật GitHub và thay secrets từng xuất hiện trong ảnh vẫn chờ nhóm xác nhận.

## File chính thêm hoặc sửa

| File | Vai trò |
|---|---|
| `frontend/src/{App,Health,auth,ui,main}.tsx`, `api.ts`, `types.ts`, `styles.css` | Routing, role gate, auth, native fetch, layout và trạng thái |
| `frontend/src/pages/{Account,Products,Loans,Payment,History,Admin}.tsx`, `frontend/index.html` | Sáu nhóm màn hình tiếng Việt |
| `services/{user_service,loan_service}/seed_demo.py`, Dockerfile tương ứng | Seed tách theo DB, giữ dữ liệu sau chạy lại |
| `.env.example`, `scripts/compose.phase5-demo.yml`, `start_phase5_demo.ps1`, `verify_phase5.ps1`, `acceptance.ps1` | Demo có volume riêng, runner tái sử dụng preflight Compose |
| `tests/{test_frontend_delivery,browser_phase5}.py`, User `tests/smtp_capture_phase5.py` | Kiểm HTTP static/seed và Chromium thật với mail capture cô lập |
| `README.md`, `docs/{IMPLEMENTATION_PLAN,CODE_WALKTHROUGH,TEST_REPORT_PHASE4,TEST_REPORT_PHASE5}.md` | Hướng dẫn nhóm, kết quả thực tế và đường đọc source |

Branch đề xuất `feature/phase5-frontend-integration` từ Phase 4 đã tích hợp. Commit đề xuất `feat: implement F168 Phase 5 frontend integration`.
