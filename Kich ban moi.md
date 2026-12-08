# KỊCH BẢN DEMO VÀ HƯỚNG DẪN THỰC HIỆN – TMDB DATA WAREHOUSE

**Nhóm:** Nhóm 5 – TMDB 5000  
**Ngày demo:** Thứ Ba, 01/12/2026  
**Thời lượng dự kiến:** 18–20 phút  
**Phạm vi cô yêu cầu:** ETL, Dashboard, AI giải thích kết quả; ETL phải có dữ liệu đúng/sai, tình huống thêm/gỡ rule và giải thích cách xử lý khi thay đổi định nghĩa KPI.

---

## 1. Mục tiêu và phạm vi demo

Luồng hệ thống:

```text
Cố vấn quy tắc AI ──đề xuất──> Metadata chất lượng dữ liệu
                                  │
TMDB CSV                          │ Mage Transformer đọc rule
   ↓                              ↓
Mage Loader ───────────────> Rule Engine / Cách ly dữ liệu
                                  ↓
                         PostgreSQL – schema stage
                                  ↓
dbt – staging / dimensions / bridges / fact
   ↓
PostgreSQL – schema dds
   ↓
Power BI Dashboard / AI Companion
```

Buổi demo cần chứng minh được:

1. Dữ liệu hợp lệ được nạp và làm sạch.
2. Dữ liệu trùng, thiếu trường bắt buộc, ngày phát hành sai được xử lý theo rule hiện tại.
3. AI đề xuất Data Quality Rule; người dùng kiểm tra, duyệt, kích hoạt hoặc disable. Kết quả ETL/quarantine thay đổi tương ứng.
4. Incremental batch có thể nạp hai phim mới, upsert theo `id` và cập nhật watermark.
5. dbt tạo lại Data Warehouse; Dashboard phản ánh dữ liệu đã được Refresh.
6. Người dùng có thể xem KPI, thay đổi bộ lọc, so sánh Weighted/Full và hiểu khác biệt định nghĩa KPI.
7. AI Companion hỗ trợ tóm tắt KPI, giải thích biểu đồ và hỏi đáp dữ liệu có căn cứ.

### 1.1. Những số liệu đã xác minh từ ZIP

Các CSV trong ZIP có dữ liệu và số dòng như sau:

| File | Số bản ghi dữ liệu |
|---|---:|
| `data/raw/tmdb_5000_movies.csv` | 4.803 |
| `data/raw/tmdb_5000_credits.csv` | 4.803 |
| `data/raw/tmdb_new_batch.csv` | 2 |

Batch incremental có hai phim:

| ID | Title | Budget | Revenue | Profit dự kiến |
|---:|---|---:|---:|---:|
| 999991 | New Movie 1 | 100.000.000 | 500.000.000 | 400.000.000 |
| 999992 | New Movie 2 | 100.000.000 | 500.000.000 | 400.000.000 |

CSV Movies có đúng một bản ghi thiếu `release_date`:

| ID | Title | Release Date |
|---:|---|---|
| 380097 | America Is Still the Place | Trống |

Vì vậy, trên một database TEST sạch sau Full Load, các mốc kiểm tra dự kiến là:

- Full Load Movies: 4.803 dòng.
- Full Load Credits: 4.803 dòng.
- Thêm rule bắt buộc `release_date`: Movies còn 4.802 dòng.
- Gỡ rule và Full Load lại: Movies trở về 4.803 dòng.
- Chạy incremental với batch gốc: Movies tăng lên 4.805 dòng; hai ID 999991 và 999992 xuất hiện.

**Lưu ý:** Đây là expected cho đúng bộ CSV nằm trong ZIP và một database TEST mới. Nếu dữ liệu hoặc snapshot đã thay đổi, hãy dựa trên số liệu truy vấn thực tế, không cố ép kết quả về baseline.

### 1.2. Giới hạn cần trình bày trung thực

- Incremental hiện là mô phỏng bằng batch CSV. `get_watermark` đọc watermark; `load_new_batch` đọc toàn bộ `tmdb_new_batch.csv`; exporter upsert theo `id`; updater ghi watermark sau exporter. Loader chưa dùng LSET/CET để lọc bản ghi nguồn. Không gọi chức năng này là CDC hoặc incremental theo thời gian thực.
- AI Companion có source Streamlit và các tab chức năng. Tuy nhiên, acceptance test `test_35_ai.py` vẫn đánh dấu AI01–AI04 là BLOCKED/chưa có runtime evidence nghiệm thu. Có thể demo ứng dụng nếu chạy thực tế thành công, nhưng không tuyên bố bộ acceptance test AI đã PASS.
- PBIX có thể chứa dữ liệu Import cũ. Mở được file không chứng minh Refresh thành công. Cần ghi lại nguồn dữ liệu, thao tác Refresh và thời điểm.
- Không sửa source code đã nộp. Chỉ thực hiện tình huống thêm/gỡ rule trên bản sao Mage TEST nằm trong `.runtime/workspace`.

---

## 2. Lịch trình trình bày

| Phần | Nội dung | Thời lượng |
|---|---|---:|
| 0 | Giới thiệu kiến trúc | 1 phút |
| 1 | ETL: Full Load, dữ liệu sai, thêm/gỡ rule, Incremental | 8 phút |
| 2 | dbt và kiểm tra Data Warehouse | 1 phút |
| 3 | Dashboard: KPI, filter, Weighted/Full | 4 phút |
| 4 | Thay đổi định nghĩa KPI | 2 phút |
| 5 | AI Companion | 3–4 phút |
| 6 | Kết luận | 1 phút |

> Nên diễn tập toàn bộ trên môi trường TEST trước buổi trình bày. Những lệnh cài đặt, prepare và cấu hình môi trường chỉ làm trước; khi demo chính thức chỉ thao tác Run pipeline, truy vấn kiểm tra và mở giao diện.

---

# PHẦN A – CHUẨN BỊ MÔI TRƯỜNG

## 3. Chuẩn bị project và công cụ

### 3.1. Giải nén project

Giải nén `DE-MiniProject-TMDB.zip` vào ví dụ:

```text
D:\DE-MiniProject-TMDB
```

Mở PowerShell tại thư mục gốc:

```powershell
Set-Location D:\DE-MiniProject-TMDB
```

Bản ZIP đã gửi có kèm file `.env`. Không hiển thị nội dung file này, không chụp ảnh có mật khẩu/API key và không chia sẻ `.env` công khai. Nếu file chứa credential thật đã bị đưa lên nơi công khai, cần thay/thu hồi credential đó.

Kiểm tra ba CSV:

```powershell
Get-ChildItem .\data\raw\
(Import-Csv .\data\raw\tmdb_5000_movies.csv).Count
(Import-Csv .\data\raw\tmdb_5000_credits.csv).Count
(Import-Csv .\data\raw\tmdb_new_batch.csv).Count
```

Expected lần lượt là `4803`, `4803`, `2`.

### 3.2. Kiểm tra công cụ

Cần có Docker Desktop đang chạy, Python 3.12, PowerShell và Power BI Desktop.

```powershell
docker --version
docker compose version
py -3.12 --version
docker info
```

Nếu một lệnh không chạy được, xử lý công cụ tương ứng trước khi tiếp tục.

### 3.3. Tạo môi trường Python dùng cho demo

Chỉ tạo virtual environment nếu chưa có:

```powershell
if (-not (Test-Path .\.venv_test\Scripts\python.exe)) {
    py -3.12 -m venv .venv_test
}

$py = (Resolve-Path .\.venv_test\Scripts\python.exe).Path

& $py -m pip install --upgrade pip
& $py -m pip install -r .\test\acceptance\requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Cai acceptance requirements that bai' }
& $py -m pip install -r .\ops_console\requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Cai Ops Console requirements that bai' }
& $py -m pip install -r .\ai_assistant\requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Cai AI requirements that bai' }
& $py -m pip install "dbt-core==1.12.5" "dbt-postgres==1.11.0"
if ($LASTEXITCODE -ne 0) { throw 'Cai dbt dependencies that bai' }
& $py -m pip check
if ($LASTEXITCODE -ne 0) { throw 'pip check that bai' }
```

Kết quả `pip check` mong đợi: `No broken requirements found.`

Không cần `Activate.ps1`; dùng trực tiếp biến `$py`. Khi mở PowerShell mới, phải khai báo lại:

```powershell
Set-Location D:\DE-MiniProject-TMDB
$ErrorActionPreference = 'Stop'
$py = (Resolve-Path .\.venv_test\Scripts\python.exe).Path
```

### 3.3.1. Quy ước terminal

- **Control:** chạy `isolation.py`, SQL và kiểm tra kết quả. Giữ terminal này mở để dùng lại `$py` và `Invoke-TestSQL`.
- **Ops Console:** mở PowerShell riêng ở bước 3.6; terminal này chạy Streamlit và để mở trong các TC Cố vấn quy tắc AI/Danh mục quy tắc/Giám sát ETL.
- **Mage:** mở trên trình duyệt `http://127.0.0.1:16789`, không cần terminal riêng.

Không cần mở terminal mới cho từng TC. Các câu SQL `Invoke-TestSQL` luôn chạy ở Control, không phải terminal đang chạy Streamlit.

### 3.4. Tạo và khởi động Mage/PostgreSQL TEST cô lập

Môi trường demo TEST sử dụng:

| Thành phần | Địa chỉ |
|---|---|
| Mage TEST | `http://127.0.0.1:16789` |
| PostgreSQL TEST | `127.0.0.1:55432` |
| Database | `tmdb_test_warehouse` |
| User | `tmdb_test_user` |

Nếu chưa có file runtime, chạy `prepare` đúng một lần:

```powershell
if (-not (Test-Path .\test\acceptance\.runtime\isolated.json)) {
    & $py .\test\acceptance\isolation.py prepare
}
```

Nếu `.runtime/isolated.json` đã tồn tại, không chạy `prepare` lần nữa. Script chủ động từ chối ghi đè cấu hình/mật khẩu đã tạo.

Khởi động stack:

```powershell
& $py .\test\acceptance\isolation.py up
& $py .\test\acceptance\isolation.py ps
```

Mở Mage TEST tại `http://127.0.0.1:16789`.

**Không dùng Mage chính cổng 6789 cho tình huống sửa rule hoặc tạo dữ liệu lỗi. Không chạy lệnh `docker compose down -v` ở root project để chữa lỗi, vì có thể xóa volume PostgreSQL chính.**

Không cần reset/xóa volume để bắt đầu demo. Nếu runtime đã có, dùng `up` và tiếp tục. Nếu PostgreSQL TEST thiếu bảng control, dùng bước khôi phục an toàn ở mục 3.5; không xóa volume.

### 3.5. Chuẩn bị hàm chạy SQL nhanh trong PowerShell

Mỗi PowerShell mới cần nạp mật khẩu TEST vào biến môi trường từ file runtime. Không in mật khẩu ra màn hình và không chụp ảnh file này.

```powershell
$cfg = Get-Content .\test\acceptance\.runtime\isolated.json -Raw | ConvertFrom-Json
$env:TMDB_TEST_PASSWORD = $cfg.password

function Invoke-TestSQL {
    param([Parameter(Mandatory=$true)][string]$Sql)

    $result = & docker compose `
        -p tmdb_test_acceptance `
        -f .\test\acceptance\compose.isolated.yaml `
        exec -T postgres `
        psql -U tmdb_test_user `
        -d tmdb_test_warehouse `
        -v ON_ERROR_STOP=1 `
        -c $Sql 2>&1
    if ($LASTEXITCODE -ne 0) {
        $result
        throw "SQL TEST that bai (exit $LASTEXITCODE)"
    }
    $result
}
```

Kiểm tra kết nối:

```powershell
Invoke-TestSQL "SELECT current_database(), current_user;"
```

Expected: database `tmdb_test_warehouse`, user `tmdb_test_user`.

> Nếu Docker Compose báo thiếu `TMDB_TEST_PASSWORD`, kiểm tra đã chạy hai dòng đọc `isolated.json` và gán `$env:TMDB_TEST_PASSWORD` ở đúng PowerShell đang dùng hay chưa.

Kiểm tra control tables trước khi chạy pipeline và mở tab Giám sát ETL:

```powershell
Invoke-TestSQL "
SELECT to_regclass('control.etl_watermark') AS watermark,
       to_regclass('control.etl_runs') AS runs,
       to_regclass('control.etl_dataset_stats') AS dataset_stats,
       to_regclass('control.etl_rule_results') AS rule_results,
       to_regclass('control.etl_rejects') AS rejects,
       to_regclass('control.etl_rule_change_audit') AS rule_audit;
"
```

Các tên bảng phải hiện `control.<tên_bảng>`. Nếu đủ bảng, bỏ qua bước khôi phục bên dưới.

**Chỉ khi một hoặc nhiều bảng là `NULL`**, có thể chạy lại đúng file migration được mount trong container TEST. Lệnh này chỉ tạo schema/bảng/index còn thiếu bằng `IF NOT EXISTS`; không drop database hay xóa volume:

```powershell
$testIdentity = & docker compose `
    -p tmdb_test_acceptance `
    -f .\test\acceptance\compose.isolated.yaml `
    exec -T postgres `
    psql -U tmdb_test_user `
    -d tmdb_test_warehouse `
    -v ON_ERROR_STOP=1 `
    -tAc "SELECT current_database() || '|' || current_user;" 2>&1
if ($LASTEXITCODE -ne 0 -or $testIdentity.Trim() -ne 'tmdb_test_warehouse|tmdb_test_user') {
    throw 'Sai TEST database/user; khong chay migration'
}

& docker compose `
    -p tmdb_test_acceptance `
    -f .\test\acceptance\compose.isolated.yaml `
    exec -T postgres `
    psql -U tmdb_test_user `
    -d tmdb_test_warehouse `
    -v ON_ERROR_STOP=1 `
    -f /docker-entrypoint-initdb.d/02_control_observability.sql
if ($LASTEXITCODE -ne 0) { throw 'Migration control TEST that bai; dung va xem loi' }

