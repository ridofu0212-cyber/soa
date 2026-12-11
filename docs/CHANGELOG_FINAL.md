# F168 · Thay đổi từ Phase 5.2 Windows Baseline đến bản final

Chức năng freeze ở Phase 5.2. Đối chiếu file theo byte với baseline để bảo toàn `scripts/acceptance.ps1`, toàn bộ app và test. Không thêm ca trùng lặp. Bản cuối chạy lại các ca hiện có trên môi trường native và hoàn thiện tài liệu.

| Nhóm thay đổi | File | Lý do |
|---|---|---|
| Kiểm thử | `TEST_REPORT_PHASE6.md`, `TEST_COVERAGE_MATRIX.md` | Ghi lệnh, expected/actual, security/integrity, C1–C5 trước/sau và gate còn mở. |
| Chứng cứ lịch sử | `TEST_REPORT_PHASE5_1.md`, `TEST_REPORT_PHASE5_2.md`, `CHANGELOG_PHASE5_2.md` | Windows do nhóm xác nhận, backup/nâng cấp và dòng thời gian recovery. |
| Kiến trúc và schema | `ARCHITECTURE.md`, `ERD.md`, `DATA_DICTIONARY.md`, `diagrams/` | So source, Compose và catalog PostgreSQL. Mermaid editable, ảnh SVG/PNG tải vào báo cáo. |
| API | `API_REFERENCE.md`, `openapi/{user,loan,payment}.json` | Reference theo route/role/payload và xuất schema live qua Gateway. |
| Triển khai và bàn giao | `README.md`, `HUONG_DAN_NGHIEM_THU_FINAL.md`, `FINAL_HANDOVER.md`, `IMPLEMENTATION_PLAN.md`, `IMPLEMENTATION_ROADMAP.md` | Cùng runner nghiệm thu, tách môi trường demo/test, quy trình backup và tiêu chí final. |
| Báo cáo/vấn đáp | `DEMO_SCRIPT.md`, `CODE_WALKTHROUGH.md`, `VIVA_GUIDE.md`, `RUBRIC_TRACEABILITY.md`, `REPORT_OUTLINE.md`, `SLIDE_OUTLINE.md` | Phân vai A/B, lời dẫn demo, câu hỏi source thật và đối chiếu rubric. |

## 08/12/2026 — Cập nhật minh chứng nghiệm thu Windows

Bổ sung `FINAL_ACCEPTANCE_RECORD.md`, cập nhật README, Test Report Phase 6, Coverage Matrix, Final Handover, Implementation Plan/Roadmap và Rubric Traceability. Giữ nguyên lịch sử Work, SPEC, hướng dẫn kiểm thử, source, runner, test và cấu hình. Phase 6 PASS; Phase 7 còn gate chạy sạch của thành viên còn lại, diễn tập và bàn giao.
