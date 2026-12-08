# F168 · Kiến trúc Microservices

![Kiến trúc F168](diagrams/architecture.svg)

## Topology và ranh giới

```mermaid
flowchart TD
    B["Trình duyệt · React / TS"]
    M["Gmail SMTP · SSL 465"]
    subgraph D["Docker Compose · 7 container"]
      G["Nginx · SPA và gateway :8080"]
      U["User · FastAPI :8000"]
      L["Loan · FastAPI :8000"]
      P["Payment · FastAPI :8000"]
      UD[("User DB · 4 bảng")]
      LD[("Loan DB · 5 bảng")]
      PD[("Payment DB · 3 bảng")]
      G --> U & L & P
      U --> UD
      L --> LD
      P --> PD
      L -->|"Kiểm tra xác minh"| U
      P -->|"Email đã xác minh"| U
      P -->|"Đọc kỳ và settle"| L
    end
    B -->|"HTTP · loopback 8080 / demo 8085"| G
    U --> M
    P --> M
```

| Ranh giới | Source và hoạt động |
|---|---|
| Host → Gateway | `docker-compose.yml` publish **127.0.0.1:8080** mặc định; demo đặt **8085**. `infra/Dockerfile` cài theo lockfile, chạy Node test, build SPA/Swagger local rồi copy vào Nginx. |
| Gateway → API | Chia prefix trong `infra/nginx.conf`; upstream :8000 dùng tên service. Health ngoài là `/health/gateway` và `/health/{user,loan,payment}` theo tên. Gateway health tự trả 200; health từng FastAPI thực hiện SELECT 1; Postgres health dùng pg_isready. |
| Service → Service | Network `services`. HTTPX Sync timeout 5 s, truyền `X-Request-ID` và `X-Internal-Token`. Loan → User để xác minh tài khoản khi nộp đơn; Payment → User để lấy email đã xác minh và Payment → Loan để xác lập eligibility và settle. Nginx chặn prefix internal HTTP 403 và xóa header token nội bộ ở proxy. |
| Service → DB của mình | Mỗi DB chỉ tham gia `user-storage`, `loan-storage` hoặc `payment-storage`, là network internal; mỗi owner tham gia network tương ứng. PostgreSQL 16.11 :5432, ba volume riêng, không publish cổng DB/API. FK vật lý nằm trong DB owner. [ERD](ERD.md). |
| Service → Gmail | User gửi OTP đăng ký, Payment gửi OTP thanh toán. `SMTP_SSL` mặc định 465, credentials qua môi trường. Giao dịch DB đóng trước khi chờ SMTP. |
| Quan sát | Nginx giữ request ID đúng dạng UUID/hex hoặc tự cấp. Service trả ID trên response và envelope lỗi, truyền qua HTTPX. Log trạng thái/độ trễ và operation ID khi settle, không log payload bí mật. |

## 1 · Register, OTP, Login JWT

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Nginx
    participant U as User
    participant D as User DB
    participant M as Gmail
    B->>G: POST register
    G->>U: JSON email, name, password
    U->>D: Commit users, profile và OTP hash
    U->>M: SMTP gửi OTP
    U-->>B: Qua Gateway · 201 / lỗi SMTP
    B->>U: Qua Gateway · POST verify-email
    U->>D: Lock user, consume OTP và xác minh
    B->>U: Qua Gateway · login form
    U->>D: Kiểm ACTIVE, verified và password hash
    U-->>B: Qua Gateway · JWT HS256, 60 phút
```

User chuẩn hóa email trước khi lưu. Sau khi commit, nếu SMTP lỗi, User mở transaction riêng để vô hiệu challenge còn hiệu lực theo điều kiện hiện tại. Nhập sai OTP vẫn commit lượt thử. Profile dựa vào `sub` đã xác thực; email thuộc bảng `users`.

## 2 · Xét duyệt tự động và lịch trả góp

```mermaid
sequenceDiagram
    participant B as Browser
    participant L as Loan
    participant U as User
    participant D as Loan DB
    B->>L: Qua Gateway · POST loan-applications
    L->>U: Internal verification theo JWT sub
    U-->>L: ACTIVE và email_verified
    L->>D: Đọc gói và kiểm khoản ACTIVE
    alt Trượt policy
        L->>D: Commit đơn REJECTED
    else Đạt policy
        L->>D: Flush đơn, loan ACTIVE và lịch từ snapshot
        L->>D: Commit hoặc rollback toàn bộ
    end
    L-->>B: Qua Gateway · 201 với status đơn
