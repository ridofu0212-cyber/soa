# F168 — Hướng dẫn nghiệm thu Phase 5 trên Windows

**Đối tượng:** thành viên nhóm kiểm thử độc lập.
**Phạm vi:** Frontend Integration trên source tích lũy Phase 1–5, theo [PROJECT_SPEC.md v1.2](PROJECT_SPEC.md).
**Trạng thái tại thời điểm bàn giao:** Work đã báo 146/146 Pytest PASS trên Linux native và kiểm thử Chromium desktop/mobile; nghiệm thu Windows và demo UI của nhóm còn chờ kết quả. Đây là hướng dẫn kiểm thử, không phải báo cáo PASS của người thực hiện.

## 1. Chuẩn bị

- Windows, Git, PowerShell, Docker Desktop đang chạy **Linux containers**; Docker Compose major ≥ 2 và hỗ trợ `up --wait` (đã dùng 5.7.1 ở các phase trước).
- Có kết nối mạng để tải image/dependency, đủ dung lượng Docker; trình duyệt Chrome hoặc Edge.
- Một hộp thư Customer mà bạn kiểm soát để nhận OTP; tài khoản Gmail gửi có App Password hợp lệ nếu kiểm thử thanh toán thật.
- Không cần cài Python, Node.js hoặc PostgreSQL riêng trên Windows.

Mở PowerShell và clone branch Phase 5 vào thư mục mới (sau khi người phụ trách đã push branch):

```powershell
git clone --branch feature/phase5-frontend-integration https://github.com/ridofu0212-cyber/soa.git F168-Phase5-Test
cd F168-Phase5-Test
git rev-parse --short HEAD
docker version
docker compose version --short
```

Nếu nhóm thông báo branch khác, thay tên branch bằng tên đó. Nếu đã có clone chứa công việc riêng, ưu tiên clone mới thay vì reset hoặc ghi đè code. Ghi lại commit hash để báo cáo đúng phiên bản. Đứng ở thư mục có `docker-compose.yml` và `scripts/`.

## 2. Gate A — Nghiệm thu tự động

Chạy nguyên lệnh:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5.ps1
```

Script tự tạo Compose project/volume riêng, cổng loopback trống, secret và fixtures tạm; build, đợi 7/7 Healthy, seed lặp, kiểm API và static/deep link, chạy regression và dọn đúng project test. **Không cần tạo `.env`, Gmail, seed tay hoặc Swagger ở bước này.** Không cần dừng stack cũ chỉ để chạy runner.

Kết quả kỳ vọng:

```text
Pytest passed: 146
Groups: PASS=20 FAIL=0 SKIP=0 BLOCKED=0
```

| Nhóm Pytest | Số ca kỳ vọng |
|---|---:|
| User | 35 |
| Loan (core, HTTP, outage) | 34 |
| Payment (core, HTTP, outage) | 34 |
| Gateway | 34 |
| Frontend delivery | 9 |
| **Tổng** | **146** |

Exit code `0` là đạt tất cả nhóm; `1` có FAIL; `2` có BLOCKED/SKIP. Gửi cả bảng tổng hợp nếu có lỗi, không chỉ dòng cuối. 146 là số Pytest; bài kiểm thử Chromium của Work là bằng chứng riêng, không mặc nhiên đã chạy trên máy Windows bởi runner này.

## 3. Gate B — Dựng demo giao diện

### 3.1. Tạo cấu hình riêng

Chỉ thực hiện sau Gate A (hoặc báo lỗi Gate A trước). Nếu chưa có `.env` trong clone mới:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\init-env.ps1
notepad .env
```

Nếu `.env` đã tồn tại, chỉ mở để kiểm tra; script init không ghi đè. Script sinh ngẫu nhiên ba mật khẩu DB và JWT/Internal secret. Giữ chúng nguyên vẹn khi dùng lại volume.

Điền sáu biến sau trong `.env` cục bộ. Các giá trị dưới đây là mô tả, **không dán nguyên văn làm credential**.

| Biến | Điền gì |
|---|---|
| `ADMIN_EMAIL` | Email Admin demo, khác email Customer |
| `ADMIN_PASSWORD` | Mật khẩu Admin demo riêng, ít nhất 8 ký tự |
| `DEMO_CUSTOMER_EMAIL` | Email Customer bạn mở được để nhận OTP |
| `DEMO_CUSTOMER_PASSWORD` | Mật khẩu Customer demo riêng, ít nhất 8 ký tự |
| `SMTP_USERNAME` | Địa chỉ Gmail dùng để gửi thư |
| `SMTP_APP_PASSWORD` | App Password Gmail hợp lệ, bỏ khoảng trắng phân nhóm |

