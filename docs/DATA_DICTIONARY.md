# F168 · Data Dictionary

Kiểu, ràng buộc, chỉ mục và mặc định SQL lấy từ catalog PostgreSQL 16.11 của bản chạy sạch. Mặc định ORM đọc từ `services/*/app/models.py`.

**SQL** là DEFAULT trong DDL, **ORM** là giá trị do SQLAlchemy điền khi ghi, **update** là onupdate ORM. Dấu — biểu thị không có giá trị mặc định explicit. Kiểu NULL của DB được đối chiếu riêng với validation API.

Tiền nguyên VND, lãi NUMERIC/Decimal, ngày DATE, timestamp TIMESTAMPTZ. Index PK/UQ được PostgreSQL tạo theo constraint tương ứng. Các FK hiện có không chỉ định cascade xóa.

## User DB · 4 bảng

### users

Định danh, hash mật khẩu và trạng thái xác minh.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `email` | `VARCHAR(255)` | NO | UQ | Email chuẩn hóa |
| `password_hash` | `VARCHAR(255)` | NO | — | Băm Argon2 |
| `role` | `VARCHAR(32)` | NO | — | Vai user |
| `status` | `VARCHAR(32)` | NO | — | Trạng thái vòng đời |
| `email_verified` | `BOOLEAN` | NO | SQL `false` | Cờ xác minh |
| `created_at` | `TIMESTAMPTZ` | NO | SQL `now()` | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NO | SQL `now()`, update `utc_now` | Lần cập nhật |

Ràng buộc PostgreSQL

- `ck_users_role` · `CHECK (role::text = ANY (ARRAY['CUSTOMER'::character varying, 'ADMIN'::character varying]::text[]))`
- `ck_users_status` · `CHECK (status::text = ANY (ARRAY['ACTIVE'::character varying, 'INACTIVE'::character varying]::text[]))`
- `uq_users_email` · `UNIQUE (email)`
- `users_pkey` · `PRIMARY KEY (id)`

### user_profiles

Hồ sơ 1–1 và hai cột tùy chọn v1.2.2.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `user_id` | `UUID` | NO | FK, UQ | UUID chủ tài khoản |
| `full_name` | `VARCHAR(150)` | NO | — | Họ tên |
| `phone` | `VARCHAR(20)` | YES | — | SĐT tùy chọn |
| `date_of_birth` | `DATE` | YES | — | Ngày sinh theo lịch |
| `address` | `VARCHAR(255)` | YES | — | Địa chỉ đã trim |
| `updated_at` | `TIMESTAMPTZ` | NO | SQL `now()`, update `utc_now` | Lần cập nhật |

Ràng buộc PostgreSQL

- `user_profiles_pkey` · `PRIMARY KEY (id)`
- `user_profiles_user_id_fkey` · `FOREIGN KEY (user_id) REFERENCES users(id)`
- `user_profiles_user_id_key` · `UNIQUE (user_id)`

### otp_codes

Challenge xác minh email và lượt thử.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `user_id` | `UUID` | NO | FK | UUID chủ tài khoản |
| `purpose` | `VARCHAR(32)` | NO | — | Mục đích thử thách |
| `otp_hash` | `VARCHAR(255)` | NO | — | Băm OTP |
| `expires_at` | `TIMESTAMPTZ` | NO | — | Thời điểm hết hạn |
| `attempts` | `INTEGER` | NO | SQL `0` | Số lượt sai |
| `consumed` | `BOOLEAN` | NO | SQL `false` | Mã đã dùng hoặc bị vô hiệu |
| `created_at` | `TIMESTAMPTZ` | NO | SQL `now()` | Thời điểm tạo |

Ràng buộc PostgreSQL

- `ck_otp_codes_attempts` · `CHECK (attempts >= 0)`
- `otp_codes_pkey` · `PRIMARY KEY (id)`
- `otp_codes_user_id_fkey` · `FOREIGN KEY (user_id) REFERENCES users(id)`

Index bổ sung

- `CREATE INDEX ix_otp_codes_user_purpose_created ON public.otp_codes USING btree (user_id, purpose, created_at)`

### refresh_tokens

Refresh token dự phòng theo ERD, chưa có flow trong v1.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `user_id` | `UUID` | NO | FK | UUID chủ tài khoản |
| `token_hash` | `VARCHAR(255)` | NO | — | Hash refresh dự phòng |
| `expires_at` | `TIMESTAMPTZ` | NO | — | Thời điểm hết hạn |
| `revoked_at` | `TIMESTAMPTZ` | YES | — | Thời điểm thu hồi |

