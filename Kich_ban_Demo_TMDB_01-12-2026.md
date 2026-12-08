# KỊCH BẢN DEMO VÀ HƯỚNG DẪN THỰC HIỆN – TMDB DATA WAREHOUSE

**Nhóm:** Nhóm 5 – TMDB 5000  
**Ngày demo:** Thứ Ba, 01/12/2026  
**Thời lượng dự kiến:** 18–20 phút  
**Phạm vi cô yêu cầu:** ETL, Dashboard, AI giải thích kết quả; ETL phải có dữ liệu đúng/sai, tình huống thêm/gỡ rule và giải thích cách xử lý khi thay đổi định nghĩa KPI.

---

## 1. Mục tiêu và phạm vi demo

Luồng hệ thống:

```text
TMDB CSV
   ↓
Mage.ai – Loader / Transformer / Exporter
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
3. Khi thêm hoặc gỡ một Data Quality Rule, kết quả ETL thay đổi tương ứng.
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

### 3.3. Tạo môi trường Python dùng cho acceptance test và dbt

Chỉ tạo virtual environment nếu chưa có:

```powershell
if (-not (Test-Path .\.venv_test\Scripts\python.exe)) {
    py -3.12 -m venv .venv_test
}

$py = (Resolve-Path .\.venv_test\Scripts\python.exe).Path

& $py -m pip install --upgrade pip
& $py -m pip install -r .\test\acceptance\requirements.txt
& $py -m pip install "dbt-core==1.12.5" "dbt-postgres==1.11.0"
& $py -m pip check
```

Kết quả `pip check` mong đợi: `No broken requirements found.`

Không cần `Activate.ps1`; dùng trực tiếp biến `$py`. Khi mở PowerShell mới, phải khai báo lại:

```powershell
Set-Location D:\DE-MiniProject-TMDB
$py = (Resolve-Path .\.venv_test\Scripts\python.exe).Path
```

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

### 3.5. Chuẩn bị hàm chạy SQL nhanh trong PowerShell

Mỗi PowerShell mới cần nạp mật khẩu TEST vào biến môi trường từ file runtime. Không in mật khẩu ra màn hình và không chụp ảnh file này.

```powershell
$cfg = Get-Content .\test\acceptance\.runtime\isolated.json -Raw | ConvertFrom-Json
$env:TMDB_TEST_PASSWORD = $cfg.password

function Invoke-TestSQL {
    param([string]$Sql)

    docker compose `
        -p tmdb_test_acceptance `
        -f .\test\acceptance\compose.isolated.yaml `
        exec -T postgres `
        psql -U tmdb_test_user `
        -d tmdb_test_warehouse `
        -c $Sql
}
```

Kiểm tra kết nối:

```powershell
Invoke-TestSQL "SELECT current_database(), current_user;"
```

Expected: database `tmdb_test_warehouse`, user `tmdb_test_user`.

> Nếu Docker Compose báo thiếu `TMDB_TEST_PASSWORD`, kiểm tra đã chạy hai dòng đọc `isolated.json` và gán `$env:TMDB_TEST_PASSWORD` ở đúng PowerShell đang dùng hay chưa.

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

Transformer hiện tại dùng `pd.to_datetime(..., errors='coerce')`, nên giá trị không parse được thành `NaT`; bản ghi vẫn được giữ lại vì rule hiện tại chỉ loại bản ghi thiếu `id` hoặc `title`.

### Lời trình bày

> “Nhóm em kiểm tra các trường hợp dữ liệu trùng, thiếu trường bắt buộc và ngày phát hành không hợp lệ. Dòng trùng bị loại bỏ; bản ghi thiếu ID hoặc Title bị loại bỏ; ngày phát hành không parse được chuyển thành NaT thay vì làm dừng toàn bộ bước làm sạch. Ở quy tắc hiện tại, bản ghi thiếu ngày vẫn được giữ ở Stage để tầng dbt xử lý thành Date Unknown.”

---

## 6. TC03 – Thêm Data Quality Rule

### Tình huống nghiệp vụ

Cô yêu cầu: **“Phim đưa vào Stage bắt buộc phải có ngày phát hành hợp lệ.”**

### Nguyên tắc an toàn

- Chỉ sửa bản sao Mage TEST trong `test/acceptance/.runtime/workspace`.
- Không sửa file gốc trong `mage_pipeline/`.
- Sau demo phải khôi phục Transformer TEST về source gốc.

### Bước 1 – Mở file Transformer của workspace TEST

```powershell
notepad .\test\acceptance\.runtime\workspace\mage_pipeline\transformers\clean_movies_data.py
```

Trong file, tìm đoạn:

```python
data['release_date'] = pd.to_datetime(
    data['release_date'],
    errors='coerce'
)
```

### Bước 2 – Thêm rule

Thêm dòng sau ngay bên dưới đoạn parse ngày. Dòng lệnh cần thụt lề cùng mức với câu lệnh `data['release_date'] = ...`:

```python
data['release_date'] = pd.to_datetime(
    data['release_date'],
    errors='coerce'
)