Giữ cấu hình `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=465`, `SMTP_TIMEOUT_SECONDS=10`, `MAX_ACTIVE_LOANS=1`. Gmail App Password tạo tại <https://myaccount.google.com/apppasswords> trên tài khoản đã bật xác minh hai bước và cho phép tạo App Password. Nếu chưa có quyền dùng Gmail gửi, báo BLOCKED cho phần thanh toán thật; không dùng OTP giả để đánh dấu Gmail PASS.

Không commit `.env`, không gửi App Password, JWT, OTP, mật khẩu hay internal token vào nhóm chat. Dùng credential thử nghiệm mới, không tái sử dụng secret từng lộ. `.env.example` là template an toàn được commit.

### 3.2. Khởi động

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_phase5_demo.ps1
```

Kỳ vọng `Demo ready at http://localhost:8085 (project f168_demo_phase5)`.

Mở <http://localhost:8085>. Script tự tạo Admin, Customer đã verified, hai gói vay và khoản vay demo 12.000.000 đồng / 12 tháng / lãi suất năm 12%, ít nhất hai kỳ đến hạn khi tạo dữ liệu mới. Không cần tự đăng ký hay chỉnh DB. Nếu cổng 8085 bận, dùng `-Port 18085` và mở cổng tương ứng. Khi cần dữ liệu sạch, dùng một project demo khác thay vì xóa dữ liệu hiện có:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_phase5_demo.ps1 -Project f168_demo_review -Port 18085
```

Dùng đúng project, cổng và `.env` ở các lượt sau. Seed chạy lặp giữ nguyên dư nợ, các kỳ đã trả và thông tin tài khoản hiện có.

## 4. Checklist UI ngắn — Customer và Admin

Thực hiện trên dữ liệu demo mới để có số tiền kỳ vọng bên dưới. Nếu đã thanh toán trước đó, ghi số dư thực tế trước/sau và không thanh toán lại kỳ đã PAID.

| ID | Thao tác | Kỳ vọng | Actual |
|---|---|---|---|
| UI-01 | Mở website, đăng nhập Customer bằng thông tin `DEMO_CUSTOMER_*` | Vào được giao diện Customer | Chưa chạy |
| UI-02 | Khoản vay của tôi → Xem khoản vay | Dư gốc 12.000.000 đồng, 12 kỳ, có kỳ đến hạn | Chưa chạy |
| UI-03 | Chọn Thanh toán kỳ 1, gửi mã, mở Gmail (kiểm Spam nếu cần), nhập OTP 6 số trong 5 phút và nhấn Xác minh mã | OTP thật được chấp nhận | Chưa chạy |
| UI-04 | Nhấn Xác nhận trả tiền theo số tiền hiển thị | Giao dịch Thành công; kỳ đầu trả 1.120.000 đồng trên fixture mới | Chưa chạy |
| UI-05 | Xem giao dịch/Lịch sử thanh toán, quay lại khoản vay | Một giao dịch thành công; kỳ 1 Đã trả; dư gốc còn 11.000.000 đồng | Chưa chạy |
| UI-06 | F5 trang lịch sử và chi tiết khoản vay | Số giao dịch, kỳ PAID và dư nợ không đổi | Chưa chạy |
| UI-07 | Đăng xuất, đăng nhập Admin bằng `ADMIN_*`; vào Quản trị → Khoản vay và Giao dịch | Admin thấy khoản vay, kỳ và giao dịch vừa ghi | Chưa chạy |

Kỳ đầu của fixture mới: 1.000.000 đồng gốc + 120.000 đồng lãi = 1.120.000 đồng. Dư gốc chỉ giảm 1.000.000 đồng, không trừ cả tiền lãi. Đây là thanh toán mô phỏng nghiệp vụ đồ án, không chuyển tiền ngân hàng thật.

**Nếu kết quả thanh toán chưa rõ:** không bấm tạo yêu cầu mới liên tục. Khi trang vẫn mở, dùng **Gửi lại cùng giao dịch** (nếu hiện); nếu đã reload, dùng **Cập nhật trạng thái** hoặc **Lịch sử thanh toán**. Không chủ động gây timeout trên demo để làm ca retry. Work đã kiểm thử retry cùng key/payload và reload trong Chromium; bằng chứng đó ghi riêng trong báo cáo Phase 5. Báo người phụ trách nếu còn PENDING/Cần đối soát.

Kiểm tra mở rộng nếu còn thời gian: preview 12 triệu/12 tháng/12% có tổng lãi 780.000 đồng, tổng trả 12.780.000 đồng; sửa hồ sơ; Admin tạo gói thử rồi tắt/bật; thu nhỏ cửa sổ để xem mobile; mở `/he-thong` để kiểm tra health và Swagger. Không bắt buộc lặp lại toàn bộ API tay.

## 5. Nếu gặp lỗi

| Hiện tượng | Xử lý |
|---|---|
| BLOCKED Docker | Mở Docker Desktop, kiểm tra `docker version --format '{{.Server.Os}}'` trả `linux`, `docker compose version --short` và `docker compose up --help` có `--wait`. |
| Cổng demo bận | Chạy lại script demo với `-Port 18085`. |
| Build/health lỗi | Gửi bảng runner và thông báo lỗi đã che secret. Với demo mặc định, xem `docker compose -p f168_demo_phase5 -f docker-compose.yml -f scripts/compose.phase5-demo.yml logs --tail 50` (lọc thông tin nhạy cảm trước khi chia sẻ). |
| Seed báo conflict | Kiểm tra `.env` và project. Seed không tự đổi mật khẩu của account cũ; tạo project demo mới nếu cần dữ liệu sạch. |
| Không nhận OTP / SMTP lỗi | Kiểm Gmail gửi, App Password, đúng hộp thư Customer, mạng, Spam. Chờ cooldown tối thiểu 60 giây trước khi xin mã lại; quota tính chung các kỳ. |
| 401 / 403 | Đăng nhập lại đúng vai; kiểm thông tin đăng nhập, mã lỗi và request ID. |
| 503 / chưa rõ kết quả thanh toán | Kiểm `/he-thong`, ghi request ID; tra lịch sử trước khi thử lại. Không tự sửa DB hoặc xóa volume. |

Không dùng `docker system prune`, không xóa volume hoặc sửa source để ép test PASS. Nếu cần sửa code, báo người phụ trách, ghi commit và chạy lại.

## 6. Gửi kết quả cho nhóm

Chỉ cần gửi bảng Terminal đầy đủ của Gate A và kết quả Gate B theo mẫu (điền theo thực tế):

```text
Nghiệm thu Phase 5 — Windows
Ngày/giờ:
Branch / commit:
Docker Compose:
Gate A — Pytest: .../146
Groups: PASS=... FAIL=... SKIP=... BLOCKED=...
Gate B — Demo URL / project:
UI-01 Customer login: PASS/FAIL/BLOCKED
UI-02 Khoản vay: PASS/FAIL/BLOCKED
UI-03 Gmail OTP: PASS/FAIL/BLOCKED
UI-04 Thanh toán: PASS/FAIL/BLOCKED
UI-05 History/dư nợ: PASS/FAIL/BLOCKED
UI-06 Reload: PASS/FAIL/BLOCKED
UI-07 Admin: PASS/FAIL/BLOCKED
Dư gốc trước/sau:
Lỗi (nếu có): bước, mã lỗi, request ID
Kết luận: PASS / FAIL / BLOCKED / chưa chạy đủ
```

Kèm tối đa vài ảnh: khoản vay sau thanh toán, lịch sử và màn Admin. Che email riêng, mã OTP, token, mật khẩu, App Password và thông tin nhạy cảm. Không gửi file `.env`. Chỉ đề nghị chốt Phase 5 khi Gate A đạt và checklist UI cần thiết có bằng chứng; nếu chưa nhận Gmail thật ở UI, ghi rõ phần chưa kiểm chứng (Gmail backend đã được nghiệm thu Phase 2/4).

## 7. Dừng demo sau khi test

Tại thư mục repo, với project mặc định:

```powershell
docker compose -p f168_demo_phase5 -f docker-compose.yml -f scripts/compose.phase5-demo.yml down
```

Lệnh giữ volume. Nếu dùng project/cổng khác, thay đúng tên project; khi cần chạy lại demo dùng cùng `.env` và tham số. Không thêm `--volumes` hoặc `-v`. Gate A tự cleanup project test ngẫu nhiên.

## Tài liệu tham chiếu trong repo

- [README](../README.md): thiết lập môi trường và demo.
- [TEST_REPORT_PHASE5.md](TEST_REPORT_PHASE5.md): kết quả Work, API mapping, phạm vi kiểm thử Chromium và giới hạn Windows.
- [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md): quality gates và lộ trình 7 phase.
- [CODE_WALKTHROUGH.md](CODE_WALKTHROUGH.md): đọc source theo vai A/B.
- [TEST_REPORT_PHASE4.md](TEST_REPORT_PHASE4.md): nghiệm thu backend và Gmail thật trước đó.

Sau khi gửi kết quả, dừng ở Phase 5; không triển khai Phase 6 hoặc thay đổi SPEC nếu nhóm chưa thống nhất.
