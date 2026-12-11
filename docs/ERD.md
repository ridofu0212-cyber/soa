# F168 · ERD 12 bảng

Mỗi hình thể hiện FK vật lý của một database. Mermaid chỉnh sửa được. Kiểu chi tiết, constraint tổ hợp, NULL, default và index ở [Data Dictionary](DATA_DICTIONARY.md).

## User DB

![ERD User](diagrams/erd-user.svg)

```mermaid
erDiagram
    users {
        uuid id PK
        varchar email UK
        varchar password_hash
        varchar role
        varchar status
        boolean email_verified
        timestamptz created_at
        timestamptz updated_at
    }
    user_profiles {
        uuid id PK
        uuid user_id FK, UK
        varchar full_name
        varchar phone
        date date_of_birth
        varchar address
        timestamptz updated_at
    }
    otp_codes {
        uuid id PK
        uuid user_id FK
        varchar purpose
        varchar otp_hash
        timestamptz expires_at
        integer attempts
        boolean consumed
        timestamptz created_at
    }
    refresh_tokens {
        uuid id PK
        uuid user_id FK
        varchar token_hash
        timestamptz expires_at
        timestamptz revoked_at
    }
    users ||--o| user_profiles : owns
    users ||--o{ otp_codes : owns
    users ||--o{ refresh_tokens : owns
```

## Loan DB

![ERD Loan](diagrams/erd-loan.svg)

```mermaid
erDiagram
    loan_products {
        uuid id PK
        varchar name
        bigint min_amount
        bigint max_amount
        numeric annual_interest_rate
        jsonb allowed_terms_months
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    loan_applications {
        uuid id PK
        uuid user_id
        uuid product_id FK
        bigint requested_amount
        integer term_months
        numeric annual_interest_rate_snapshot
        varchar status
        varchar rejection_code
        text rejection_reason
        timestamptz submitted_at
        timestamptz decided_at
    }
    loans {
        uuid id PK
        uuid application_id FK, UK
        uuid user_id
        uuid product_id FK
        bigint principal_amount
        numeric annual_interest_rate
        integer term_months
        date loan_start_date
        bigint outstanding_principal
        varchar status
        timestamptz created_at
    }
    installments {
        uuid id PK
        uuid loan_id FK
        integer installment_number
        date due_date
        bigint opening_principal
        bigint principal_due
        bigint interest_due
        bigint total_due
        bigint principal_paid
        bigint interest_paid
        varchar status
        timestamptz paid_at
    }
    settlement_operations {
        uuid id PK
        uuid operation_id UK
        uuid installment_id FK
        bigint amount
        varchar result_status
        jsonb result_snapshot
        timestamptz created_at
    }
    loan_products ||--o{ loan_applications : owns
    loan_products ||--o{ loans : owns
    loan_applications ||--o| loans : owns
    loans ||--o{ installments : owns
    installments ||--o{ settlement_operations : owns
```

## Payment DB

![ERD Payment](diagrams/erd-payment.svg)

```mermaid
erDiagram
    payment_otps {
        uuid id PK
        uuid user_id
        uuid installment_id
        varchar otp_hash
        timestamptz expires_at
        integer attempts
        boolean consumed
        timestamptz created_at
        uuid authorization_token UK
        timestamptz authorization_expires_at
    }
    payment_transactions {
        uuid id PK
        uuid user_id
        uuid loan_id
        uuid installment_id
        uuid operation_id UK
        varchar idempotency_key
        varchar request_fingerprint
        bigint amount
        varchar status
        varchar failure_code
        timestamptz created_at
        timestamptz updated_at
        timestamptz completed_at
    }
    payment_attempts {
        uuid id PK
        uuid transaction_id FK
        integer attempt_number
        varchar outcome
        text error_summary
        timestamptz created_at
    }
    payment_transactions ||--o{ payment_attempts : owns
```

## Quan hệ logic qua UUID

| Nguồn | Đích logic | Ranh giới |
|---|---|---|
| Loan applications/loans `user_id` | User `users.id` | JWT + internal verification. |
| Payment OTP/transactions `user_id` | User `users.id` | JWT + internal verified-email. |
| Payment OTP/transactions `installment_id` và transactions `loan_id` | Loan `installments.id` và `loans.id` | Đọc kỳ qua HTTP; Loan kiểm lại owner/amount khi settle. |
| Payment `operation_id` | Loan `settlement_operations.operation_id` | Stable UUID, fingerprint ở Payment, snapshot ở Loan, xử lý lại qua HTTP. |

Các liên hệ logic không có FK vật lý chéo DB. FK `settlement_operations.installment_id` là nhiều dòng về một kỳ ở cấp schema; row lock và kiểm trạng thái đảm bảo một settlement có hiệu lực. `uq_active_loan_per_user` unique theo user khi ACTIVE. Vé có hai cột nullable và phải cùng null hoặc cùng có giá trị khi OTP consumed.

Bản PNG để chèn báo cáo hoặc slide. [User DB](diagrams/erd-user.png) · [Loan DB](diagrams/erd-loan.png) · [Payment DB](diagrams/erd-payment.png).