# Rule minh họa: bắt buộc có ngày phát hành hợp lệ
data = data.dropna(subset=['release_date'])
```

Nhấn `Ctrl + S` để lưu.

### Bước 3 – Chạy lại Full Load trong Mage TEST

1. Quay lại `http://127.0.0.1:16789`.
2. Chọn `tmdb_ingestion`.
3. Nhấn **Run pipeline now**.
4. Đợi cả Movies và Credits hoàn thành.

### Bước 4 – Kiểm tra kết quả

```powershell
Invoke-TestSQL "
SELECT
    COUNT(*) AS total_movies,
    COUNT(*) FILTER (WHERE release_date IS NULL) AS missing_release_date
FROM stage.stg_tmdb_movies;
"
```

Expected:

| Chỉ tiêu | Trước thêm rule | Sau thêm rule |
|---|---:|---:|
| Total Movies | 4.803 | 4.802 |
| Missing Release Date | 1 | 0 |

Kiểm tra ID bị tác động:

```powershell
Invoke-TestSQL "
SELECT id, title, release_date
FROM stage.stg_tmdb_movies
WHERE id = 380097;
"
```

Expected: truy vấn không trả về dòng nào.

### Lời trình bày

> “Ban đầu, nhóm cho phép phim thiếu ngày phát hành tiếp tục được giữ ở Stage. Khi nghiệp vụ thay đổi, nhóm bổ sung rule bắt buộc ngày phát hành hợp lệ trong Transformer. Sau khi chạy lại Full Load, số dòng giảm từ 4.803 xuống 4.802 vì bản ghi ID 380097 không còn thỏa điều kiện. Điều này cho thấy thay đổi rule làm thay đổi tập dữ liệu được chấp nhận.”

### Bằng chứng cần lưu

- Ảnh đoạn code có rule mới trong workspace TEST.
- Ảnh Mage run thành công.
- Ảnh SQL cho thấy 4.802 dòng và ID 380097 không còn.

---

## 7. TC04 – Gỡ Data Quality Rule

### Bước 1 – Khôi phục Transformer TEST từ source gốc

Chạy lệnh tại thư mục root:

```powershell
Copy-Item `
    .\mage_pipeline\transformers\clean_movies_data.py `
    .\test\acceptance\.runtime\workspace\mage_pipeline\transformers\clean_movies_data.py `
    -Force
```

Lệnh này sao chép lại Transformer ban đầu của project vào workspace TEST. Không thay đổi source đã nộp.

### Bước 2 – Chạy Full Load lại

1. Mở Mage TEST.
2. Chọn `tmdb_ingestion`.
3. Nhấn **Run pipeline now**.
4. Đợi hoàn tất.

### Bước 3 – Kiểm tra kết quả

```powershell
Invoke-TestSQL "
SELECT
    COUNT(*) AS total_movies,
    COUNT(*) FILTER (WHERE release_date IS NULL) AS missing_release_date