```

Preview tính lịch nhưng không tạo bản ghi. Gốc chia đều, kỳ cuối bù phần dư, lãi theo dư gốc đầu kỳ. Nếu hai request cùng vượt qua precheck, partial unique index `uq_active_loan_per_user` vẫn chặn khoản ACTIVE thứ hai trong DB. Service rollback transaction thua và ghi đơn từ chối trong transaction mới.

## 3 · Payment OTP, vé và quyết toán

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Payment
    participant U as User
    participant L as Loan
    participant D as Payment DB
    B->>P: Qua Gateway · xin OTP
    P->>U: Đọc verified email
    P->>L: Đọc owner, số tiền và kỳ đến hạn
    P->>D: Lock theo user, commit OTP hash
    P->>P: Gửi OTP qua Gmail SMTP
    B->>P: Verify OTP
    P->>D: Consume OTP và cấp vé 5 phút
    B->>P: POST giao dịch với Idempotency-Key và vé
    P->>D: Lock vé, consume và commit PENDING
    P->>D: Ghi attempt STARTED và thả lock
    P->>L: Settle với operation_id ổn định
    L->>L: Lock loan rồi kỳ, commit PAID và snapshot
    L-->>P: 201 tạo mới hoặc 200 snapshot cũ
    P->>D: Cập nhật attempt và SUCCESS
    P-->>B: Qua Gateway · giao dịch và trạng thái
```

Payment hỏi User và Loan trước khi tạo OTP, rồi gửi Gmail **sau** commit OTP. Endpoint verify gọi lại User trước khi cấp vé. Request mới kiểm lại eligibility; retry đã có key hợp lệ đi theo giao dịch cũ ngay cả nếu vé đã dùng. `SUCCESS` lấy từ kết quả settle, trình duyệt đọc lại số dư từ Loan. Giá trị thanh toán được mô phỏng bằng giao dịch và bút toán trong F168.

## 4 · C5 khi mất phản hồi và thứ tự khóa

```mermaid
sequenceDiagram
    participant P as Payment
    participant D as Payment DB
    participant L as Loan
    participant Q as Loan DB
    P->>L: Settle với operation_id X
    L->>Q: Commit một thay đổi PAID và snapshot X
    L--xP: Response bị mất sau commit
    P->>D: UNKNOWN, có thể REQUIRES_RECONCILIATION
    P->>L: Retry hoặc reconcile với X
    L->>Q: Đọc snapshot X, xác minh cùng dữ liệu
    L-->>P: 200 và snapshot X
    P->>D: Thành công, giữ terminal trước kết quả muộn
```

```mermaid
flowchart TD
    A["C1 hai operation cùng kỳ"] --> L["Cùng row lock trên loan"]
    B["C2 hai kỳ của cùng loan"] --> L
    L --> K["Khóa row kỳ sau row loan"]
    K --> T["Kiểm lại owner, trạng thái, operation"]
    T --> S["Commit kỳ, dư nợ, snapshot"]
```

Hai DB commit độc lập. Một thời điểm Loan có thể đã PAID trong khi Payment còn PENDING hoặc REQUIRES_RECONCILIATION. Retry và `reconcile.py` dùng lại cùng operation để hội tụ về kết quả đã commit. Không có giao dịch ACID xuyên hai DB. Cùng operation/same payload trả snapshot; khác operation trên kỳ đã PAID bị 409; cùng operation nhưng khác dữ liệu bị 409. C1–C5 được đối chiếu trong [báo cáo Phase 6](TEST_REPORT_PHASE6.md).

## Hình dùng trong báo cáo hoặc slide

| Sơ đồ | SVG | PNG |
|---|---|---|
| Kiến trúc | [SVG](diagrams/architecture.svg) | [PNG](diagrams/architecture.png) |
| Register, OTP, JWT | [SVG](diagrams/sequence-auth.svg) | [PNG](diagrams/sequence-auth.png) |
| Xét duyệt và lịch | [SVG](diagrams/sequence-loan.svg) | [PNG](diagrams/sequence-loan.png) |
| Payment | [SVG](diagrams/sequence-payment.svg) | [PNG](diagrams/sequence-payment.png) |
| C5 recovery | [SVG](diagrams/sequence-recovery.svg) | [PNG](diagrams/sequence-recovery.png) |
| Khóa C1/C2 | [SVG](diagrams/lock-order.svg) | [PNG](diagrams/lock-order.png) |