Invoke-TestSQL "
SELECT to_regclass('control.etl_watermark') AS watermark,
       to_regclass('control.etl_runs') AS runs,
       to_regclass('control.etl_dataset_stats') AS dataset_stats,
       to_regclass('control.etl_rule_results') AS rule_results,
       to_regclass('control.etl_rejects') AS rejects,
       to_regclass('control.etl_rule_change_audit') AS rule_audit;
"
```

Sau bước này, tất cả tên bảng phải hiện đủ. Nếu vẫn thiếu hoặc báo lỗi cấu trúc, dừng demo và gửi nguyên thông báo lỗi đã che thông tin nhạy cảm; không reset volume.

### 3.6. Chạy Ops Console trên TEST, không sửa Metadata source

Lỗi `failed to resolve host 'postgres'` xuất hiện khi ứng dụng Windows cố dùng cấu hình Mage trong Docker. Host `postgres:5432` chỉ dùng bên trong Docker network; Ops Console chạy trên Windows phải dùng `127.0.0.1:55432`.

Mở **PowerShell mới** cho Ops Console. Không đóng terminal Control. Chạy nguyên block:

```powershell
Set-Location D:\DE-MiniProject-TMDB
$py = (Resolve-Path .\.venv_test\Scripts\python.exe).Path
$cfg = Get-Content .\test\acceptance\.runtime\isolated.json -Raw | ConvertFrom-Json

$sourceMetadata = ".\mage_pipeline\metadata\data_quality_rules.yaml"
$testMetadata = ".\test\acceptance\.runtime\workspace\mage_pipeline\metadata\data_quality_rules.yaml"
$backup = ".\test\acceptance\.runtime\demo_backup"
New-Item -ItemType Directory -Force -Path $backup | Out-Null
$baselineMetadata = Join-Path $backup 'data_quality_rules.yaml'
if (-not (Test-Path $baselineMetadata -PathType Leaf)) {
    Copy-Item $sourceMetadata $baselineMetadata
}
if (-not (Test-Path $testMetadata -PathType Leaf)) {
    New-Item -ItemType Directory -Force -Path (Split-Path $testMetadata) | Out-Null
    Copy-Item $baselineMetadata $testMetadata
}

$opsTarget = ".\test\acceptance\.runtime\workspace\ops_console"
New-Item -ItemType Directory -Force -Path $opsTarget | Out-Null
Copy-Item .\ops_console\* $opsTarget -Recurse -Force
$opsTheme = Join-Path $opsTarget '.streamlit'
New-Item -ItemType Directory -Force -Path $opsTheme | Out-Null
Copy-Item .\ops_console\.streamlit\config.toml (Join-Path $opsTheme 'config.toml') -Force

$opsConfig = Join-Path (Resolve-Path .\test\acceptance\.runtime).Path 'ops_console_test_io_config.yaml'
$env:TMDB_OPS_CONFIG_OUT = $opsConfig
$env:TMDB_TEST_PASSWORD = $cfg.password
& $py -c "import os, yaml; from pathlib import Path; config={'version':'0.1.1','default':{'POSTGRES_CONNECT_TIMEOUT':10,'POSTGRES_DBNAME':'tmdb_test_warehouse','POSTGRES_SCHEMA':'stage','POSTGRES_USER':'tmdb_test_user','POSTGRES_PASSWORD':os.environ['TMDB_TEST_PASSWORD'],'POSTGRES_HOST':'127.0.0.1','POSTGRES_PORT':55432}}; Path(os.environ['TMDB_OPS_CONFIG_OUT']).write_text(yaml.safe_dump(config, sort_keys=False), encoding='utf-8')"
if ($LASTEXITCODE -ne 0) { throw 'Khong tao duoc Ops Console TEST config' }

$env:TMDB_OPS_IO_CONFIG = (Resolve-Path $opsConfig).Path
$env:PYTHONPATH = (Resolve-Path .).Path
$expectedMetadata = (Resolve-Path .\test\acceptance\.runtime\workspace\mage_pipeline\metadata\data_quality_rules.yaml).Path
$actualMetadata = & $py -c "import sys; sys.path.insert(0, r'.\test\acceptance\.runtime\workspace\ops_console'); import rule_advisor; print(rule_advisor.METADATA_PATH.resolve())"
if ($LASTEXITCODE -ne 0 -or $actualMetadata.Trim() -ne $expectedMetadata) {
    throw 'Ops Console khong tro den TEST Metadata; dung lai va khong mo app'
}

$connection = & $py -c "import sys; sys.path.insert(0, r'.\test\acceptance\.runtime\workspace\ops_console'); from database import connect; c=connect(); print(c.info.dbname+'|'+c.info.user+'|'+c.info.host+'|'+str(c.info.port)); c.close()"
if ($LASTEXITCODE -ne 0 -or $connection.Trim() -ne 'tmdb_test_warehouse|tmdb_test_user|127.0.0.1|55432') {
    throw 'Ops Console khong ket noi dung TEST database; dung lai va khong mo app'
}

& $py -c "from dotenv import load_dotenv; import os; load_dotenv('.env'); print('Groq configured:', bool(os.getenv('GROQ_API_KEY'))); print('Gemini configured:', bool(os.getenv('GEMINI_API_KEY')))"
if ($LASTEXITCODE -ne 0) { throw 'Khong kiem tra duoc cau hinh LLM' }

$opsWorkingDirectory = (Resolve-Path $opsTarget).Path
Set-Location $opsWorkingDirectory
& $py -m streamlit run .\app.py --server.port 8502
```

Mở `http://localhost:8502`. Trong Ops Console có ba tab: **Cố vấn quy tắc AI**, **Danh mục quy tắc**, **Giám sát ETL**. Giao diện dùng nền tối và tông vàng; mã rule, tên cột CSV và trạng thái kỹ thuật vẫn giữ nguyên để đối chiếu.

**Vì sao phải chạy bản TEST:** Rule Advisor ghi Metadata theo vị trí module đang chạy. Block trên kiểm tra trước cả đường dẫn Metadata shadow lẫn database TEST; nếu một trong hai không khớp, dừng, không mở app. Không dùng terminal Ops Console để chạy SQL; dùng Control. Giữ terminal Ops Console mở cho đến khi xong các TC AI/Monitoring.

Ít nhất một dòng `Groq configured`/`Gemini configured` cần là `True` để gọi AI. Nếu cả hai là `False`, dừng các TC AI; không nhấn nút sinh rule và không ghi PASS.

Từ đây, trong các TC dùng cụm “Cố vấn quy tắc AI”, thao tác trên tab đầu của trang `http://localhost:8502`. Nội dung yêu cầu, hồ sơ dữ liệu và mẫu một số dòng CSV được gửi tới nhà cung cấp LLM đã cấu hình; chỉ dùng dữ liệu TMDB công khai, không nhập secret hoặc dữ liệu nhạy cảm.

### 3.7. Setup bắt buộc để TC03–TC04 khớp Expected

**Có thể dợt hôm nay rồi ngày mai chạy lại TC03–TC04.** Rule đã lưu không tự reset: nếu hôm nay bạn đã kích hoạt rule, ngày mai rule đó vẫn có thể ACTIVE và tác động lần chạy tiếp theo. Vì vậy, để mỗi buổi đều bắt đầu đúng expected, hãy chạy setup dưới đây **mỗi lần trước TC03**. Setup đưa Metadata TEST về baseline và nạp lại Stage; nó không xóa PostgreSQL volume hay lịch sử audit.

Nếu bỏ qua setup, trạng thái cũ vẫn còn: DRAFT hôm trước vẫn nằm trong Metadata, còn rule ACTIVE hôm trước có thể tiếp tục cách ly ID 380097. Đừng bắt đầu TC03/TC04 khi chưa hoàn tất các bước xác nhận bên dưới.

#### Lặp lại các bước này trước mỗi buổi dợt TC03–TC04

1. Nếu Ops Console đang mở, dừng bằng `Ctrl+C`.
2. Trong PowerShell **Control**, chạy block sau. Block sao lưu Metadata TEST hiện tại, thay bằng Metadata chuẩn trong source và đồng bộ các file pipeline cần cho một `etl_run_id` chung; không sửa source, không xóa database/audit/quarantine.

```powershell
Set-Location D:\DE-MiniProject-TMDB
$py = (Resolve-Path .\.venv_test\Scripts\python.exe).Path
$sourceMetadata = ".\mage_pipeline\metadata\data_quality_rules.yaml"
$testMetadata = ".\test\acceptance\.runtime\workspace\mage_pipeline\metadata\data_quality_rules.yaml"
$mageWorkspace = (Resolve-Path .\test\acceptance\.runtime\workspace\mage_pipeline).Path
$backupDir = ".\test\acceptance\.runtime\demo_backup"
if (-not (Test-Path $sourceMetadata -PathType Leaf)) { throw 'Khong tim thay source Metadata' }
if (-not (Test-Path $testMetadata -PathType Leaf)) { throw 'Khong tim thay TEST Metadata; chay isolation.py prepare truoc' }
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
Copy-Item $testMetadata (Join-Path $backupDir "data_quality_rules.before_TC03_$stamp.yaml")
Copy-Item $sourceMetadata $testMetadata -Force
Copy-Item .\mage_pipeline\data_loaders\create_etl_run_context.py (Join-Path $mageWorkspace 'data_loaders\create_etl_run_context.py') -Force
Copy-Item .\mage_pipeline\transformers\clean_movies_data.py (Join-Path $mageWorkspace 'transformers\clean_movies_data.py') -Force
Copy-Item .\mage_pipeline\transformers\clean_credits_data.py (Join-Path $mageWorkspace 'transformers\clean_credits_data.py') -Force
Copy-Item .\mage_pipeline\utils\run_context.py (Join-Path $mageWorkspace 'utils\run_context.py') -Force
Copy-Item .\mage_pipeline\utils\data_quality_rule_engine.py (Join-Path $mageWorkspace 'utils\data_quality_rule_engine.py') -Force
Copy-Item .\mage_pipeline\utils\control_audit.py (Join-Path $mageWorkspace 'utils\control_audit.py') -Force
Copy-Item .\mage_pipeline\data_exporters\export_movies_to_postgres.py (Join-Path $mageWorkspace 'data_exporters\export_movies_to_postgres.py') -Force
Copy-Item .\mage_pipeline\data_exporters\export_credits_to_postgres.py (Join-Path $mageWorkspace 'data_exporters\export_credits_to_postgres.py') -Force
Copy-Item .\mage_pipeline\pipelines\tmdb_ingestion\metadata.yaml (Join-Path $mageWorkspace 'pipelines\tmdb_ingestion\metadata.yaml') -Force
Write-Host 'Da reset TEST Metadata va dong bo pipeline; database va audit khong bi xoa.'
```

3. Đảm bảo TEST stack đang chạy:

```powershell
& $py .\test\acceptance\isolation.py up
if ($LASTEXITCODE -ne 0) { throw 'TEST stack chua san sang; dung lai va xu ly loi' }
```

4. Khởi động lại riêng Mage TEST để nạp graph mới; PostgreSQL và volume vẫn giữ nguyên:

```powershell
docker restart tmdb_test_acceptance-mage-1
```

Chờ Mage mở lại tại `http://127.0.0.1:16789`, rồi tiếp tục.

5. Trong Mage TEST, chạy `tmdb_ingestion` Full Load với Metadata baseline vừa khôi phục. Đây là bước đưa Stage về đúng dữ liệu đầu vào TC03; chờ cả Movies và Credits hoàn tất.
6. Trong Control, xác nhận baseline:

```powershell
Invoke-TestSQL "
SELECT
    (SELECT COUNT(*) FROM stage.stg_tmdb_movies) AS movies,
    (SELECT COUNT(*) FROM stage.stg_tmdb_credits) AS credits,
    (SELECT COUNT(*) FROM stage.stg_tmdb_movies WHERE id = 380097) AS movie_380097;
"
```

Chỉ bắt đầu TC03 khi kết quả là **Movies = 4.803, Credits = 4.803, movie_380097 = 1**. Nếu khác, dừng và xử lý trước; không tiếp tục rồi cố khớp Expected.

7. Mở lại Ops Console bằng block 3.6. Trong **Danh mục quy tắc**, xác nhận Metadata đã về baseline: `MOVIES_RELEASE_DATE_REQUIRED` đang **DISABLED**, không còn rule demo cũ do người dùng thêm. Các rule baseline khác vẫn có thể ACTIVE.
8. Tiếp tục TC03. Sau khi lưu rule AI, nó phải hiện là **DRAFT/Đã tắt**; Stage vẫn phải giữ ID 380097. Trong TC04, chỉ sau khi rule đó thành **ACTIVE/Đang áp dụng** mới chạy Full Load; khi đó Movies dự kiến còn 4.802 và ID 380097 được ghi vào quarantine.

**Điều được reset và không được reset:**

- Reset: chỉ TEST Metadata về rule baseline; Full Load thay Stage bằng kết quả baseline.
- Không reset: PostgreSQL TEST volume, các audit/quarantine cũ và lịch sử ETL. Lịch sử run/quarantine vẫn còn để tra cứu; KPI và các bảng/biểu đồ “lần chạy gần nhất” chỉ hiển thị run mới nhất.
- Không chạy `isolation.py down` hay `prepare` để làm setup này. `down` xóa volume database; `prepare` chỉ dùng lần đầu khi chưa có `.runtime`.

Đây là bước setup lặp lại trước mỗi lần demo TC03–TC04, không phải thao tác người xem cần làm giữa các nút trong TC03/TC04. Backup `data_quality_rules.before_TC03_*.yaml` được giữ trong `.runtime\demo_backup` nếu cần phục hồi thủ công.

### 3.8. Hướng dẫn đầy đủ ba tab Ops Console và điều kiện từng nút