FROM stage.stg_tmdb_movies;
"
```

Expected:

| Chỉ tiêu | Kết quả sau khi gỡ rule |
|---|---:|
| Total Movies | 4.803 |
| Missing Release Date | 1 |

Kiểm tra ID:

```powershell
Invoke-TestSQL "
SELECT id, title, release_date
FROM stage.stg_tmdb_movies
WHERE id = 380097;
"
```

Expected: phim xuất hiện lại, `release_date` vẫn là `NULL`.

### Lời trình bày

> “Khi nghiệp vụ thay đổi và cho phép phim thiếu ngày phát hành, nhóm gỡ rule vừa thêm rồi chạy lại Full Load. Bản ghi ID 380097 xuất hiện trở lại và số dòng về 4.803. Sau khi thay đổi rule, nhóm cần chạy lại dữ liệu và kiểm thử hồi quy để đảm bảo quy tắc cũ vẫn hoạt động.”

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

### Câu 2 – Nếu thêm hoặc gỡ một rule thì cần làm gì?

**Trả lời:** Xác định tầng chứa rule, cập nhật logic tại tầng đó, chạy lại dữ liệu chịu ảnh hưởng và chạy regression test. Nếu rule thay đổi dữ liệu Stage thì cần build lại dbt và Refresh Power BI. Nếu truy vấn AI phụ thuộc dữ liệu/KPI thay đổi thì phải kiểm thử lại AI.

### Câu 3 – Nếu KPI thay đổi định nghĩa thì xử lý ra sao?

**Trả lời:** Xác nhận công thức nghiệp vụ mới; cập nhật logic tại tầng tính KPI (dbt hoặc DAX tùy vị trí triển khai); cập nhật tài liệu, test case và truy vấn AI; sau đó build/refresh và so sánh với SQL độc lập.

### Câu 4 – AI có tự đảm bảo câu trả lời chính xác không?

**Trả lời:** Không. AI hỗ trợ diễn giải kết quả; số liệu phải được truy vấn từ PostgreSQL và đối chiếu qua bảng căn cứ. Nếu dữ liệu không đủ, AI cần nói rõ giới hạn thay vì tự suy diễn.

### Câu 5 – Nếu dữ liệu sai từ ETL thì Dashboard có bị ảnh hưởng không?

**Trả lời:** Có. Sai dữ liệu đầu vào có thể làm sai số lượng phim, doanh thu, lợi nhuận hoặc phân nhóm. Vì vậy nhóm kiểm tra dữ liệu tại ETL, test/logic tại dbt, sau đó đối chiếu KPI trước khi Refresh Power BI.

### Câu 6 – Watermark có lọc dữ liệu mới theo LSET/CET không?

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
| SQL báo không có schema/table | Kiểm tra Full Load đã thành công và đang truy vấn đúng database `tmdb_test_warehouse`. |
| dbt build lỗi | Dừng trước khi Refresh Dashboard; đọc `dbt_build.log`, `dbt_rebuild.log`, `dbt_docs.log`. |
| Power BI vẫn hiện số cũ | Kiểm tra Data source settings, database, Import snapshot và kết quả Refresh. |
| AI báo chưa có dữ liệu | Kiểm tra dbt đã tạo `dds.fact_movie`, `POSTGRES_*` đang trỏ 55432, và nhấn nút Làm mới trong Sidebar. |
| AI không tạo được câu trả lời | Kiểm tra `GROQ_API_KEY`/`GEMINI_API_KEY`, provider/model, Internet và quota. Không in API key để debug. |

## 23. Dọn dẹp sau demo

Dừng Streamlit bằng `Ctrl + C` trong PowerShell đang chạy AI.

Nếu trước đó bật failure injection cho một thử nghiệm khác, tắt nó:

```powershell
& $py .\test\acceptance\isolation.py failure-off
```

Dừng môi trường TEST:

```powershell
& $py .\test\acceptance\isolation.py down
```

`down` dừng stack TEST và xóa volume riêng của stack TEST theo script. Không chạy `docker compose down -v` ở thư mục root của project để tránh xóa volume PostgreSQL chính.

Giữ lại log/ảnh minh chứng cần dùng. Thư mục `.runtime` chứa cấu hình có mật khẩu, không đưa lên Git hoặc chia sẻ công khai.

## 24. Checklist hoàn tất trước buổi demo

- [ ] Docker Desktop chạy bình thường.
- [ ] Mage TEST mở được tại `127.0.0.1:16789`.
- [ ] PostgreSQL TEST kết nối được tại `127.0.0.1:55432`.
- [ ] Full Load: 4.803 Movies và 4.803 Credits.
- [ ] Chạy unit test MC01–MC06.
- [ ] Thêm rule: Stage còn 4.802 Movies.
- [ ] Gỡ rule: Stage trở về 4.803 Movies.
- [ ] Incremental: xuất hiện ID 999991 và 999992; tổng Movies là 4.805.
- [ ] Kiểm tra watermark trước và sau.
- [ ] `dbt-build` kết thúc với exit code 0.
- [ ] Power BI bản sao kết nối đúng DB TEST và Refresh thành công.
- [ ] Đã kiểm tra KPI, filter và Weighted/Full.
- [ ] Đã chạy SQL so sánh Median ROI và ROI Overall.
- [ ] AI Companion kết nối DDS và thử ba tab nếu API key hoạt động.
- [ ] Đã lưu ảnh Mage, SQL, Power BI, AI và log.
- [ ] Đã khôi phục Transformer TEST về source gốc.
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
