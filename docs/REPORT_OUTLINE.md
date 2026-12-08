# F168 · Đề cương báo cáo kỹ thuật

Dùng mẫu, giới hạn và hình thức nộp do giảng viên cung cấp. Các mục dưới đây là nội dung đề xuất cho báo cáo của nhóm, chưa áp số trang.

| Mục | Nội dung nên viết | Minh chứng để chèn |
|---|---|---|
| 1 · Bài toán và phạm vi | Mô phỏng quản lý khoản vay trả góp, Guest/Customer/Admin, nghiệp vụ và phần giới hạn | SPEC §1, §3, §4. Luồng vay và thanh toán thực hiện trong app. |
| 2 · Kiến trúc SOA | 3 service, 3 DB ownership, Nginx, SMTP, X-Request-ID, private REST | [Architecture](ARCHITECTURE.md), file SVG/PNG, bảng trách nhiệm và deployment. |
| 3 · Mô hình dữ liệu | 4+5+3 bảng, PK/FK/UQ và các ref logic, trạng thái loan/kỳ/transaction, schema User v1.2.2 | [ERD](ERD.md) · [Data Dictionary](DATA_DICTIONARY.md). |
| 4 · Thiết kế và hiện thực luồng | Register/JWT, xét duyệt/snapshot, Equal Principal, OTP/vé, settle/retry/reconcile | Sequence trong Architecture, ví dụ 12 triệu, [API Reference](API_REFERENCE.md), trích code ngắn theo vai. |
| 5 · Kiểm thử và kiểm soát lỗi | E2E-01–06, C1–C5, SQL trước/sau, request ID, migration, cấp độ bằng chứng theo môi trường | [Phase 6](TEST_REPORT_PHASE6.md) · [Ma trận](TEST_COVERAGE_MATRIX.md). Bổ sung ảnh/log Windows/Gmail sau lượt final. |
| 6 · Triển khai, demo và kết luận | Docker, seed, demo flow, phạm vi mô phỏng, giới hạn môi trường | [Kịch bản demo](DEMO_SCRIPT.md) · [Rubric](RUBRIC_TRACEABILITY.md) · [Bàn giao](FINAL_HANDOVER.md). |

| Thành viên | Nội dung phụ trách |
|---|---|
| A | Loan, JWT/Login/Profile, Equal Principal, lock Loan, C1/C2/C3 và dữ liệu trước/sau. |
| B | Register/OTP/SMTP, Payment, idempotency, C4/C5 và lịch sử/đối soát. |
| Cả hai | Tích hợp Nginx và Docker, ownership, E2E, nghiệm thu, demo và Unit 18–22. |

Chỉ chèn ảnh đã che email, dữ liệu cá nhân và secrets. Ghi rõ môi trường ở mỗi bảng kết quả. Kết luận trình bày giá trị đạt và gate còn mở, trạng thái mô phỏng thanh toán và giới hạn triển khai.
