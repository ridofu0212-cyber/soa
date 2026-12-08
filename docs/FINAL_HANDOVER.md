# F168 · Bàn giao Phase 6 và Phase 7

Bản bàn giao `F168_Final_Phase6_7.zip`, root `f168/`. Nguồn là ZIP Phase 5.2 Windows do nhóm cung cấp, SHA-256 `93c7b5e0865cb2f13254e7578b2132b851740957720ab74995311551ed91c6dd`. Byte source runtime, scripts, tests, lockfiles, cấu hình, minh họa UI và SPEC v1.2.2 khớp baseline. Runner trong ZIP giữ bản sửa Gateway và nguyên 209 ca Pytest. [Changelog final](CHANGELOG_FINAL.md).

## Trạng thái tách theo gate

| Gate | Hiện trạng | Cách đóng |
|---|---|---|
| Phase 5.2 Windows baseline | Nhóm chạy 209/209, 24/24, 7 Healthy, backup 3 DB, nâng schema giữ dữ liệu | Giữ bằng chứng lịch sử, bao gồm lỗi recovery và bản sửa. [Báo cáo](TEST_REPORT_PHASE5_2.md). |
| Phase 6 · Native | 209/209 Pytest, 4/4 Node, build, Chromium, PostgreSQL thật, C1–C5 và recovery. SMTP capture | PASS theo [báo cáo Work](TEST_REPORT_PHASE6.md). |
| Phase 6 · Windows final và Gmail | Work bị chặn Docker/Gmail; Windows nhóm ngày 08/12/2026 đạt 209/209, 24/24, Gmail Payment 7/7, Gmail Register và UI 18/18. | PASS theo [Biên bản nghiệm thu Windows Final](FINAL_ACCEPTANCE_RECORD.md). Thành viên còn lại chạy sạch thuộc gate Phase 7. [Hướng dẫn](HUONG_DAN_NGHIEM_THU_FINAL.md). |
| Phase 7 · Tài liệu | Sơ đồ/ERD Mermaid và bản xuất hình, Data Dictionary từ DB, OpenAPI live, hướng dẫn, demo, viva, rubric và đề cương đã bàn giao | Đối chiếu cùng code cuối. |
| Phase 7 · Diễn tập/chuyển giao | Chờ teardown/restart và demo trên máy nhóm, trình bày C1/C2 và xác nhận hai vai | Thành viên không đóng gói giải nén từ đầu. A demo Loan/JWT/Profile và C1/C2/C3; B demo Register/OTP/Payment và C4/C5. [Kịch bản](DEMO_SCRIPT.md). |

Bộ 12 bảng, 3 DB/service, các tính năng và giao diện đã freeze ở Phase 5.2. Source đang nghiệm thu cho đồ án mô phỏng. Phase 6 đã PASS theo nghiệm thu Windows/Gmail/UI của nhóm ngày 08/12/2026. Phase 7 còn lượt chạy sạch của thành viên còn lại, diễn tập theo rubric, Git và hoàn thiện báo cáo/slide; cả hai cần đọc giải thích được source. Chứng cứ historical không tự đánh dấu gate final.

## Tài liệu chính

- [Kiến trúc](ARCHITECTURE.md), [ERD](ERD.md), [Data Dictionary](DATA_DICTIONARY.md), [API Reference và OpenAPI](API_REFERENCE.md).
- [Ma trận test](TEST_COVERAGE_MATRIX.md), [Rubric](RUBRIC_TRACEABILITY.md), [Kiểm thử Phase 6](TEST_REPORT_PHASE6.md).
- [Walkthrough](CODE_WALKTHROUGH.md), [Viva](VIVA_GUIDE.md), [Đề cương báo cáo](REPORT_OUTLINE.md), [Dàn ý slide](SLIDE_OUTLINE.md).

## Git sau khi nhóm duyệt

Baseline là ZIP, không giả định HEAD/branch của người khác. Nhóm từng ghi nhận Phase 5 commit `9ca4c83`. Xác nhận nhánh tích hợp **hiện tại** và trạng thái Phase 5.1/5.2 từ clone của mình. Nếu chưa có clone, dùng URL repo chung đã được cấp. Trong repo, kiểm `git status --short`, `git fetch origin --prune`, `git branch -r`, `git log --oneline --decorate --all -15`. Có thể dùng `git merge-base --is-ancestor 9ca4c83 origin/<nhánh-tích-hợp>` khi cả hai ref có thật, đọc exit code và so diff. Giữ các commit đồng đội đã review.

Từ nhánh tích hợp đã xác minh, tạo nhánh mới `feature/final-phase6-7`. So ZIP với tree hiện tại (ví dụ `git diff --no-index`), đưa từng thay đổi hợp lệ vào nhánh. Nếu Phase 5.1/5.2 chưa tích hợp, review diff tích lũy và xác nhận giữ bản sửa acceptance trước khi thêm docs. Kiểm `git diff --check`, rà secrets và file không thuộc repo, stage theo file, xem `git diff --cached --name-only` và `git diff --cached`. Commit gợi ý `docs: finalize F168 testing and demo handoff` nếu diff chỉ có docs. Nhóm tự push nhánh/PR sau review. Không đưa ZIP, `.env`, dump hay log chứa dữ liệu cá nhân vào Git.
