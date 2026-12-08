# F168 · Nghiệm thu và nâng cấp Phase 5.2

## 1. Nghiệm thu tự động trên Windows

Trong thư mục `f168` vừa giải nén, mở PowerShell với Docker Desktop chạy Linux containers. Compose major ≥2 phải hỗ trợ `up --wait` (bao gồm 5.7.1).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_phase5_2.ps1
```

Runner dùng project, volume, cổng và secret thử riêng, không cần `.env`. Nghiệm thu tự động kỳ vọng **209 Pytest và 24 nhóm PASS**, FAIL=0, SKIP=0, BLOCKED=0. Các test Node nằm trong stage build. Exit 0 đạt, 1 có FAIL, 2 còn SKIP/BLOCKED. Runner tự dọn project test của chính lượt chạy. Không cần cài browser tool để chạy runner.

## 2. Sao lưu demo cũ trước khi đổi bản

Nếu có demo cần giữ, chạy phần này từ **thư mục bản cũ**, với Docker Desktop đang mở và cùng `.env` đã dùng. Dưới đây dùng project mặc định `f168_demo_phase5`. Nếu trước đó đặt project hoặc cổng khác, giữ đúng giá trị thực tế. Dừng thao tác UI, chờ giao dịch hiện tại hoàn tất và dừng các tiến trình đối soát trước khi sao lưu.

```powershell
$project = 'f168_demo_phase5'
$compose = @('compose', '-p', $project, '-f', 'docker-compose.yml', '-f', 'scripts/compose.phase5-demo.yml')
docker @compose ps
```

Xác nhận các container là đúng demo trước khi tiếp tục. Dừng Gateway và các API để dữ liệu ba DB không đổi trong lúc xuất ba bản sao lưu. Để ba container DB chạy. Khối lệnh chọn thư mục lưu mới dưới hồ sơ Windows; chạy bên ngoài thư mục repo cho file backup.

```powershell
docker @compose stop gateway user-service loan-service payment-service
if ($LASTEXITCODE -ne 0) { throw 'Không dừng được các API demo. Kiểm tra đúng project.' }

$backup = Join-Path $env:USERPROFILE ('F168-Backup-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $backup | Out-Null
foreach ($part in 'user', 'loan', 'payment') {
    $db = "f168_$part"
    $service = "$part-db"
    $container = docker @compose ps -q $service
    if ($LASTEXITCODE -ne 0 -or -not $container) { throw "Không thấy container $service" }
    $inContainer = '/tmp/f168-' + [guid]::NewGuid().ToString('N') + '.dump'
    $out = Join-Path $backup "$db.dump"
    try {
        docker @compose exec -T $service pg_dump -Fc -U $db -d $db -f $inContainer
        if ($LASTEXITCODE -ne 0) { throw "Backup lỗi tại $service" }
        docker @compose exec -T $service pg_restore --list $inContainer | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Archive lỗi tại $service" }
        docker cp "${container}:${inContainer}" $out
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $out)) { throw "Copy lỗi tại $service" }
        if ((Get-Item -LiteralPath $out).Length -le 0) { throw "Backup rỗng tại $service" }
    } finally {
        docker @compose exec -T $service rm -f $inContainer
    }
}
Get-ChildItem -LiteralPath $backup -Filter '*.dump' | Select-Object Name, Length
```

Kiểm tra đủ ba file khác rỗng. Lưu riêng vì dump chứa dữ liệu tài khoản và hồ sơ. Dùng `pg_dump -f` trong container và `docker cp` để truyền file nhị phân nguyên vẹn qua PowerShell 5.1. [pg_dump](https://www.postgresql.org/docs/16/app-pgdump.html) · [pg_restore](https://www.postgresql.org/docs/16/app-pgrestore.html).

## 3. Dùng lại volume khi lên Phase 5.2

1. Ở PowerShell, ghi lại thư mục bản cũ. Giải nén bản mới vào thư mục khác. Sao chép `.env` cục bộ bằng `Copy-Item`; ví dụ dưới đổi hai đường dẫn theo máy nhóm. Giữ mật khẩu DB đang khớp volume.

   ```powershell
   $oldRoot = 'D:\Projects\F168\Phase51\f168'
   $newRoot = 'D:\Projects\F168\Phase52\f168'
   $newEnv = Join-Path $newRoot '.env'
   if (Test-Path -LiteralPath $newEnv) { throw '.env bản mới đã có. Đối chiếu riêng trước khi thay.' }
   Copy-Item -LiteralPath (Join-Path $oldRoot '.env') -Destination $newEnv
   Set-Location $newRoot
   ```

2. Chạy bản mới với **cùng project và cổng**. Với cấu hình mặc định:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_phase5_demo.ps1
   ```

   URL mặc định **http://localhost:8085**. User Service tự thêm hai cột nullable trước khi Healthy. Seed lặp giữ hồ sơ và khoản vay đang có. Nếu muốn demo độc lập, dùng `-Project f168_demo_phase52_review -Port 18085` cho project và volume riêng. Tránh chạy hai bản đồng thời với cùng project hoặc cổng.