Streamlit chạy lại toàn bộ trang sau mỗi thao tác. Đây là hành vi bình thường, không phải nút bị hỏng. Chờ trang tải xong; thông báo xanh/đỏ trên trang là kết quả thao tác. Nếu một thao tác báo lỗi, đọc thông báo trước, không bấm liên tục vì thao tác lưu có thể đã ghi Metadata/audit.

#### Tab 1 – Cố vấn quy tắc AI

**Mục đích:** xem hồ sơ CSV nguồn, nhờ AI đề xuất một rule Metadata, kiểm tra nội dung và thực hiện các bước lưu/duyệt. Tab này **không tự chạy pipeline**. Thống kê CSV ở đây là hồ sơ tính từ file nguồn, không phải số dòng hiện có trong PostgreSQL.

**Rule đã lưu có thể được nạp lại vào Advisor.** Bộ chọn **Rule đã lưu cần tiếp tục** chỉ liệt kê rule DRAFT/VALIDATED thuộc tập dữ liệu đang chọn, mới nhất trước. Chọn một rule rồi nhấn **Nạp rule đã chọn**; khung trạng thái phía dưới phải hiện đúng `rule_id`, dataset, version và approval status trước khi tiếp tục. Rule chưa lưu chỉ tồn tại trong phiên hiện tại; nếu đóng/khởi động lại ứng dụng trước khi lưu thì phải đề xuất lại.

| Thành phần/nút | Tác dụng | Điều kiện và khi nào dùng |
|---|---|---|
| **Tập dữ liệu** | Chọn `movies` hoặc `credits`; cập nhật profile, cột mẫu và dataset gửi trong yêu cầu AI. | Chọn đúng tập dữ liệu mà rule cần kiểm tra. Không đổi dataset giữa lúc kiểm tra rule và lưu/duyệt; dataset trong rule phải khớp lựa chọn. |
| **Rule đã lưu cần tiếp tục** | Liệt kê các rule DRAFT/VALIDATED đã có trong Metadata của tập dữ liệu đang chọn; rule mới nhất nằm đầu danh sách. | Chọn đúng `rule_id`, version và trạng thái. Việc chọn chưa nạp rule vào Advisor cho tới khi nhấn nút bên dưới. |
| **Nạp rule đã chọn** | Đưa rule đã lưu từ Metadata vào phiên Advisor để tiếp tục duyệt, kể cả sau khi mở lại ứng dụng. | Chỉ bật khi đã chọn một rule DRAFT/VALIDATED. Sau khi nạp, xác nhận khung trạng thái hiện đúng `rule_id`, dataset, version và trạng thái. ACTIVE/DISABLED không nạp ở đây. |
| **Xem thống kê chi tiết và 5 dòng mẫu** | Mở/đóng số ô trống, kiểu cột và 5 dòng mẫu đầu trong CSV. | Chỉ để quan sát; không thay đổi dữ liệu hay rule. Tên cột kỹ thuật như `release_date` phải giữ đúng trong rule. |
| **Mô tả yêu cầu chất lượng dữ liệu** | Nhập điều kiện nghiệp vụ bằng ngôn ngữ tự nhiên. | Viết rõ dataset, cột, điều kiện, hành vi khi vi phạm (`QUARANTINE`, `WARNING_KEEP` hoặc chính sách được hỗ trợ). Prompt không được yêu cầu SQL/Python tùy ý. Không để trống. |
| **Đề xuất quy tắc** | Gọi LLM, phân tích profile CSV và hiển thị giải thích/YAML đề xuất. | Chỉ dùng khi ít nhất một LLM provider đã cấu hình, có kết nối/quota, CSV đọc được và prompt hợp lệ. Nút hiện sẵn nhưng có thể thất bại do API key, mạng, quota hoặc phản hồi không đúng schema. Nếu thất bại, đọc lỗi màu đỏ; chưa có rule mới được lưu. |
| **Kiểm tra quy tắc** | Validate cấu trúc rule AI vừa đề xuất trong phiên hiện tại; chưa ghi Metadata/audit. | Chỉ dùng với rule mới chưa lưu. Nếu báo lỗi, sửa yêu cầu và đề xuất lại; không lưu bản lỗi. |
| **Lưu bản nháp** | Ghi rule vào Metadata TEST ở trạng thái `DRAFT`, `enabled=false`, đồng thời ghi audit vào PostgreSQL TEST. | Chỉ dùng với rule mới đã kiểm tra. Sau khi lưu, rule xuất hiện trong bộ chọn rule đã lưu và Catalog; không cần đề xuất lại để tiếp tục. Nếu cùng ID đang ACTIVE thì lưu bị từ chối; nếu cùng ID là trạng thái không hoạt động thì hệ thống tạo version kế tiếp. |
| **Xác nhận đã kiểm tra** | Chuyển rule đã lưu từ DRAFT sang `VALIDATED` trong Metadata TEST và ghi audit. | Chỉ hiện cho rule DRAFT đã lưu/nạp vào Advisor. Sau thao tác, trạng thái của rule đang mở đổi sang VALIDATED. |
| **Phê duyệt và kích hoạt** | Chuyển rule đã lưu từ `VALIDATED` sang `ACTIVE`, `enabled=true`; lần chạy Mage sau có thể áp dụng rule. | Chỉ hiện cho rule VALIDATED đã lưu/nạp vào Advisor. Trước khi bấm, đối chiếu `rule_id`, dataset, version và nội dung rule trong Catalog. |

**Thứ tự khuyến nghị:** chọn dataset → xem profile/mẫu → nhập yêu cầu → **Đề xuất quy tắc** → đọc giải thích và YAML → **Kiểm tra quy tắc** → **Lưu bản nháp** → xác minh `rule_id`/version ở Catalog → chọn lại trong **Rule đã lưu cần tiếp tục** → **Nạp rule đã chọn** → **Xác nhận đã kiểm tra** → xác minh VALIDATED trong Catalog → nếu cần, nạp lại rule VALIDATED → **Phê duyệt và kích hoạt** → xác minh ACTIVE trong Catalog → mới chạy Mage.

**Lưu ý phiên:** sau khi đóng/khởi động lại ứng dụng, draft chưa lưu mất khỏi phiên và phải đề xuất lại. Draft đã lưu vẫn còn trong Metadata TEST; chọn đúng rule DRAFT/VALIDATED trong bộ chọn rồi nhấn **Nạp rule đã chọn** để tiếp tục. Không nạp ACTIVE/DISABLED để duyệt lại; các trạng thái này được kiểm tra/tắt trong Catalog.

#### Tab 2 – Danh mục quy tắc

**Mục đích:** xem danh sách tất cả rule hiện có trong Metadata TEST, trạng thái bật/tắt và trạng thái phê duyệt; chọn một rule để xem YAML kỹ thuật. Đây là tab xác nhận rule đã lưu/chuyển trạng thái đúng hay chưa.

| Thành phần/nút | Tác dụng | Điều kiện và khi nào dùng |
|---|---|---|
| Bảng danh mục | Hiện mã rule, mã nghiệp vụ, dataset, version, ngày tạo, severity, trạng thái áp dụng và approval status; rule mới nhất được xếp trên cùng. | Sau mỗi thao tác lưu/validate/approve/disable, chờ Streamlit chạy lại rồi xác nhận tại đây. `ACTIVE` phải đi cùng “Đang áp dụng”; DRAFT/VALIDATED/DISABLED phải ở trạng thái tắt. |
| **Chọn quy tắc để xem chi tiết** | Chọn một rule; danh sách sắp mới nhất trước và nhãn gồm rule ID/dataset/version/trạng thái. Bên dưới hiển thị YAML đầy đủ. | Đối chiếu đúng `rule_id`, dataset và version trước khi tắt; không chọn chỉ theo vị trí dòng. |
| **Tắt quy tắc** | Chuyển rule ACTIVE thành `DISABLED`, `enabled=false`; lưu Metadata và audit. Không xóa rule, không xóa audit/quarantine đã tạo. | Chỉ dùng khi Catalog đang hiển thị chính rule đó là ACTIVE/Đang áp dụng. Nếu chưa ACTIVE, thao tác không hợp lệ. Sau khi tắt, chạy lại Mage mới kiểm tra được hành vi; dữ liệu Stage hiện tại không tự sửa ngay. |

UI hiện không có nút **Sửa**, **Xóa**, hoặc **Kích hoạt lại**. Muốn đổi điều kiện, tắt rule ACTIVE cũ rồi đề xuất/lưu/validate/approve rule mới. Không sửa YAML thủ công trong lúc demo; nếu cần chuẩn bị lại trạng thái TC03–TC04, chạy setup mục 3.7.

#### Tab 3 – Giám sát ETL

**Mục đích:** đọc lịch sử audit trong PostgreSQL TEST để thấy các lần chạy, số dòng được giữ/cách ly, kết quả rule, lỗi và watermark. Tab này chỉ đọc; nó không chạy pipeline và không kích hoạt rule.

| Thành phần/điều khiển | Tác dụng | Cách dùng/giới hạn |
|---|---|---|
| Thẻ KPI đầu trang | Hiện quy trình/trạng thái/thời lượng và tổng số dòng đọc/nạp/cách ly của đúng một lần chạy `tmdb_ingestion`, gồm Movies và Credits. | Một block tạo `etl_run_id` chung ở đầu pipeline; hai dataset và kết quả rule cùng ghi dưới ID này. Caption hiển thị giờ Việt Nam (UTC+7); nếu run chưa có thống kê dataset, số dòng hiện `—`. |
| Bộ lọc **Quy trình** | Lọc biểu đồ trạng thái lịch sử và bảng lịch sử. | Chọn `Tất cả` hoặc pipeline cần xem. Không làm đổi KPI/latest-run panels. |
| Bộ lọc **Tập dữ liệu** | Lọc biểu đồ trạng thái lịch sử và bảng lịch sử. | Chọn Movies/Credits hoặc `Tất cả`. Không làm đổi KPI/latest-run panels. |
| Bộ lọc **Trạng thái** | Lọc biểu đồ trạng thái lịch sử và bảng lịch sử. | Dùng để tập trung lần chạy cần trình bày. Không làm đổi KPI/latest-run panels. |
| **Khoảng ngày chạy** | Chọn khoảng ngày để thu hẹp biểu đồ trạng thái lịch sử và bảng lịch sử. | Chọn cả ngày bắt đầu và kết thúc; nếu muốn xem mọi ngày, xóa/reset bộ lọc ngày. Bộ lọc không tác động KPI, hai biểu đồ latest-run, hai bảng thống kê latest-run hoặc quarantine. |
| Biểu đồ **Số lần chạy theo trạng thái** | Cho biết lịch sử run thành công/thất bại theo từng quy trình. | Đếm mỗi `etl_run_id` một lần; Full Load Movies+Credits là một run. Các bộ lọc phía trên được áp dụng. |
| Biểu đồ **Số dòng nạp theo tập dữ liệu — lần chạy Mage gần nhất** | So sánh số dòng đọc từ nguồn, nạp vào Stage và cách ly của cả Movies lẫn Credits trong cùng lần chạy Mage mới nhất. | Hai dataset có cùng `etl_run_id`; caption hiển thị ID, trạng thái và giờ Việt Nam (UTC+7). Không cộng dồn và không đổi theo bộ lọc lịch sử. |
| Biểu đồ **Kết quả quy tắc — lần chạy Mage gần nhất** | Cho biết trong run mới nhất, mỗi rule/version đã cảnh báo-giữ dòng hay cách ly bao nhiêu dòng. | Chỉ lấy kết quả của `etl_run_id` đang ghi ở biểu đồ dòng; không cộng dồn các ngày/run cũ. Nếu run không ghi kết quả rule thì hiện thông báo. |
| Bảng **Lịch sử chạy** | Cho xem run, trạng thái, thời gian, nguồn, rule hash và số dòng theo dataset. | Bộ lọc run áp dụng. Một `etl_run_id` có thể có nhiều dòng dataset; dashboard đếm run một lần và dùng chung ID để đối chiếu SQL. |
| Bảng **Thống kê ETL theo tập dữ liệu — lần chạy gần nhất** | Hiện đọc/giữ/cách ly/chuẩn hóa/cảnh báo theo từng dataset trong run mới nhất. | Chỉ có số liệu của `etl_run_id` ghi trong KPI/caption, không cộng dồn lịch sử. |
| Bảng **Kết quả quy tắc — lần chạy Mage gần nhất** | Hiện kết quả failed/warned/rejected theo rule/version/dataset của cùng run mới nhất. | Chỉ có số liệu của run mới nhất; dùng bảng Lịch sử chạy để xem các run cũ. |
| Bảng **Dữ liệu bị cách ly** và bộ chọn bản ghi | Liệt kê reject gần đây; khi chọn một `reject_id`, hiển thị key, raw record và lý do. | Có giới hạn 500 reject mới nhất. Không có reject là bình thường nếu chưa chạy rule QUARANTINE hoặc lần chạy không có lỗi phù hợp. Reject cũ vẫn còn sau khi disable rule. |
| Bảng **Các lần chạy thất bại** | Hiện chi tiết những run có status FAILED và lỗi ghi nhận. | Nếu bảng trống thì không có FAILED trong 500 run đang truy vấn; xem log Mage cho lỗi block chưa ghi audit. |
| Bảng **Mốc dữ liệu tăng dần** | Hiện watermark theo pipeline. | Chỉ đọc mốc LSET; không đồng nghĩa Loader đã lọc nguồn theo watermark. |
| Tải lại trang / **Rerun** | Chạy lại truy vấn để nạp audit mới nhất. | Thực hiện sau khi Mage hoàn tất; nếu tab đang mở trước run, dữ liệu có thể chưa tự cập nhật. Không cần khởi động lại Docker chỉ để refresh. |

Với Full Load `tmdb_ingestion`, biểu đồ latest-run hiển thị cả Movies và Credits. Pipeline `tmdb_incremental` chỉ xử lý Movies nên nếu đó là pipeline vừa chạy gần nhất, chỉ có dataset Movies là đúng.