Ràng buộc PostgreSQL

- `refresh_tokens_pkey` · `PRIMARY KEY (id)`
- `refresh_tokens_user_id_fkey` · `FOREIGN KEY (user_id) REFERENCES users(id)`

## Loan DB · 5 bảng

### loan_products

Gói vay, phạm vi gốc và lãi suất.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `name` | `VARCHAR(150)` | NO | — | Tên gói |
| `min_amount` | `BIGINT` | NO | — | Hạn mức dưới |
| `max_amount` | `BIGINT` | NO | — | Hạn mức trên |
| `annual_interest_rate` | `NUMERIC(10,6)` | NO | — | Tỷ lệ lãi năm |
| `allowed_terms_months` | `JSONB` | NO | — | Danh sách tháng |
| `is_active` | `BOOLEAN` | NO | SQL `true` | Gói đang mở |
| `created_at` | `TIMESTAMPTZ` | NO | SQL `now()` | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NO | SQL `now()`, update `utc_now` | Lần cập nhật |

Ràng buộc PostgreSQL

- `ck_product_amount_range` · `CHECK (min_amount > 0 AND max_amount >= min_amount)`
- `ck_product_rate` · `CHECK (annual_interest_rate >= 0::numeric AND annual_interest_rate < 10000::numeric)`
- `ck_product_terms` · `CHECK ( CASE WHEN jsonb_typeof(allowed_terms_months) = 'array'::text THEN jsonb_array_length(allowed_terms_months) > 0 AND NOT jsonb_path_exists(allowed_terms_months, '$[*]?(((@.type() != "number" \|\| @ < 1) \|\| @ != @.floor()) \|\| @ > 2147483647)'::jsonpath) ELSE false END)`
- `loan_products_pkey` · `PRIMARY KEY (id)`

### loan_applications

Đơn vay, kết quả xét duyệt và snapshot lãi.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `user_id` | `UUID` | NO | UUID logic | UUID chủ tài khoản |
| `product_id` | `UUID` | NO | FK | Gói vay |
| `requested_amount` | `BIGINT` | NO | — | Tiền xin vay |
| `term_months` | `INTEGER` | NO | — | Số kỳ theo tháng |
| `annual_interest_rate_snapshot` | `NUMERIC(10,6)` | NO | — | Lãi tại lúc nộp |
| `status` | `VARCHAR(32)` | NO | — | Trạng thái vòng đời |
| `rejection_code` | `VARCHAR(64)` | YES | — | Mã từ chối |
| `rejection_reason` | `TEXT` | YES | — | Diễn giải từ chối |
| `submitted_at` | `TIMESTAMPTZ` | NO | SQL `now()` | Thời điểm nộp |
| `decided_at` | `TIMESTAMPTZ` | YES | — | Thời điểm quyết định |

Ràng buộc PostgreSQL

- `ck_application_rate` · `CHECK (annual_interest_rate_snapshot >= 0::numeric AND annual_interest_rate_snapshot < 10000::numeric)`
- `ck_application_status` · `CHECK (status::text = ANY (ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying]::text[]))`
- `ck_application_terms` · `CHECK (requested_amount > 0 AND term_months > 0)`
- `loan_applications_pkey` · `PRIMARY KEY (id)`
- `loan_applications_product_id_fkey` · `FOREIGN KEY (product_id) REFERENCES loan_products(id)`

Index bổ sung

- `CREATE INDEX ix_loan_applications_user_id ON public.loan_applications USING btree (user_id)`

### loans

Khoản được duyệt và dư gốc hiện tại.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `application_id` | `UUID` | NO | FK, UQ | Đơn gốc |
| `user_id` | `UUID` | NO | UUID logic | UUID chủ tài khoản |
| `product_id` | `UUID` | NO | FK | Gói vay |
| `principal_amount` | `BIGINT` | NO | — | Gốc ban đầu |
| `annual_interest_rate` | `NUMERIC(10,6)` | NO | — | Tỷ lệ lãi năm |
| `term_months` | `INTEGER` | NO | — | Số kỳ theo tháng |
| `loan_start_date` | `DATE` | NO | — | Ngày bắt đầu tại Việt Nam |
| `outstanding_principal` | `BIGINT` | NO | — | Gốc còn lại |
| `status` | `VARCHAR(32)` | NO | — | Trạng thái vòng đời |
| `created_at` | `TIMESTAMPTZ` | NO | SQL `now()` | Thời điểm tạo |

