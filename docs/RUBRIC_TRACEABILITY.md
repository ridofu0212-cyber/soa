# F168 · Đối chiếu rubric và minh chứng

Đã đọc ảnh rubric đính kèm `image(4).png` và ảnh tin nhắn giảng viên `image(3).png`. Hai ảnh cung cấp các mức, điều kiện giới hạn và yêu cầu liên hệ bài giảng. Đối chiếu với [SPEC §1.3, §4.7, §6.5](PROJECT_SPEC.md). Rubric gốc dùng bài toán học phí; F168 trình bày các tiêu chí workflow tương ứng ở khoản vay trả góp theo phạm vi đề tài đã chốt trong SPEC. Bảng mô tả minh chứng, việc cần xác nhận và phần cần giải thích, không quy đổi thành điểm dự báo.

| Mức mô tả rubric | Tiêu chí cần thấy | Minh chứng đang có | Việc còn thiếu ở lượt cuối |
|---|---|---|---|
| 5.0–6.9 | Sản phẩm chạy, DB/API/UI, microservice, payment workflow cơ bản | Windows Final 7 Healthy, 209/24 và UI 18/18 do nhóm xác nhận ngày 08/12/2026. Native chạy 3 service riêng, build thật, Chromium và SQL. [Báo cáo](TEST_REPORT_PHASE6.md) | Teammate dựng từ ZIP final trên Windows. |
| 7.0–7.9 | Login, tra cứu các khoản/kỳ, thanh toán, OTP/email, cập nhật và history; service giao tiếp, validation/error handling | [Ma trận E2E](TEST_COVERAGE_MATRIX.md), C4/C5, error envelope, capture; Gmail Register thật, Gmail Payment 7/7 và UI 18/18 trên Final theo nhóm | Diễn tập và trình diễn trực tiếp khi bảo vệ. |
| 8.0–8.9 | Microservices, REST, consistency và demo đồng thời cả hai tình huống | [Kiến trúc](ARCHITECTURE.md), [ERD](ERD.md), C1 201/409 và một operation; C2 201/201 và gốc giảm đúng theo SQL | A/B diễn tập bằng runner cô lập và nói rõ khác biệt giữa hai operation và replay. |
| 9.0–9.5 | Explain design/code quality, data ownership, API docs, tests và deployment | [API Reference](API_REFERENCE.md), ba OpenAPI runtime, [Data Dictionary](DATA_DICTIONARY.md), 209 Pytest, Compose và [Walkthrough](CODE_WALKTHROUGH.md) | Trình bày boundary, transaction và triển khai từ ZIP. |
| 10.0 | Engineering quality nhất quán, integration/E2E, idempotency, Gateway, logging/tracing, demo và bảo vệ | OpenAPI live, C3–C5, ID qua Gateway/Payment/Loan/User, retry/reconcile, kiểm role/ownership. [Báo cáo Phase 6](TEST_REPORT_PHASE6.md) | Chất lượng demo/trả lời do giảng viên đánh giá; nhóm cần hoàn thành gate chạy sạch của thành viên còn lại và diễn tập. |

Điều kiện giới hạn từ ảnh rubric và SPEC:

| Thiếu | Trần ghi trong rubric | Cách nhóm chuẩn bị bằng chứng |
|---|---:|---|
| Sản phẩm chạy hoặc demo | 4.0 | Chạy kiểm tra Windows từ ZIP, mở UI/Swagger và làm demo trực tiếp. |
| Phân tách service giao tiếp thực sự | 6.5 | Sơ đồ và lệnh `docker compose ps`; trace request đến các service. |
| Xác thực OTP | 7.0 | Register và Payment Gmail thật, che mã khi chiếu. |
| Transaction/concurrency | 7.5 | C1/C2 kèm SQL trước/sau, C3–C5 bổ trợ. |
| Microservices Architecture Diagram | 8.0 | Trang diagram có SVG/PNG và source Mermaid. |

Tin nhắn giảng viên yêu cầu chuẩn bị nội dung bài 18–22 cùng project và lưu ý phần hỏi đáp. Lộ trình trong SPEC dùng Unit 18–21 làm trọng tâm, Unit 22 bổ trợ kiểm thử. Đã đối chiếu trang Unit 18, 20, 21 và 22; URL Unit 19 chưa truy xuất được trong lượt này, phần ánh xạ dựa trên SPEC và code HTTPX thực tế. [Liên hệ các Unit](CODE_WALKTHROUGH.md#12--đọc-source-để-demo-và-vấn-đáp).

Minh chứng Final ngày 08/12/2026: [Biên bản nghiệm thu Windows Final](FINAL_ACCEPTANCE_RECORD.md). Không quy đổi kết quả này thành điểm rubric.