**Nếu bấm nút nhưng không thấy tác dụng:** kiểm tra app đang chạy tại `localhost:8502`, đợi Streamlit hoàn tất rerun, đọc thông báo lỗi, xác nhận đúng TEST Metadata/database, và kiểm tra status trong Catalog. Nút sinh AI cần API/provider; nút Save/Validate/Approve cần đúng trạng thái chuyển tiếp; nút Disable chỉ hợp lệ với ACTIVE. Trong Giám sát ETL, các control là bộ lọc để xem lại dữ liệu, không phải lệnh chạy ETL.

---

# PHẦN B – ETL DEMO

## 4. TC01 – Full Load với dữ liệu hợp lệ

### Mục đích

Kiểm tra hệ thống đọc CSV Movies/Credits, làm sạch và nạp dữ liệu vào PostgreSQL Stage.

### Cách thực hiện

1. Mở trình duyệt và vào `http://127.0.0.1:16789`.
2. Trong danh sách Pipelines, chọn `tmdb_ingestion`.
3. Quan sát hai nhánh Movies và Credits.
4. Nhấn **Run pipeline now**.
5. Chờ các block của cả hai nhánh chạy xong.
6. Kiểm tra trạng thái và log của các block Loader, Transformer, Exporter.

Sơ đồ khái quát:

```text
Movies:
load_tmdb_movies
      ↓
clean_movies_data
      ↓
export_movies_to_postgres

Credits:
load_tmdb_credits
      ↓
clean_credits_data
      ↓
export_credits_to_postgres
```

### Kiểm tra kết quả bằng SQL

```powershell
Invoke-TestSQL "
SELECT
    (SELECT COUNT(*) FROM stage.stg_tmdb_movies) AS movies,
    (SELECT COUNT(*) FROM stage.stg_tmdb_credits) AS credits;
"
```

Expected trên database TEST vừa tạo:

| Bảng | Số dòng |
|---|---:|
| `stage.stg_tmdb_movies` | 4.803 |
| `stage.stg_tmdb_credits` | 4.803 |

### Lời trình bày

> “Đầu tiên, nhóm em chạy Full Load để nạp dữ liệu TMDB vào PostgreSQL. Pipeline được chia thành hai nhánh Movies và Credits. Mỗi nhánh thực hiện Loader, Transformer và Exporter. Sau khi chạy thành công, nhóm kiểm tra số dòng ở Stage để xác nhận dữ liệu đã được nạp đầy đủ.”

### Bằng chứng cần lưu

- Ảnh pipeline `tmdb_ingestion`.
- Ảnh trạng thái các block đã chạy.
- Ảnh kết quả SQL có Movies = 4.803 và Credits = 4.803.

---

## 5. TC02 – Dữ liệu trùng lặp, thiếu trường bắt buộc và ngày sai

### 5.1. Chạy unit test cho Transformer

Trong PowerShell:

```powershell
& $py -m pytest `
    -c .\test\acceptance\pytest.ini `
    .\test\acceptance\test_31_cleaners.py -q
```

Bộ test gọi các hàm Transformer thật trên DataFrame fixture và kiểm tra sáu trường hợp:

| Test | Input | Expected |
|---|---|---|
| MC01 | Movies có dòng trùng hoàn toàn | Bỏ dòng trùng |
| MC02 | Movies thiếu `id` hoặc `title` | Bỏ dòng không hợp lệ |
| MC03 | `release_date` sai định dạng | Chuyển thành `NaT` |
| MC04 | Credits trùng hoặc thiếu `movie_id` | Bỏ dòng trùng/thiếu khóa |
| MC05 | DataFrame rỗng nhưng có schema | Xử lý được và giữ schema |
| MC06 | Thiếu cột bắt buộc | Phát sinh lỗi rõ ràng |

Kỳ vọng: sáu test chạy và các assertion đạt. Nếu output thực tế khác, lưu output thật; không ghi PASS khi pytest báo lỗi.

**Phân biệt:** Đây là unit test chạy hàm Transformer với dữ liệu mô phỏng; nó không thay thế bằng chứng chạy pipeline Mage.

### 5.2. Đối chiếu dữ liệu lỗi có thật trong CSV

Mở file:

```text
data/raw/tmdb_5000_movies.csv
```

Tìm ID `380097`. Bản ghi có Title `America Is Still the Place`, nhưng `release_date` trống.

Kiểm tra sau Full Load:

```powershell
Invoke-TestSQL "
SELECT id, title, release_date
FROM stage.stg_tmdb_movies
WHERE id = 380097;
"
```

Expected:

- Có bản ghi ID `380097`.
- `release_date` là `NULL` trong PostgreSQL.

Metadata hiện tại có rule `MOVIES_RELEASE_DATE_PARSE`: giá trị ngày sai được coerce thành NULL và giữ lại với warning. Rule `MOVIES_RELEASE_DATE_REQUIRED` đang DISABLED nên ID 380097 vẫn ở Stage. TC03–TC04 sẽ dùng AI Advisor để thử thay đổi chính sách này mà không sửa Python.

### Lời trình bày

> “Nhóm em kiểm tra các trường hợp dữ liệu trùng, thiếu trường bắt buộc và ngày phát hành không hợp lệ. Dòng trùng bị loại bỏ; bản ghi thiếu ID hoặc Title bị loại bỏ; ngày phát hành không parse được chuyển thành NaT thay vì làm dừng toàn bộ bước làm sạch. Ở quy tắc hiện tại, bản ghi thiếu ngày vẫn được giữ ở Stage để tầng dbt xử lý thành Date Unknown.”

---

## 6. TC03 – Dùng Cố vấn quy tắc AI để tạo và lưu rule

### Mục đích

Để AI đề xuất Metadata Rule từ yêu cầu nghiệp vụ, kiểm tra rule trước khi lưu và chứng minh AI **chỉ tạo DRAFT**, chưa tự thay đổi ETL.

### Tình huống A – Thiếu ngày phát hành: cách xử lý QUARANTINE

Đã xác nhận ở TC02, CSV có phim ID `380097` bị thiếu `release_date`. Dùng tình huống thật này để kiểm chứng rule.

1. Mở `http://localhost:8502` và chọn tab **Cố vấn quy tắc AI**.
2. Ở mục **Tập dữ liệu**, chọn **Phim (movies)**.
3. Các thẻ trên cùng là số liệu đọc trực tiếp từ CSV nguồn, chưa phải số dòng đã nạp vào Stage. Mở **Xem thống kê chi tiết và 5 dòng mẫu**, tìm trường `release_date`; xem số ô trống và mẫu ngày phát hành.
4. Trong ô yêu cầu, dán:

   ```text
   Với dataset movies, phim phải có release_date hợp lệ. Nếu release_date bị thiếu hoặc không parse được thì không nạp dòng đó vào Stage, đưa dòng vào quarantine và giữ nguyên dữ liệu gốc cùng lý do vi phạm. Chỉ đề xuất một Metadata Rule với expression là JSON object chính xác {"operator":"IS_NOT_NULL","field":"release_date"}; operator phải là chuỗi IS_NOT_NULL, không được thiếu hoặc là null. on_failure=QUARANTINE, on_success=KEEP, enabled=false và approval_status=DRAFT. Không đề xuất operator hoặc expression nào khác.
   ```

5. Nhấn **Đề xuất quy tắc**. Chờ nội dung rule xuất hiện bên dưới.
6. Kiểm tra JSON/YAML trước khi làm tiếp:
   - `dataset` là `movies`.
   - `fields`/`expression` kiểm tra `release_date` (operator dự kiến `IS_NOT_NULL`).
   - `on_failure` là `QUARANTINE`.
   - `enabled` là `false`, `approval_status` là `DRAFT`.
   - Ghi lại chính xác `rule_id` hiển thị trong YAML; sẽ dùng mã này để tìm và nạp đúng rule sau khi lưu.
   - Không có Python, SQL, shell hoặc expression lạ.
7. Nếu AI trả sai trường, tập dữ liệu, hành động hoặc cấu trúc, **không lưu**. Sửa yêu cầu rồi nhấn **Đề xuất quy tắc** lại; kiểm tra kết quả mới.
8. Nhập tên người thao tác và lý do thay đổi trong hai ô bên dưới rule.
9. Nhấn **Kiểm tra quy tắc**. Bước này kiểm tra rule trong phiên giao diện, chưa ghi trạng thái vào Metadata. Chỉ tiếp tục nếu UI báo kiểm tra thành công.
10. Nhấn **Lưu bản nháp**. Đây mới là thao tác lưu rule vào Metadata TEST và ghi audit.
11. Mở tab **Danh mục quy tắc**. Rule mới nhất nằm trên cùng; tìm đúng `rule_id` vừa ghi lại từ YAML ở bước 6. Xác nhận dataset là **Phim (movies)**, **Trạng thái = Đã tắt**, **Phê duyệt = Bản nháp (DRAFT)** và version đúng; không chọn theo vị trí dòng nếu mã không khớp.
12. Quay lại tab **Cố vấn quy tắc AI**. Trong **Rule đã lưu cần tiếp tục**, chọn đúng `rule_id`/version vừa lưu rồi nhấn **Nạp rule đã chọn**. Xác nhận khung trạng thái hiện đúng rule DRAFT; giữ phiên này để sang TC04.

**Lưu ý về nút:** **Kiểm tra quy tắc** chỉ kiểm tra bản đang ở phiên giao diện. **Lưu bản nháp** mới ghi rule. **Xác nhận đã kiểm tra** và **Phê duyệt và kích hoạt** là hai bước tiếp theo ở TC04. Không kích hoạt khi chưa xem kỹ rule.

### Kiểm tra lưu DRAFT và không làm đổi Stage

Trong terminal **Control**:

```powershell
Invoke-TestSQL "
SELECT rule_id, old_version, new_version, old_status, new_status,
       changed_by, change_reason, changed_at
FROM control.etl_rule_change_audit
ORDER BY changed_at DESC
LIMIT 5;
"

Invoke-TestSQL "
SELECT COUNT(*) AS movies,
       COUNT(*) FILTER (WHERE id = 380097) AS movie_380097
FROM stage.stg_tmdb_movies;
"
```

Kết quả mong đợi: audit mới nhất có `new_status = DRAFT`; Stage chưa thay đổi so với TC01 (baseline 4.803, trong đó ID 380097 vẫn còn).

Để xác nhận DRAFT được ghi đúng vào TEST Metadata, mở `test\acceptance\.runtime\workspace\mage_pipeline\metadata\data_quality_rules.yaml` và tìm `rule_id` vừa ghi nhận. Không mở/sửa file source `mage_pipeline\metadata\data_quality_rules.yaml`.

### Ghi chú cho TC04 – Biến thể WARNING_KEEP

Không tạo biến thể này trong TC03. Prompt đầy đủ và toàn bộ thao tác từ đề xuất đến kích hoạt đã đặt ngay tại **TC04, Phần C**; khi demo tới đó, không cần quay lại TC03.

### Nếu AI không sinh được rule

- Nếu báo thiếu API key, lỗi mạng/quota hoặc JSON/YAML không hợp lệ, ghi lại thông báo lỗi không chứa key; không khẳng định rule đã được tạo.
- Nếu không thấy các nút sau khi sinh rule, kiểm tra nội dung đề xuất có xuất hiện hay chưa. Các nút chỉ hiện sau khi AI tạo được bản nháp.
- Nếu **Lưu bản nháp** báo lỗi audit/database, kiểm tra tab **Danh mục quy tắc** và audit SQL; không tự sửa file YAML để làm cho giao diện trông như đã lưu.

### Lời trình bày

> “Ở bước này, AI chỉ là người đề xuất. Nhóm đưa yêu cầu nghiệp vụ và hồ sơ dữ liệu vào Advisor, sau đó tự kiểm tra field, biểu thức và cách xử lý vi phạm. Rule chỉ được lưu ở trạng thái DRAFT nên chưa thể ảnh hưởng đến lần nạp dữ liệu.”

---

## 7. TC04 – Duyệt, chạy, đổi cách xử lý và tắt rule AI

### Phần A – DRAFT → VALIDATED → ACTIVE

1. Trong tab **Cố vấn quy tắc AI**, chọn đúng `rule_id`/version DRAFT đã lưu ở TC03 trong **Rule đã lưu cần tiếp tục**, rồi nhấn **Nạp rule đã chọn**. Nếu TC03 vừa nạp rule và khung trạng thái vẫn đang hiện đúng rule thì không cần nạp lần nữa.
2. Xác nhận khung trạng thái đang hiện đúng `rule_id`, dataset **Phim (movies)**, version và **Bản nháp (DRAFT)**. Nhấn **Xác nhận đã kiểm tra**. Nút này ghi trạng thái VALIDATED vào Metadata TEST; khác với **Kiểm tra quy tắc** chỉ kiểm tra rule mới chưa lưu trong phiên.
3. Mở **Danh mục quy tắc**, tìm đúng `rule_id` và version. Xác nhận **Phê duyệt = Đã kiểm tra (VALIDATED)** và **Trạng thái = Đã tắt**.
4. Quay về **Cố vấn quy tắc AI**. Nếu khung trạng thái chưa còn hiện rule VALIDATED, chọn lại đúng rule/version trong bộ chọn và nhấn **Nạp rule đã chọn**. Sau đó nhấn **Phê duyệt và kích hoạt**.
5. Mở lại **Danh mục quy tắc**. Chỉ tiếp tục khi đúng rule có **Phê duyệt = Đã duyệt, đang áp dụng (ACTIVE)** và **Trạng thái = Đang áp dụng**.
6. Chụp rule và ghi lại `rule_id`/`version`; sẽ dùng chúng để đối chiếu kết quả ETL.
7. Trước khi chạy Mage ở Phần B, xác nhận rule vừa kích hoạt chưa tác động ngược lên Stage hay các run cũ. Thay `PASTE_QUARANTINE_RULE_ID` bằng đúng `rule_id` đã ghi ở bước 6:

```powershell
Invoke-TestSQL "
WITH latest_movies_run AS (
    SELECT r.etl_run_id
    FROM control.etl_runs r
    JOIN control.etl_dataset_stats d USING (etl_run_id)
    WHERE r.pipeline_name = 'tmdb_ingestion'
      AND d.dataset_name = 'movies'
    ORDER BY r.started_at DESC
    LIMIT 1
)
SELECT
    (SELECT COUNT(*) FROM stage.stg_tmdb_movies WHERE id = 380097) AS movie_380097_in_stage,
    COALESCE((
        SELECT SUM(rr.warned_rows)
        FROM control.etl_rule_results rr
        JOIN latest_movies_run lr USING (etl_run_id)
        WHERE rr.rule_id = 'PASTE_QUARANTINE_RULE_ID'
    ), 0) AS ai_rule_warned_rows_before_new_run,
    COALESCE((
        SELECT SUM(rr.rejected_rows)
        FROM control.etl_rule_results rr
        JOIN latest_movies_run lr USING (etl_run_id)
        WHERE rr.rule_id = 'PASTE_QUARANTINE_RULE_ID'
    ), 0) AS ai_rule_quarantined_rows_before_new_run;
"
```

Kết quả trước Phần B phải là `movie_380097_in_stage = 1`, hai số của AI rule bằng `0`. Đây là kiểm tra **trước lần chạy mới**; chỉ truy vấn này chưa chứng minh pipeline đã áp dụng rule.
Truy vấn chỉ kiểm tra rule AI vừa tạo. Rule nền `MOVIES_RELEASE_DATE_PARSE` vẫn có `WARNING_KEEP` cho ngày thiếu/sai và có thể ghi nhận warning riêng.

**Lời nói với cô:**

> “Rule phải qua hai cổng của con người: validate cấu trúc/nghiệp vụ, rồi mới approve và kích hoạt. AI không tự chuyển trạng thái sang ACTIVE.”

### Phần B – Chạy Full Load và chứng minh dòng bị quarantine

1. Mở Mage TEST `http://127.0.0.1:16789`.
2. Chọn pipeline `tmdb_ingestion`, nhấn **Run pipeline now**.
3. Chờ cả Movies và Credits hoàn thành; ghi Mage Run ID và trạng thái các block.
4. Trong terminal **Control**, chạy:

```powershell
Invoke-TestSQL "
SELECT COUNT(*) AS movies,
       COUNT(*) FILTER (WHERE release_date IS NULL) AS missing_release_date,
       COUNT(*) FILTER (WHERE id = 380097) AS movie_380097
FROM stage.stg_tmdb_movies;
"

Invoke-TestSQL "
WITH latest_movies AS (
    SELECT r.etl_run_id
    FROM control.etl_runs r
    JOIN control.etl_dataset_stats d USING (etl_run_id)
    WHERE r.pipeline_name = 'tmdb_ingestion'
      AND d.dataset_name = 'movies'
    ORDER BY r.started_at DESC
    LIMIT 1
)
SELECT r.etl_run_id, r.status, d.dataset_name,
       d.rows_read, d.rows_accepted, d.rows_rejected, d.rows_warned
FROM control.etl_runs r
JOIN control.etl_dataset_stats d USING (etl_run_id)
JOIN latest_movies USING (etl_run_id);
"

Invoke-TestSQL "
WITH latest_movies AS (
    SELECT r.etl_run_id
    FROM control.etl_runs r
    JOIN control.etl_dataset_stats d USING (etl_run_id)
    WHERE r.pipeline_name = 'tmdb_ingestion'
      AND d.dataset_name = 'movies'
    ORDER BY r.started_at DESC
    LIMIT 1
)
SELECT rr.etl_run_id, rr.dataset_name, rr.rule_id, rr.rule_version,
       rr.checked_rows, rr.failed_rows, rr.warned_rows, rr.rejected_rows
FROM control.etl_rule_results rr
JOIN latest_movies USING (etl_run_id)
ORDER BY rr.dataset_name, rr.rule_id;
"

Invoke-TestSQL "
WITH latest_movies AS (
    SELECT r.etl_run_id
    FROM control.etl_runs r
    JOIN control.etl_dataset_stats d USING (etl_run_id)
    WHERE r.pipeline_name = 'tmdb_ingestion'
      AND d.dataset_name = 'movies'
    ORDER BY r.started_at DESC
    LIMIT 1
)
SELECT reject_id, etl_run_id, dataset_name, source_file, source_row_number,
       business_key, raw_record, violations, rejected_at
FROM control.etl_rejects
JOIN latest_movies USING (etl_run_id)
WHERE business_key->>'id' = '380097'
ORDER BY rejected_at DESC
LIMIT 5;
"
```

Expected với đúng CSV gốc:

- Movies = 4.802; ID 380097 không còn trong Stage.
- Run vẫn có thể là `SUCCESS`: quarantine là kết quả xử lý dữ liệu theo rule, không phải lỗi làm hỏng cả pipeline.
- `etl_dataset_stats` cho Movies ghi số đọc/nhận/reject; `etl_rule_results` cho rule AI ghi `rejected_rows`.
- `etl_rejects` giữ dòng gốc và `violations`, gồm `rule_id`/version/lý do.
- Credits không bị rule Movies làm thay đổi.

5. Trên Ops Console, mở **Giám sát ETL**:
   - Nếu Ops Console đang chạy từ trước khi nhận bản cập nhật này: nhấn `Ctrl+C` trong terminal Ops Console để dừng app, rồi chạy block cập nhật bên dưới tại PowerShell Ops Console. Block chỉ cập nhật mã ứng dụng/theme, không chép Metadata source đè lên Metadata TEST.
     ```powershell
     Set-Location D:\DE-MiniProject-TMDB
     $opsWorkingDirectory = (Resolve-Path .\test\acceptance\.runtime\workspace\ops_console).Path
     New-Item -ItemType Directory -Force -Path (Join-Path $opsWorkingDirectory '.streamlit') | Out-Null
     Copy-Item .\ops_console\app.py (Join-Path $opsWorkingDirectory 'app.py') -Force
     Copy-Item .\ops_console\chart_data.py (Join-Path $opsWorkingDirectory 'chart_data.py') -Force
     Copy-Item .\ops_console\database.py (Join-Path $opsWorkingDirectory 'database.py') -Force
     Copy-Item .\ops_console\rule_advisor.py (Join-Path $opsWorkingDirectory 'rule_advisor.py') -Force
     Copy-Item .\ops_console\.streamlit\config.toml (Join-Path $opsWorkingDirectory '.streamlit\config.toml') -Force
     Set-Location $opsWorkingDirectory
     & $py -m streamlit run .\app.py --server.port 8502
     ```
   - Sau mỗi lần chạy pipeline, tải lại trang hoặc chọn **Rerun** trong Streamlit để đọc audit mới nhất.
   - Trên cùng có **Quy trình gần nhất**, **Trạng thái run**, **Thời lượng run**, **Dòng đọc từ nguồn**, **Dòng nạp vào Stage** và **Dòng bị cách ly**. KPI cộng Movies+Credits trong cùng `etl_run_id` được tạo đầu pipeline; caption hiển thị ID và giờ Việt Nam (UTC+7).
   - **Biểu đồ kiểm soát ETL**:
     1. **Số lần chạy theo trạng thái**: lịch sử run theo quy trình để nhìn tỉ lệ run thành công/thất bại; mỗi `etl_run_id` chỉ tính một lần. Bộ lọc lịch sử áp dụng vào biểu đồ này.
     2. **Số dòng nạp theo tập dữ liệu — lần chạy Mage gần nhất**: so sánh Movies và Credits trong cùng một lần chạy; từng dataset có số đọc, nạp vào Stage và cách ly riêng. Hai nhóm dùng chung `etl_run_id` để đối chiếu SQL.
     3. **Kết quả quy tắc — lần chạy Mage gần nhất**: số cảnh báo/giữ dòng và cách ly theo rule/version trong cùng run mới nhất. Hai biểu đồ gần nhất không cộng dồn lịch sử và không bị bộ lọc lịch sử làm đổi run đang hiển thị.
   - **Lịch sử chạy**: tìm run theo pipeline/tập dữ liệu/trạng thái/ngày. Các bộ lọc áp dụng cho biểu đồ trạng thái và bảng lịch sử, không áp dụng cho KPI, hai biểu đồ và hai bảng “lần chạy Mage gần nhất”.
   - **Thống kê ETL theo tập dữ liệu** và **Kết quả quy tắc** đều thuộc cùng `etl_run_id` mới nhất. Đối chiếu ID giữa KPI, biểu đồ và hai bảng này với SQL để chắc chắn đang xem cùng một lần chạy.
   - **Dữ liệu bị cách ly**: chọn ID 380097 để xem khóa định danh, dữ liệu gốc và lý do vi phạm.
   - **Cách ly (QUARANTINE)** không phải xóa: rule chặn dòng vi phạm khỏi Stage nhưng lưu bản ghi gốc và lý do trong `control.etl_rejects`. Ngược lại, `WARNING_KEEP` vẫn giữ dòng trong Stage và ghi nhận cảnh báo.
`4.803` là số dòng trong CSV Movies nguồn/giá trị tham chiếu sau Full Load, không chứng minh dữ liệu đã được nạp trong phiên hiện tại. Chỉ kết luận đã nạp sau khi chạy Mage và đối chiếu `etl_run_id`, Stage và audit.

6. Đối chiếu `etl_run_id`/rule/version giữa SQL, biểu đồ và bảng; chụp ảnh làm evidence.

**Đây là cách xem dòng không được nạp do vi phạm rule.** Không tìm dòng đó ở Stage; lý do và payload nằm trong `control.etl_rejects`, còn số đếm nằm trong `control.etl_dataset_stats`/`control.etl_rule_results`.

### Phần C – Đổi chính sách: QUARANTINE → WARNING_KEEP

Không có nút **Edit** để sửa trực tiếp rule đã sinh. Cách thay đổi an toàn trong giao diện là disable rule cũ, dùng AI đề xuất một DRAFT mới với chính sách mới, rồi duyệt/kích hoạt rule mới.

1. Mở **Danh mục quy tắc**, chọn rule AI đang áp dụng, xác nhận đúng `rule_id`, rồi nhấn **Tắt quy tắc**.
2. Xác nhận rule hiện **Trạng thái = Đã tắt** và **Phê duyệt = Đã tắt (DISABLED)**. Không xóa dòng khỏi YAML.
3. Vào **Cố vấn quy tắc AI**, chọn **Phim (movies)**. Trong ô **Mô tả yêu cầu chất lượng dữ liệu**, dán:

   ```text
   Với dataset movies, nếu release_date bị thiếu hoặc không hợp lệ thì giữ nguyên dòng trong Stage, chỉ ghi warning. Chỉ đề xuất một Metadata Rule với expression là JSON object chính xác {"operator":"IS_NOT_NULL","field":"release_date"}; operator phải là chuỗi IS_NOT_NULL, không được thiếu hoặc là null. on_failure=WARNING_KEEP, on_success=KEEP, enabled=false và approval_status=DRAFT. Không đề xuất operator hoặc expression nào khác.
   ```

4. Nhấn **Đề xuất quy tắc**. Kiểm tra YAML có `expression.operator = IS_NOT_NULL`, `expression.field = release_date`, `on_failure = WARNING_KEEP`, `on_success = KEEP`, `enabled = false` và `approval_status = DRAFT`. Nếu thiếu/sai trường hoặc AI vẫn trả `QUARANTINE`, không lưu; sửa yêu cầu rồi đề xuất lại.
5. Nhập tên người thao tác và lý do. Nhấn **Kiểm tra quy tắc**; chỉ khi báo thành công mới nhấn **Lưu bản nháp**. Đến đây rule được lưu DRAFT nhưng vẫn chưa áp dụng vào ETL.
6. Ghi lại `rule_id` từ YAML. Trong Catalog, tìm đúng mã đó (rule mới nhất nằm trên cùng), xác nhận dataset Movies, version mới, DRAFT và Đã tắt.
7. Quay lại Advisor, trong **Rule đã lưu cần tiếp tục** chọn đúng `rule_id`/version DRAFT rồi nhấn **Nạp rule đã chọn**. Xác nhận khung trạng thái đúng rule, sau đó nhấn **Xác nhận đã kiểm tra**.
8. Trong Catalog xác nhận đúng mã/version là VALIDATED/Đã tắt. Quay lại Advisor; nếu khung trạng thái chưa hiện rule VALIDATED, chọn và nạp lại đúng rule/version, rồi nhấn **Phê duyệt và kích hoạt**.
9. Chạy lại `tmdb_ingestion` Full Load trong Mage TEST.
10. Chờ pipeline xong, quay lại **Giám sát ETL** và nhấn **Rerun** hoặc tải lại trang; sau đó chạy lại bốn truy vấn ở Phần B.

Expected:

- Movies = 4.803; ID 380097 vẫn nằm trong Stage với `release_date = NULL`.
- Rule WARNING_KEEP mới có `warned_rows` cho bản ghi vi phạm; `rejected_rows = 0` cho rule này.
- Không có reject mới cho ID 380097 ở run WARNING_KEEP này; quarantine từ run trước vẫn được giữ lại làm lịch sử.
- **Giám sát ETL** hiển thị run mới; biểu đồ kết quả xử lý phân biệt số dòng WARNING_KEEP và QUARANTINE theo rule/version.

**Lời nói với cô:**

> “Cùng một điều kiện dữ liệu, nhóm đổi chính sách từ loại khỏi Stage sang giữ lại và cảnh báo. Dữ liệu không bị xóa khỏi lịch sử quarantine cũ; mỗi lần chạy có run/rule version để so sánh.”

### Phần D – Tắt rule (thao tác “gỡ” trên giao diện)

1. Vào **Danh mục quy tắc**, chọn rule WARNING_KEEP đang áp dụng.
2. Nhấn **Tắt quy tắc**.
3. Xác nhận rule chuyển sang **Đã tắt (DISABLED)**; quy tắc này sẽ không được Rule Engine thực thi ở lần chạy sau.
4. Chạy Full Load thêm một lần và xác nhận ID 380097 vẫn được giữ theo các rule còn ACTIVE; quarantine/audit cũ không bị xóa.
5. Trong terminal Control, xác nhận kết quả và lịch sử cũ:

```powershell
Invoke-TestSQL "
SELECT COUNT(*) AS movies,
       COUNT(*) FILTER (WHERE id = 380097) AS movie_380097
FROM stage.stg_tmdb_movies;
"

Invoke-TestSQL "
SELECT COUNT(*) AS prior_quarantine_records
FROM control.etl_rejects
WHERE business_key->>'id' = '380097';
"

Invoke-TestSQL "
SELECT rule_id, old_status, new_status, changed_at
FROM control.etl_rule_change_audit
ORDER BY changed_at DESC
LIMIT 10;
"

Invoke-TestSQL "
WITH latest_movies_run AS (
    SELECT r.etl_run_id
    FROM control.etl_runs r
    JOIN control.etl_dataset_stats d USING (etl_run_id)
    WHERE r.pipeline_name = 'tmdb_ingestion'
      AND d.dataset_name = 'movies'
    ORDER BY r.started_at DESC
    LIMIT 1
),
tc04_ai_rules(rule_id) AS (
    VALUES ('PASTE_QUARANTINE_RULE_ID'), ('PASTE_WARNING_RULE_ID')
)
SELECT
    (SELECT COUNT(*) FROM stage.stg_tmdb_movies WHERE id = 380097) AS movie_380097_in_stage,
    COALESCE((
        SELECT SUM(rr.warned_rows)
        FROM control.etl_rule_results rr
        JOIN latest_movies_run lr USING (etl_run_id)
        JOIN tc04_ai_rules ai USING (rule_id)
    ), 0) AS tc04_ai_warning_rows,
    COALESCE((
        SELECT SUM(rr.rejected_rows)
        FROM control.etl_rule_results rr
        JOIN latest_movies_run lr USING (etl_run_id)
        JOIN tc04_ai_rules ai USING (rule_id)
    ), 0) AS tc04_ai_quarantined_rows,
    (
        SELECT COUNT(*)
        FROM control.etl_rejects q
        JOIN latest_movies_run lr USING (etl_run_id)
        WHERE q.business_key->>'id' = '380097'
          AND EXISTS (
              SELECT 1
              FROM jsonb_array_elements(q.violations) AS v(item)
              JOIN tc04_ai_rules ai ON ai.rule_id = v.item->>'rule_id'
          )
    ) AS tc04_ai_reject_records_in_latest_run;
"
```

Thay hai giá trị `PASTE_..._RULE_ID` bằng đúng ID đã ghi ở Phần A và Phần C. Với CSV gốc, `movies = 4803`, `movie_380097 = 1`; các cột `tc04_ai_*` phải bằng `0`, còn quarantine từ run cũ vẫn được giữ trong lịch sử. Phạm vi truy vấn là hai rule AI TC04: rule nền `MOVIES_RELEASE_DATE_PARSE` vẫn có thể ghi warning cho ngày phát hành thiếu, nên không kết luận rằng **mọi rule** đều không warning. Chụp **Danh mục quy tắc**, **Giám sát ETL** và kết quả SQL.

**Không có nút xóa vật lý trong giao diện hiện tại.** **Tắt quy tắc** là cách ngừng áp dụng mà vẫn giữ Metadata/audit; dữ liệu cách ly cũng không bị xóa. Không xóa trực tiếp YAML trong buổi demo. Khi cần thay đổi logic, tắt rule cũ rồi tạo bản nháp mới bằng AI.

### Nếu Mage block thất bại thay vì quarantine một dòng

- Mở Mage run vừa tạo, chọn block FAILED và lưu log/lỗi hiển thị.
- Một dòng bị `QUARANTINE` là run xử lý thành công có reject evidence; không gọi đó là pipeline failure.
- `FAIL_PIPELINE` làm Rule Engine ném lỗi trước exporter. Khi đó Mage là nơi xem lỗi block; không mặc định sẽ có `control.etl_runs` row vì audit được ghi ở exporter.
- Không tiếp tục dashboard/dbt như thể run thành công. Sửa hoặc disable rule trong TEST, rồi chạy lại sau khi đã ghi evidence.

### Lời trình bày tổng kết TC04

> “Nhóm đã dùng AI tạo quy tắc, con người kiểm tra/phê duyệt, sau đó kiểm chứng tác động trên dữ liệu thật. Ba biểu đồ cho thấy trạng thái các lần chạy, số dòng được giữ/cách ly theo tập dữ liệu và kết quả theo phiên bản quy tắc. Bảng dữ liệu cách ly vẫn cho phép truy ngược bản ghi gốc cùng lý do. Khi đổi từ QUARANTINE sang WARNING_KEEP, biểu đồ cho thấy hành động theo từng phiên bản; khi tắt quy tắc, rule dừng chạy nhưng audit và lịch sử vẫn còn.”

### Bằng chứng cần lưu

- Profile và rule DRAFT do AI sinh.
- Catalog trước/sau VALIDATED, ACTIVE, DISABLED.
- Mage Run ID/log và SQL trước/sau.
- Giám sát ETL: ba biểu đồ về trạng thái lần chạy, dòng được giữ/cách ly và kết quả theo rule/version; các bảng chi tiết và bản ghi gốc bị cách ly.
- Audit change history.

---

## 8. TC05 – Incremental Load và Watermark

### Bước 1 – Khôi phục batch CSV gốc vào workspace TEST

```powershell
& $py .\test\acceptance\scenario_data.py restore
```

Lệnh `restore` chép batch có sẵn từ `data/raw/tmdb_new_batch.csv` vào workspace TEST. Nó không tự ghi dữ liệu vào PostgreSQL.

### Bước 2 – Kiểm tra trước khi chạy

```powershell
Invoke-TestSQL "
SELECT COUNT(*) AS total_movies
FROM stage.stg_tmdb_movies;
"

Invoke-TestSQL "
SELECT id, title
FROM stage.stg_tmdb_movies
WHERE id IN (999991, 999992);
"
```

Expected trước incremental:

- Total Movies = 4.803.
- Hai ID 999991 và 999992 chưa xuất hiện.

### Bước 3 – Ghi nhận Watermark trước khi chạy

```powershell
Invoke-TestSQL "
SELECT pipeline_name, lset
FROM control.etl_watermark
WHERE pipeline_name = 'tmdb_incremental';
"
```

Chụp ảnh kết quả để so sánh sau khi chạy.

### Bước 4 – Chạy pipeline Incremental

1. Mở Mage TEST tại `http://127.0.0.1:16789`.
2. Chọn pipeline `tmdb_incremental`.
3. Quan sát graph:

```text
get_watermark
      ↓
load_new_batch
      ↓
export_incremental_stage
      ↓
update_watermark
```

4. Nhấn **Run pipeline now**.
5. Đợi `export_incremental_stage` hoàn thành.
6. Xác nhận `update_watermark` chạy sau exporter.
7. Lưu Run ID, trạng thái và log của lần chạy.

### Bước 5 – Kiểm tra số lượng sau chạy

```powershell
Invoke-TestSQL "
SELECT
    COUNT(*) AS total_movies,
    COUNT(DISTINCT id) AS unique_ids,
    COUNT(*) FILTER (WHERE id IN (999991, 999992)) AS new_movies
FROM stage.stg_tmdb_movies;
"
```

Expected:

| Chỉ tiêu | Kết quả |
|---|---:|
| Total Movies | 4.805 |
| Unique IDs | 4.805 |
| New Movies | 2 |

### Bước 6 – Kiểm tra giá trị của hai phim mới

```powershell
Invoke-TestSQL "
SELECT
    id,
    title,
    budget,
    revenue,
    revenue - budget AS profit
FROM stage.stg_tmdb_movies
WHERE id IN (999991, 999992)
ORDER BY id;
"
```

Expected cho mỗi phim:

- Budget = 100.000.000.
- Revenue = 500.000.000.
- Profit = 400.000.000.

### Bước 7 – Kiểm tra Watermark sau chạy

```powershell
Invoke-TestSQL "
SELECT pipeline_name, lset
FROM control.etl_watermark
WHERE pipeline_name = 'tmdb_incremental';
"
```

Đối chiếu LSET trước và sau. Chỉ kết luận watermark đã cập nhật nếu giá trị query thực tế thể hiện sự thay đổi.

### Bước 8 – Kiểm tra chạy lại cùng batch (tùy chọn)

Nếu còn thời gian, chạy lại `tmdb_incremental` với cùng batch gốc. Sau đó chạy lại câu SQL đếm ở Bước 5.

Expected nếu upsert hoạt động đúng: hai ID vẫn chỉ có một bản ghi mỗi ID; tổng số dòng không tăng thêm lần nữa.

### Lời trình bày

> “Nhóm em chuẩn bị một batch CSV gồm hai phim mới. Pipeline đọc thông tin watermark, đọc batch, thực hiện upsert vào Stage theo khóa ID và cập nhật watermark sau khi exporter hoàn thành. Sau khi chạy, số phim tăng từ 4.803 lên 4.805; hai ID mới xuất hiện và không phát sinh ID trùng. Đây là mô phỏng incremental bằng batch CSV của phiên bản hiện tại; loader chưa dùng LSET/CET để lọc các bản ghi nguồn.”

### Bằng chứng cần lưu

- Ảnh graph `tmdb_incremental`.
- Ảnh trạng thái các block thành công.
- Ảnh watermark trước/sau.
- Ảnh SQL 4.805 dòng, 4.805 unique IDs, 2 phim mới.
- Ảnh chi tiết hai bản ghi 999991 và 999992.

---

# PHẦN C – DBT VÀ DATA WAREHOUSE

## 9. TC06 – Build lại Data Warehouse bằng dbt

Sau khi hoàn tất ETL và Incremental Load, cần build lại dbt để dữ liệu mới được đưa vào DDS trước khi mở Power BI hoặc AI.

### Cách thực hiện

Trong PowerShell tại thư mục gốc:

```powershell
& $py .\test\acceptance\isolation.py dbt-build
if ($LASTEXITCODE -ne 0) {
    throw 'dbt chưa thành công; xem log trong test/acceptance/.runtime trước khi tiếp tục'
}
```

`dbt-build` của project tự chạy các bước:

1. `dbt build` – chạy models, seeds và tests.
2. `dbt build` lần nữa – kiểm tra khả năng rebuild.
3. `dbt docs generate` – tạo tài liệu/metadata.

Log được lưu trong:

```text
test/acceptance/.runtime/
    dbt_build.log
    dbt_rebuild.log
    dbt_docs.log
```

### Kiểm tra Fact Movie

```powershell
Invoke-TestSQL "
SELECT
    COUNT(*) AS movies,
    COUNT(*) FILTER (WHERE is_finance_valid = 1) AS valid_movies,
    SUM(revenue) FILTER (WHERE is_finance_valid = 1) AS valid_revenue,
    SUM(profit) FILTER (WHERE is_finance_valid = 1) AS total_profit
FROM dds.fact_movie;
"
```

Đối chiếu:

- Sau Full Load gốc: Movies = 4.803.
- Sau Incremental thành công và dbt build: Movies dự kiến = 4.805; Valid Movies dự kiến tăng thêm 2 so với snapshot gốc vì cả hai batch record có Budget và Revenue lớn hơn 0.
- Valid Revenue dự kiến tăng 1.000.000.000 USD.
- Total Profit dự kiến tăng 800.000.000 USD.

Nếu kết quả không đúng, kiểm tra lại Stage, dbt build, snapshot và quy tắc `is_finance_valid` trước khi kết luận Dashboard sai.

### Lời trình bày

> “Sau khi Mage cập nhật Stage, nhóm chạy dbt để chuẩn hóa dữ liệu và tạo các Dimension, Bridge và Fact. Nhóm kiểm tra số dòng và các chỉ tiêu tài chính ở `dds.fact_movie` để xác nhận dữ liệu mới đã được phản ánh trong Data Warehouse.”

---

# PHẦN D – POWER BI DASHBOARD

## 10. TC07 – Mở Dashboard và Refresh dữ liệu TEST

### Bước 1 – Tạo bản sao PBIX

Từ file:

```text
powerbi_dashboard/TMDB_Movie_Dashboard.pbix
```

Dùng **File → Save As** để lưu bản sao:

```text
TMDB_Movie_Dashboard_DEMO_TEST.pbix
```

Không ghi đè PBIX gốc đã nộp.

### Bước 2 – Chuyển nguồn sang PostgreSQL TEST

Trong bản sao PBIX:

1. Chọn **File → Options and settings → Data source settings**.
2. Chọn nguồn PostgreSQL đang được report sử dụng.
3. Chọn **Change Source** nếu tùy chọn này khả dụng.
4. Thay server thành `127.0.0.1:55432`.
5. Thay database thành `tmdb_test_warehouse`.
6. Nếu Power Query yêu cầu, mở **Transform data → Data source settings** để cập nhật nguồn tương ứng.
7. Khi Power BI hỏi credentials, chọn phương thức PostgreSQL Database và nhập:
   - User: `tmdb_test_user`.
   - Password: lấy từ cấu hình cục bộ `test/acceptance/.runtime/isolated.json`.
8. Không chụp hoặc chia sẻ màn hình có mật khẩu.

Nếu không thể đổi nguồn mà không làm hỏng PBIX, dừng thao tác và dùng PBIX trên nguồn hiện tại. Không sửa file PBIX gốc sát giờ demo.

### Bước 3 – Refresh

1. Chọn **Home → Refresh**.
2. Chờ tất cả bảng nạp xong.
3. Kiểm tra không có hộp thoại lỗi.
4. Đặt slicer về All để xem toàn bộ dữ liệu.
5. Nếu muốn lưu bản copy sau Refresh, nhấn `Ctrl + S`.

**Lưu ý:** PBIX có thể đang dùng Import mode và lưu snapshot cũ. Chỉ kết luận dữ liệu mới đã lên Dashboard sau khi Refresh thành công trên đúng database TEST.