Ràng buộc PostgreSQL

- `ck_loan_outstanding` · `CHECK (outstanding_principal >= 0)`
- `ck_loan_rate` · `CHECK (annual_interest_rate >= 0::numeric AND annual_interest_rate < 10000::numeric)`
- `ck_loan_status` · `CHECK (status::text = ANY (ARRAY['ACTIVE'::character varying, 'CLOSED'::character varying]::text[]))`
- `ck_loan_terms` · `CHECK (principal_amount > 0 AND term_months > 0)`
- `loans_application_id_fkey` · `FOREIGN KEY (application_id) REFERENCES loan_applications(id)`
- `loans_pkey` · `PRIMARY KEY (id)`
- `loans_product_id_fkey` · `FOREIGN KEY (product_id) REFERENCES loan_products(id)`
- `uq_loan_application` · `UNIQUE (application_id)`

Index bổ sung

- `CREATE INDEX ix_loans_user_id ON public.loans USING btree (user_id)`
- `CREATE UNIQUE INDEX uq_active_loan_per_user ON public.loans USING btree (user_id) WHERE ((status)::text = 'ACTIVE'::text)`

### installments

Lịch, số tiền đến hạn và số tiền đã trả.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `loan_id` | `UUID` | NO | FK | Khoản vay |
| `installment_number` | `INTEGER` | NO | — | Số thứ tự kỳ |
| `due_date` | `DATE` | NO | — | Ngày đến hạn |
| `opening_principal` | `BIGINT` | NO | — | Gốc đầu kỳ theo lịch |
| `principal_due` | `BIGINT` | NO | — | Gốc đến hạn |
| `interest_due` | `BIGINT` | NO | — | Lãi đến hạn |
| `total_due` | `BIGINT` | NO | — | Tổng gốc+lãi |
| `principal_paid` | `BIGINT` | NO | SQL `'0'::bigint` | Gốc đã trả |
| `interest_paid` | `BIGINT` | NO | SQL `'0'::bigint` | Lãi đã trả |
| `status` | `VARCHAR(32)` | NO | — | Trạng thái vòng đời |
| `paid_at` | `TIMESTAMPTZ` | YES | — | Thời điểm PAID |

Ràng buộc PostgreSQL

- `ck_installment_due` · `CHECK (principal_due >= 0 AND interest_due >= 0 AND total_due = (principal_due + interest_due))`
- `ck_installment_opening` · `CHECK (installment_number > 0 AND opening_principal >= 0)`
- `ck_installment_paid` · `CHECK (principal_paid >= 0 AND principal_paid <= principal_due AND interest_paid >= 0 AND interest_paid <= interest_due)`
- `ck_installment_status` · `CHECK (status::text = ANY (ARRAY['UNPAID'::character varying, 'OVERDUE'::character varying, 'PAID'::character varying]::text[]))`
- `installments_loan_id_fkey` · `FOREIGN KEY (loan_id) REFERENCES loans(id)`
- `installments_pkey` · `PRIMARY KEY (id)`
- `uq_loan_installment_number` · `UNIQUE (loan_id, installment_number)`

### settlement_operations

Snapshot quyết toán dùng cho replay.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `operation_id` | `UUID` | NO | UQ | UUID giữ cố định qua retry |
| `installment_id` | `UUID` | NO | FK | Kỳ trả góp |
| `amount` | `BIGINT` | NO | — | Số tiền VND |
| `result_status` | `VARCHAR(32)` | NO | — | Kết quả Loan |
| `result_snapshot` | `JSONB` | NO | — | Identity và kết quả để replay |
| `created_at` | `TIMESTAMPTZ` | NO | SQL `now()` | Thời điểm tạo |

Ràng buộc PostgreSQL

- `ck_settlement_amount` · `CHECK (amount >= 0)`
- `ck_settlement_result` · `CHECK (result_status::text = 'SUCCESS'::text)`
- `settlement_operations_installment_id_fkey` · `FOREIGN KEY (installment_id) REFERENCES installments(id)`
- `settlement_operations_pkey` · `PRIMARY KEY (id)`
- `uq_settlement_operation_id` · `UNIQUE (operation_id)`

Index bổ sung

- `CREATE INDEX ix_settlement_operations_installment_id ON public.settlement_operations USING btree (installment_id)`

## Payment DB · 3 bảng

### payment_otps