3. Mở **Hồ sơ của tôi** bằng Customer hiện hữu. Tên và số điện thoại cũ còn nguyên; ngày sinh/địa chỉ chưa điền sẽ trống. Test lưu hai trường, F5 rồi xóa chúng nếu dùng dữ liệu minh họa. Xem khoản vay/lịch sử đã có vẫn còn. Không cần chạy lại Gmail thật cho gate Phase 5.2 này.

Nếu User chưa Healthy, xem `docker @compose logs user-service` trong đúng thư mục/project sau khi thiết lập lại mảng `$compose`. Lỗi kiểu hoặc nullable của schema dừng startup với tên cột. Xem hiện trạng và backup trước khi sửa. Nếu timeout do DB đang bận, dừng luồng đang ghi rồi chạy lại script. API cũ khi quay lại đọc các cột cũ; hai cột nullable có thể giữ nguyên. Để quay lại code cũ, chạy lại script demo ở thư mục bản cũ với cùng project/port/env. Tránh thao tác dọn volume.

### Phục hồi dữ liệu khi thực sự cần

Dùng **project phục hồi mới**, khởi động riêng ba DB mới rỗng với cùng phiên bản PostgreSQL. Chép từng dump đã kiểm từ máy vào DB container tương ứng bằng `docker cp`, sau đó chạy `pg_restore --exit-on-error --single-transaction -U f168_user -d f168_user /tmp/user.dump` bên trong `user-db`, tương tự `f168_loan` và `f168_payment` với đúng file. Kiểm bảng và backup trên bản phục hồi trước khi chạy demo ở cổng riêng. Giữ project/volume gốc để nhóm đối chiếu. Chỉ chuyển sang bản phục hồi khi nhóm đã xác nhận đủ dữ liệu.

## 4. Checklist UI ngắn

- Guest và Login có minh họa, thử đăng nhập ở kích thước điện thoại. Customer thấy banner Gói vay nhỏ, card bên dưới.
- Customer mở Hồ sơ trực tiếp, lưu ngày sinh/địa chỉ thử, F5 kiểm lại, sau đó xóa và lưu. Email chỉ đọc, số điện thoại cũ vẫn giữ nếu không sửa.
- Admin còn menu Gói vay và không có hồ sơ Customer. Gửi bảng Terminal và ảnh đã che thông tin cá nhân.

Git: xác nhận nhánh Phase 5.1 đã tích hợp rồi tạo `feature/phase5-2-visual-profile`. Nếu chưa, review diff tích lũy từ nhánh Phase 5 hiện hành, giữ thay đổi của đồng đội. Trước commit chạy `git diff --check`, xem `git status --short`, `git diff --cached --name-only` và rà secret. Commit đề xuất `feat: enhance F168 visuals and customer profile`, push nhánh mới sau khi nhóm duyệt.