## 11. TC08 – Kiểm tra KPI tổng quan

Mở trang **Movie Portfolio Overview** và đưa Country, Year, Genre về All.

Sáu chỉ số chính:

| KPI | Ý nghĩa |
|---|---|
| Movies | Số phim trong Fact theo ngữ cảnh lọc |
| Valid Movies | Phim có Budget và Revenue lớn hơn 0 (`is_finance_valid = 1`) |
| Valid Revenue | Tổng Revenue của phim tài chính hợp lệ |
| Profit | Revenue trừ Budget trên phim tài chính hợp lệ |
| Median ROI | Trung vị ROI từng phim hợp lệ |
| Pct Over Budget | Tỷ lệ phim hợp lệ có Revenue lớn hơn Budget |

Baseline tham chiếu của snapshot TMDB gốc trong tài liệu project:

| KPI | Giá trị tham chiếu |
|---|---:|
| Movies | 4.803 |
| Valid Movies | 3.229 |
| Valid Revenue | Khoảng 391,49 tỷ USD |
| Profit | Khoảng 260,22 tỷ USD |
| Median ROI | Khoảng 130,0% |
| Pct Over Budget | Khoảng 75,5% |

Sau Incremental và dbt build, Movies dự kiến là 4.805, Valid Movies tăng thêm 2, Valid Revenue tăng 1 tỷ USD, Profit tăng 800 triệu USD so với baseline gốc. Các KPI khác phải được tính lại theo dữ liệu thực tế; không tự cộng thủ công nếu định nghĩa measure có bộ lọc riêng.

### SQL kiểm tra KPI độc lập

```powershell
Invoke-TestSQL "
SELECT
    COUNT(*) AS movies,
    COUNT(*) FILTER (WHERE is_finance_valid = 1) AS valid_movies,
    SUM(revenue) FILTER (WHERE is_finance_valid = 1) AS valid_revenue,
    SUM(profit) FILTER (WHERE is_finance_valid = 1) AS total_profit,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY roi
    ) FILTER (WHERE is_finance_valid = 1) * 100 AS median_roi_pct,
    COUNT(*) FILTER (
        WHERE is_finance_valid = 1 AND is_revenue_over_budget = 1
    ) * 100.0 / NULLIF(
        COUNT(*) FILTER (WHERE is_finance_valid = 1), 0
    ) AS pct_over_budget
FROM dds.fact_movie;
"
```

Đối chiếu Power BI và SQL trong cùng snapshot, cùng bộ lọc và cùng Allocation Mode. Số hiển thị có thể được làm tròn; so sánh nên dùng giá trị gốc nếu có thể.

### Lời trình bày

> “Nhóm kiểm tra sáu KPI tổng quan. Valid Movies chỉ tính phim có ngân sách và doanh thu lớn hơn 0. Profit được xác định bằng Revenue trừ Budget. Khi hai phim mới được nạp và dbt build lại, số lượng phim và các chỉ tiêu tài chính phải thay đổi tương ứng. Nhóm đối chiếu KPI trên Power BI với truy vấn độc lập ở Data Warehouse.”

## 12. TC09 – Kiểm tra bộ lọc Dashboard

Trên Dashboard, thực hiện:

1. Country = `United States of America`.
2. Year = `2014`.
3. Genre = `Action`.
4. Quan sát KPI và biểu đồ.
5. Chụp ảnh bộ lọc và kết quả.
6. Xóa filter, đưa lại về All.

Mốc tham chiếu trong checklist cũ của project với snapshot gốc và cấu hình Full:

- Valid Revenue khoảng 13,84 tỷ USD.
- Profit khoảng 9,87 tỷ USD.

Chỉ dùng các số này khi cùng snapshot, filter và Allocation Mode. Nếu dữ liệu đã thay đổi, sử dụng SQL reference mới thay vì mặc định số baseline cũ.

### Lời trình bày

> “Nhóm kiểm tra khả năng lọc đa chiều. Khi thay đổi quốc gia, năm và thể loại, KPI và biểu đồ phải phản ánh tập phim thỏa mãn đồng thời các điều kiện đó.”

## 13. TC10 – Kiểm tra Weighted và Full

### Cách thực hiện

1. Mở trang **Companies & Countries** hoặc một biểu đồ hỗ trợ phân bổ Genre/Company/Country.
2. Tìm slicer **Allocation mode**.
3. Chọn `Weighted`.
4. Chụp biểu đồ và giá trị.
5. Chuyển sang `Full`.
6. Chụp lại biểu đồ.
7. So sánh hai kết quả.

### Expected

- **Weighted:** phân bổ Revenue, Budget, Profit qua Genre/Company/Country theo `weight_factor`.
- **Full:** mỗi nhóm liên kết nhận toàn bộ giá trị của phim.
- Tổng cộng qua các nhóm ở Full có thể lớn hơn tổng thực tế ở cấp phim do một phim có thể thuộc nhiều nhóm.
- Sáu KPI Overview theo grain phim không nên tự thay đổi chỉ vì đổi Allocation Mode.
- Bridge Keyword không dùng `weight_factor` như ba Bridge Genre/Company/Country.

### Lời trình bày

> “Weighted chia chỉ tiêu tài chính theo trọng số liên kết để hạn chế cộng lặp. Full ghi nhận toàn bộ giá trị của phim ở mỗi nhóm có liên kết. Vì vậy, tổng số liệu cộng theo nhóm ở Full có thể lớn hơn tổng thực tế của danh mục. Đây là khác biệt phương pháp phân bổ, không mặc định là lỗi.”

---

# PHẦN E – THAY ĐỔI ĐỊNH NGHĨA KPI

## 14. TC11 – So sánh Median ROI và ROI Overall

### Tình huống nghiệp vụ

Cô yêu cầu thay cách đánh giá ROI: thay vì Median ROI, muốn xem ROI Overall.

Hai định nghĩa khác nhau:

- **Median ROI:** trung vị ROI của từng phim hợp lệ.
- **ROI Overall:** tổng Profit chia tổng Budget của toàn bộ phim hợp lệ.

Công thức:

```text
Median ROI = MEDIAN(Profit_i / Budget_i)
ROI Overall = SUM(Profit) / SUM(Budget)
```

### Bước 1 – Chạy SQL so sánh hai định nghĩa

```powershell
Invoke-TestSQL "
WITH valid_movies AS (
    SELECT roi, profit, budget
    FROM dds.fact_movie
    WHERE is_finance_valid = 1
)
SELECT
    ROUND(
        (PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY roi) * 100)::numeric,
        2
    ) AS median_roi_pct,
    ROUND(
        (SUM(profit) / NULLIF(SUM(budget), 0) * 100)::numeric,
        2
    ) AS overall_roi_pct
FROM valid_movies;
"
```

Baseline tham chiếu của snapshot gốc: Median ROI khoảng 130,0%; ROI Overall khoảng 198,23%. Kết quả sau Incremental có thể khác.

### Bước 2 – Giải thích cách hệ thống cần xử lý khi định nghĩa thay đổi

Không chỉ đổi nhãn KPI. Nhóm cần:

1. Xác nhận công thức nghiệp vụ mới với người yêu cầu.
2. Xác định KPI được tính tại tầng nào: dbt/Data Warehouse hay DAX/Semantic Model.
3. Cập nhật truy vấn hoặc measure đúng tại tầng đó.
4. Cập nhật tài liệu định nghĩa KPI và test case.
5. Cập nhật truy vấn AI Companion nếu AI đang dùng KPI cũ.
6. Chạy lại dbt nếu thay đổi ở tầng dữ liệu; Refresh Power BI.
7. So sánh kết quả Power BI với SQL tham chiếu trên cùng snapshot/filter.

### Phần cần thao tác trong buổi demo

Trong buổi demo, chạy truy vấn SQL để cho cô thấy hai công thức trả về hai chỉ số khác nhau. Không cần sửa DAX trong PBIX gốc đã nộp để minh họa nguyên tắc thay đổi định nghĩa.

### Lời trình bày

> “Median ROI là trung vị ROI từng phim, trong khi ROI Overall là tổng lợi nhuận chia tổng ngân sách. Đây là hai chỉ số khác nhau về ý nghĩa nên không thể thay tên mà giữ nguyên công thức. Khi nghiệp vụ thay đổi, nhóm phải cập nhật logic tính, tài liệu KPI, test case và truy vấn AI liên quan; sau đó build/refresh và đối chiếu lại với SQL độc lập.”

---

# PHẦN F – AI COMPANION

## 15. Chuẩn bị và khởi chạy AI Companion

AI Companion là ứng dụng Streamlit trong thư mục `ai_assistant/`. Ứng dụng dùng dữ liệu từ PostgreSQL schema `dds`, hiển thị KPI/bảng đối chứng và gọi Groq hoặc Google Gemini để diễn giải.

### 15.1. Kiểm tra API key

File `.env` ở thư mục gốc cần có ít nhất một khóa được cấu hình:

- `GROQ_API_KEY`, hoặc
- `GEMINI_API_KEY`.

Có thể đặt `LLM_PROVIDER=groq` hoặc `LLM_PROVIDER=gemini`. Không đưa API key vào Markdown, Git, ảnh chụp hoặc nội dung gửi cho người khác.

Kiểm tra trạng thái key mà không in giá trị:

```powershell
& $ai -c "from dotenv import load_dotenv; import os; load_dotenv('.env'); print('Groq configured:', bool(os.getenv('GROQ_API_KEY'))); print('Gemini configured:', bool(os.getenv('GEMINI_API_KEY')))"
```

### 15.2. Tạo môi trường AI

Trong PowerShell mới, từ thư mục gốc:

```powershell
Set-Location D:\DE-MiniProject-TMDB

if (-not (Test-Path .\.venv_ai\Scripts\python.exe)) {
    py -3.12 -m venv .venv_ai
}

$ai = (Resolve-Path .\.venv_ai\Scripts\python.exe).Path
& $ai -m pip install --upgrade pip
& $ai -m pip install -r .\ai_assistant\requirements.txt
```

### 15.3. Cho AI kết nối PostgreSQL TEST

Đảm bảo đã chạy dbt build thành công trên `tmdb_test_warehouse`.

Trong cùng PowerShell dùng để chạy Streamlit, đọc cấu hình TEST và thiết lập biến môi trường:

```powershell
$cfg = Get-Content .\test\acceptance\.runtime\isolated.json -Raw | ConvertFrom-Json

$env:POSTGRES_DB = 'tmdb_test_warehouse'
$env:POSTGRES_USER = 'tmdb_test_user'
$env:POSTGRES_PASSWORD = $cfg.password
$env:POSTGRES_HOST = '127.0.0.1'
$env:POSTGRES_PORT = '55432'
```

Các biến môi trường trên được ưu tiên khi ứng dụng nạp `.env`; như vậy AI kết nối database TEST thay vì database chính.

### 15.4. Khởi chạy

```powershell
& $ai -m streamlit run .\ai_assistant\app.py
```

Mở trình duyệt tại:

```text
http://localhost:8501
```

Quan sát trạng thái dữ liệu ở Sidebar. Ứng dụng cần hiển thị đã kết nối và số lượng phim trong `dds.fact_movie`. Nếu hiện `Dữ liệu chưa sẵn sàng`, chưa tiếp tục phần AI; kiểm tra PostgreSQL, dbt build và các biến `POSTGRES_*`.

---

## 16. TC12 – AI tóm tắt KPI

### Cách thực hiện

1. Vào tab **Tóm tắt KPI**.
2. Để bộ lọc Country, Year, Genre ở mặc định (All).
3. Kiểm tra sáu KPI đang hiển thị.
4. Nhấn **Tạo tóm tắt**.
5. Chờ AI trả nội dung.
6. Mở **Căn cứ dữ liệu đối chiếu**.
7. Đối chiếu KPI và Top 5 phim với dữ liệu hiển thị.

### Expected

- AI tạo phần tóm tắt theo bộ lọc hiện tại.
- Nội dung giải thích các KPI chính.
- Có bảng căn cứ dữ liệu để người dùng kiểm tra số liệu đầu vào.
- Nếu không có API key hoặc API bị giới hạn, ghi nhận lỗi thực tế; không coi là PASS.

### Lời trình bày

> “AI Companion lấy KPI đã truy vấn từ PostgreSQL và dùng mô hình ngôn ngữ để diễn giải bằng ngôn ngữ tự nhiên. Người dùng có thể mở phần căn cứ dữ liệu để đối chiếu những con số mà AI sử dụng.”

## 17. TC13 – AI giải thích biểu đồ

### Cách thực hiện

1. Vào tab **Giải thích xu hướng**.
2. Trong nhóm biểu đồ trang Overview, chọn **Profit by Genre (Top 10)**.
3. Ở ô vấn đề/trọng tâm, nhập:

```text
Giải thích xu hướng lợi nhuận giữa các thể loại.
Nêu các nhóm có lợi nhuận cao và thấp.
Chỉ sử dụng số liệu trong bảng căn cứ.
Không tự suy diễn nguyên nhân khi chưa có bằng chứng.
```

4. Nhấn **Phân tích biểu đồ đã chọn**.
5. Chờ AI hoàn thành.
6. Mở phần **Căn cứ dữ liệu đối chiếu**.
7. Kiểm tra số liệu trong bảng căn cứ có khớp với nhận xét hay không.

### Expected

- AI giải thích xu hướng/nhóm có giá trị cao thấp.
- Có phần căn cứ dữ liệu PostgreSQL.
- Không tự khẳng định quan hệ nhân quả khi bảng dữ liệu chỉ thể hiện tương quan hoặc phân nhóm.

### Lời trình bày

> “AI truy vấn dữ liệu của biểu đồ từ PostgreSQL rồi diễn giải xu hướng. Nhóm mở bảng căn cứ để người dùng kiểm tra lại số liệu trước khi tin vào nhận xét. AI không được tự khẳng định nguyên nhân nếu dữ liệu chưa cung cấp đủ bằng chứng.”