OTP và vé theo chủ kỳ.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `user_id` | `UUID` | NO | UUID logic | UUID chủ tài khoản |
| `installment_id` | `UUID` | NO | UUID logic | Kỳ trả góp |
| `otp_hash` | `VARCHAR(255)` | NO | — | Băm OTP |
| `expires_at` | `TIMESTAMPTZ` | NO | — | Thời điểm hết hạn |
| `attempts` | `INTEGER` | NO | SQL `0`, ORM `0` | Số lượt sai |
| `consumed` | `BOOLEAN` | NO | SQL `false`, ORM `False` | Mã đã dùng hoặc bị vô hiệu |
| `created_at` | `TIMESTAMPTZ` | NO | ORM `utc_now` | Thời điểm tạo |
| `authorization_token` | `UUID` | YES | UQ | Vé một lần |
| `authorization_expires_at` | `TIMESTAMPTZ` | YES | — | Hạn vé |

Ràng buộc PostgreSQL

- `payment_otps_attempts_check` · `CHECK (attempts >= 0)`
- `payment_otps_authorization_token_key` · `UNIQUE (authorization_token)`
- `payment_otps_check` · `CHECK (authorization_token IS NULL AND authorization_expires_at IS NULL OR authorization_token IS NOT NULL AND authorization_expires_at IS NOT NULL AND consumed)`
- `payment_otps_pkey` · `PRIMARY KEY (id)`

Index bổ sung

- `CREATE INDEX ix_payment_otps_user_id ON public.payment_otps USING btree (user_id)`

### payment_transactions

Giao dịch mô phỏng và định danh operation xuyên service.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `user_id` | `UUID` | NO | UUID logic | UUID chủ tài khoản |
| `loan_id` | `UUID` | NO | UUID logic | Khoản vay |
| `installment_id` | `UUID` | NO | UUID logic | Kỳ trả góp |
| `operation_id` | `UUID` | NO | UQ, ORM `uuid4` | UUID giữ cố định qua retry |
| `idempotency_key` | `VARCHAR(64)` | NO | — | Key do client cấp |
| `request_fingerprint` | `VARCHAR(64)` | NO | — | Băm SHA-256 của yêu cầu |
| `amount` | `BIGINT` | NO | — | Số tiền VND |
| `status` | `VARCHAR(32)` | NO | ORM `'PENDING'` | Trạng thái vòng đời |
| `failure_code` | `VARCHAR(64)` | YES | — | Mã lỗi terminal |
| `created_at` | `TIMESTAMPTZ` | NO | ORM `utc_now` | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NO | ORM `utc_now`, update `utc_now` | Lần cập nhật |
| `completed_at` | `TIMESTAMPTZ` | YES | — | Thời điểm hoàn tất |

Ràng buộc PostgreSQL

- `payment_transactions_amount_check` · `CHECK (amount > 0)`
- `payment_transactions_operation_id_key` · `UNIQUE (operation_id)`
- `payment_transactions_pkey` · `PRIMARY KEY (id)`
- `payment_transactions_status_check` · `CHECK (status::text = ANY (ARRAY['PENDING'::character varying, 'SUCCESS'::character varying, 'FAILED'::character varying, 'REQUIRES_RECONCILIATION'::character varying]::text[]))`
- `uq_payment_user_key` · `UNIQUE (user_id, idempotency_key)`

### payment_attempts

Các lần thử settle của một giao dịch.

| Cột | Kiểu PostgreSQL | Nullable | Khóa và mặc định | Ý nghĩa |
|---|---|---|---|---|
| `id` | `UUID` | NO | PK, ORM `uuid4` | UUID dòng |
| `transaction_id` | `UUID` | NO | FK | Giao dịch sở hữu attempt |
| `attempt_number` | `INTEGER` | NO | — | Thứ tự attempt |
| `outcome` | `VARCHAR(32)` | NO | — | Kết quả gọi settle |
| `error_summary` | `TEXT` | YES | — | Tóm tắt lỗi đã kiểm soát |
| `created_at` | `TIMESTAMPTZ` | NO | ORM `utc_now` | Thời điểm tạo |

Ràng buộc PostgreSQL

- `payment_attempts_attempt_number_check` · `CHECK (attempt_number > 0)`
- `payment_attempts_pkey` · `PRIMARY KEY (id)`
- `payment_attempts_transaction_id_attempt_number_key` · `UNIQUE (transaction_id, attempt_number)`
- `payment_attempts_transaction_id_fkey` · `FOREIGN KEY (transaction_id) REFERENCES payment_transactions(id)`