## 18. TC14 – AI hỏi đáp dữ liệu bằng ngôn ngữ tự nhiên

### Cách thực hiện

1. Vào tab **Hỏi đáp dữ liệu**.
2. Nhấn câu hỏi mẫu có sẵn:

```text
Top 5 phim lợi nhuận cao nhất năm 2014?
```

3. Chờ hệ thống xử lý.
4. Xem câu trả lời và bảng kết quả.
5. Mở expander **Căn cứ dữ liệu**.
6. Đối chiếu câu hỏi, bảng dữ liệu và nội dung giải thích.

Một số câu hỏi mẫu khác có sẵn trong ứng dụng:

- So sánh ROI trung vị giữa phim Sequel và Adaptation?
- Tháng phát hành nào có tổng lợi nhuận cao nhất?
- Top 5 hãng phim có lợi nhuận phân bổ Weighted cao nhất?
- Doanh thu phim năm 2026 là bao nhiêu?

Câu hỏi năm 2026 hữu ích để kiểm tra giới hạn phạm vi: hệ thống phải báo không có dữ liệu phù hợp hoặc trả kết quả rỗng, không được tự tạo số liệu.

### Expected

- AI hiểu câu hỏi và lập kế hoạch truy vấn.
- Ứng dụng kiểm tra SQL chỉ đọc trước khi thực thi.
- Kết quả được truy vấn từ schema `dds`.
- Có bảng kết quả thực và phần giải thích.

### Lời trình bày

> “Người dùng có thể hỏi bằng ngôn ngữ tự nhiên thay vì tự viết SQL. Ứng dụng tạo truy vấn, kiểm tra truy vấn ở chế độ chỉ đọc rồi mới thực thi trên PostgreSQL. Kết quả trả về có bảng dữ liệu để người dùng đối chiếu.”

### Lưu ý trạng thái AI

Source có ứng dụng AI Companion và README mô tả ba tab nói trên. Tuy nhiên, `test/acceptance/test_35_ai.py` hiện vẫn đánh dấu AI01–AI04 là BLOCKED vì chưa có adapter/runtime evidence nghiệm thu theo mục yêu cầu AI. Vì vậy:

- Nếu chạy trực tiếp và có kết quả: trình bày đúng là prototype AI Companion chạy được trong môi trường demo.
- Nếu không gọi được LLM hoặc không kết nối được DB: ghi rõ BLOCKED/lỗi cấu hình, không mô tả là đã thành công.
- Không khẳng định acceptance test AI đã PASS khi chưa có kết quả nghiệm thu tương ứng.

---

# PHẦN G – LỜI DẪN TỔNG KẾT VÀ CÂU HỎI CÔ CÓ THỂ HỎI

## 19. Lời mở đầu

> “Nhóm em xin trình bày demo hệ thống phân tích dữ liệu phim TMDB 5000. Hệ thống được triển khai theo luồng CSV → Mage.ai → PostgreSQL → dbt → Data Warehouse → Power BI và AI Companion. Trong buổi demo, nhóm tập trung kiểm chứng ba nội dung: quy trình ETL với nhiều tình huống dữ liệu, tính đúng đắn của KPI trên Dashboard và khả năng AI hỗ trợ giải thích kết quả.”

## 20. Lời kết

> “Qua buổi demo, nhóm em đã kiểm tra quy trình từ dữ liệu nguồn đến kết quả phân tích. Về ETL, nhóm minh họa dữ liệu hợp lệ, dữ liệu không hợp lệ, thay đổi Data Quality Rule và Incremental Load. Về Dashboard, nhóm kiểm chứng KPI, bộ lọc và phương pháp phân bổ tài chính. Về AI, nhóm minh họa khả năng tổng hợp KPI, giải thích biểu đồ và hỏi đáp dữ liệu có căn cứ. Mục tiêu là không chỉ tạo ra báo cáo mà còn giúp người dùng kiểm tra và hiểu cách hình thành kết quả. Nhóm em xin kết thúc phần demo.”

## 21. Câu hỏi có thể được cô đặt ra

### Câu 1 – Nếu dữ liệu bị trùng thì xử lý thế nào?

**Trả lời:** Transformer loại bỏ các dòng trùng hoàn toàn. Với Incremental Movies, exporter sử dụng khóa `id` và cấu hình upsert để xử lý bản ghi có ID đã tồn tại. Kết luận về replay cần được xác nhận bằng lần chạy thực tế và so sánh trước/sau.

### Câu 2 – Nếu thêm, đổi hoặc gỡ một rule thì cần làm gì?

**Trả lời:** AI đề xuất rule ở DRAFT; người dùng kiểm tra, validate, lưu, rồi approve ACTIVE. Khi đổi chính sách, tắt rule cũ và tạo DRAFT phiên bản mới. Giao diện hiện có nút **Tắt quy tắc**, không có nút sửa/xóa trực tiếp; tắt rule giữ audit và ngừng thực thi. Sau đó chạy lại Mage và đối chiếu Stage, kết quả rule/dữ liệu cách ly; build dbt và làm mới Dashboard nếu dữ liệu phía sau thay đổi.

### Câu 3 – Nếu một dòng không được nạp thì xem lý do ở đâu?

**Trả lời:** Với `QUARANTINE` (cách ly), tab **Giám sát ETL** hiển thị số dòng đọc/giữ/cách ly; `control.etl_rejects` lưu dòng gốc và lý do vi phạm, còn `control.etl_rule_results` ghi rule/version và số dòng lỗi. Run vẫn có thể **Thành công (SUCCESS)** vì dòng đã được xử lý theo chính sách. Nếu block Mage **Thất bại (FAILED)** do lỗi thực thi, xem log của block trong Mage; không mặc định sẽ có bản ghi cách ly hoặc audit.

### Câu 4 – Nếu KPI thay đổi định nghĩa thì xử lý ra sao?

**Trả lời:** Xác nhận công thức nghiệp vụ mới; cập nhật logic tại tầng tính KPI (dbt hoặc DAX tùy vị trí triển khai); cập nhật tài liệu, test case và truy vấn AI; sau đó build/refresh và so sánh với SQL độc lập.

### Câu 5 – AI có tự đảm bảo câu trả lời chính xác không?

**Trả lời:** Không. AI hỗ trợ diễn giải kết quả; số liệu phải được truy vấn từ PostgreSQL và đối chiếu qua bảng căn cứ. Nếu dữ liệu không đủ, AI cần nói rõ giới hạn thay vì tự suy diễn.

### Câu 6 – Nếu dữ liệu sai từ ETL thì Dashboard có bị ảnh hưởng không?

**Trả lời:** Có. Sai dữ liệu đầu vào có thể làm sai số lượng phim, doanh thu, lợi nhuận hoặc phân nhóm. Vì vậy nhóm kiểm tra dữ liệu tại ETL, test/logic tại dbt, sau đó đối chiếu KPI trước khi Refresh Power BI.

### Câu 7 – Watermark có lọc dữ liệu mới theo LSET/CET không?

**Trả lời:** Ở phiên bản hiện tại, pipeline đọc và cập nhật watermark, nhưng Loader vẫn đọc toàn bộ batch CSV; watermark chưa được sử dụng để lọc bản ghi theo LSET/CET. Incremental hiện là mô phỏng batch tĩnh, chưa phải CDC.

---

# PHẦN H – XỬ LÝ SỰ CỐ VÀ KẾT THÚC

## 22. Sự cố thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `docker info` lỗi | Mở Docker Desktop, đợi Docker Engine hoạt động rồi chạy lại. |
| Mage TEST không mở ở cổng 16789 | Chạy `& $py .\test\acceptance\isolation.py ps`; kiểm tra container và log trước khi thử lại. |
| `prepare` báo `.runtime` đã tồn tại | Không chạy prepare lần nữa; dùng `up`/`ps` với runtime hiện tại. |
| Docker Compose báo thiếu `TMDB_TEST_PASSWORD` | Nạp `isolated.json` và gán `$env:TMDB_TEST_PASSWORD = $cfg.password` trong đúng PowerShell. |
| Ops Console báo `failed to resolve host 'postgres'` | Dừng Streamlit; chạy lại bước 3.6 để dùng config host `127.0.0.1:55432`, rồi mở lại Ops Console. |
| AI đề xuất rule sai hoặc không hợp lệ | Không Save DRAFT/không approve; chỉnh prompt, tạo lại, rồi kiểm tra `dataset`, `expression`, `on_failure`. |
| Dòng bị rule từ chối | Xem **Giám sát ETL → Dữ liệu bị cách ly**, rồi đối chiếu `control.etl_rejects` và `control.etl_rule_results`; run vẫn có thể SUCCESS. |
| Mage block FAILED | Lưu Run ID và log của block trong Mage; không kết luận có audit row nếu exporter chưa chạy. |
| SQL báo không có schema/table | Kiểm tra Full Load đã thành công và đang truy vấn đúng database `tmdb_test_warehouse`. |
| dbt build lỗi | Dừng trước khi Refresh Dashboard; đọc `dbt_build.log`, `dbt_rebuild.log`, `dbt_docs.log`. |
| Power BI vẫn hiện số cũ | Kiểm tra Data source settings, database, Import snapshot và kết quả Refresh. |
| AI báo chưa có dữ liệu | Kiểm tra dbt đã tạo `dds.fact_movie`, `POSTGRES_*` đang trỏ 55432, và nhấn nút Làm mới trong Sidebar. |
| AI không tạo được câu trả lời | Kiểm tra `GROQ_API_KEY`/`GEMINI_API_KEY`, provider/model, Internet và quota. Không in API key để debug. |

## 23. Dọn dẹp sau demo

1. Dừng Ops Console bằng `Ctrl + C` trong đúng PowerShell đang chạy Streamlit.
2. Nếu có chạy AI Companion, dừng ứng dụng đó bằng `Ctrl + C` trong terminal AI Companion.
3. Nếu cần trả TEST Metadata về rule ban đầu để chạy lại TC03–TC04, dùng setup mục 3.7. Block đó lưu Metadata hiện tại thành file backup trước khi chép baseline. Sau đó chạy Full Load để đưa Stage về trạng thái baseline. Audit/quarantine/history trong PostgreSQL vẫn còn.

Giữ TEST stack/volume nếu còn muốn xem lại run, quarantine hoặc tiếp tục demo. Chỉ khi đã lưu evidence và thật sự muốn xóa toàn bộ database TEST mới chạy:

```powershell
& $py .\test\acceptance\isolation.py down
if ($LASTEXITCODE -ne 0) { throw 'Khong dung duoc TEST stack' }
```

`down` xóa volume PostgreSQL TEST, gồm Stage, watermark, audit/quarantine và dữ liệu dbt. Đây là thao tác tùy chọn ở cuối demo, **không phải bước setup hoặc điều kiện để chạy các TC**. Không chạy `docker compose down -v` ở root project. Giữ log/ảnh; không chia sẻ `.runtime` vì có cấu hình mật khẩu.

## 24. Checklist hoàn tất trước buổi demo

- [ ] Docker Desktop chạy bình thường.
- [ ] Mage TEST mở được tại `127.0.0.1:16789`.
- [ ] PostgreSQL TEST kết nối được tại `127.0.0.1:55432`.
- [ ] Ops Console mở được tại `http://localhost:8502`, kết nối `tmdb_test_warehouse` và chỉnh đúng TEST Metadata.
- [ ] Full Load baseline: 4.803 Movies và 4.803 Credits; sau khi rule QUARANTINE cho ID 380097 hoạt động, Stage dự kiến còn 4.802 Movies và 4.803 Credits.
- [ ] Chạy unit test MC01–MC06.
- [ ] AI tạo rule DRAFT; người dùng validate/approve trước khi ACTIVE.
- [ ] Rule QUARANTINE loại ID 380097 khỏi Stage và lưu lý do/payload.
- [ ] Đổi sang WARNING_KEEP: ID 380097 còn trong Stage, có warning.
- [ ] Tắt quy tắc: lần chạy sau không áp dụng rule AI; audit và dữ liệu cách ly vẫn còn.
- [ ] Incremental: xuất hiện ID 999991 và 999992; tổng Movies là 4.805.
- [ ] Kiểm tra watermark trước và sau.
- [ ] `dbt-build` kết thúc với exit code 0.
- [ ] Power BI bản sao kết nối đúng DB TEST và Refresh thành công.
- [ ] Đã kiểm tra KPI, filter và Weighted/Full.
- [ ] Đã chạy SQL so sánh Median ROI và ROI Overall.
- [ ] AI Companion kết nối DDS và thử ba tab nếu API key hoạt động.
- [ ] Đã lưu ảnh Mage, SQL, Power BI, AI và log.
- [ ] Nếu kết thúc demo, TEST Metadata đã được khôi phục nếu cần.
- [ ] Không đưa `.env`, API key, mật khẩu hoặc `.runtime` lên Git/chia sẻ.

---

## 25. Nguồn hướng dẫn trong repository

Tài liệu này được tổng hợp từ các file có trong project ZIP:

- `README.md`
- `HUONG_DAN_CHAY_TONG_QUAT.md`
- `mage_pipeline/README_Ingestion.md`
- `mage_pipeline/pipelines/tmdb_ingestion/metadata.yaml`
- `mage_pipeline/pipelines/tmdb_incremental/metadata.yaml`
- `test/HUONG_DAN_CHAY_TEST.md`
- `test/acceptance/GUIDE_SCENARIOS.md`
- `test/acceptance/isolation.py`
- `test/acceptance/scenario_data.py`
- `test/acceptance/test_31_cleaners.py`
- `test/acceptance/test_35_ai.py`
- `powerbi_dashboard/README.md`
- `test/acceptance/CHECKLIST_POWERBI.md`
- `ai_assistant/README.md`

**Nguyên tắc cuối cùng:** chỉ ghi PASS khi thao tác đã chạy và kết quả thực tế khớp expected; nếu thiếu môi trường hoặc bằng chứng thì ghi BLOCKED. Không dùng số baseline cũ để thay cho kết quả của snapshot mới.
