# TMDB 5000 — Movie Data Warehouse và Business Intelligence

## Metadata-Driven Data Quality & ETL Observability

Phần mở rộng này bổ sung Rule Engine cho Mage, AI Rule Advisor và Dashboard quan sát ETL mà không thay đổi schema DDS/dbt/Power BI. AI Rule Advisor đề xuất rule chất lượng dữ liệu ở trạng thái nháp; người dùng kiểm tra và phê duyệt trước khi rule được kích hoạt.

- Metadata: [data_quality_rules.yaml](mage_pipeline/metadata/data_quality_rules.yaml)
- Rule Engine: [data_quality_rule_engine.py](mage_pipeline/utils/data_quality_rule_engine.py)
- Migration audit: [001_control_observability.sql](postgres/migrations/001_control_observability.sql)
- Ops Console: [ops_console/app.py](ops_console/app.py)
- Tổng quan AI sinh rule, cấu hình và quy trình duyệt: [AI console.md](AI%20console.md)
- Thiet ke Metadata: [DATA_QUALITY_METADATA_DESIGN.md](docs/DATA_QUALITY_METADATA_DESIGN.md)
- Huong dan Observability: [ETL_OBSERVABILITY_GUIDE.md](docs/ETL_OBSERVABILITY_GUIDE.md)

Khoi dong Ops Console:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r .\ops_console\requirements.txt
& .\.venv\Scripts\python.exe -m streamlit run .\ops_console\app.py --server.port 8502
```

Mini project của **Nhóm 5** về phân tích hiệu quả tài chính và đặc điểm khán giả của các tác phẩm điện ảnh. Hệ thống sử dụng **Mage.ai → PostgreSQL → dbt → Power BI**, với mô hình kho dữ liệu gồm **7 Dimension, 4 Bridge và 1 Fact**.
Repository của **Nhóm 5** triển khai pipeline dữ liệu và dashboard phân tích hiệu quả tài chính điện ảnh trên bộ dữ liệu TMDB 5000.

<<<<<<< HEAD
**Luồng tổng:** `CSV TMDB -> Mage.ai -> PostgreSQL stage -> dbt staging/dds -> Power BI`
=======
**Cập nhật tài liệu: 09/12/2026.** Repository có pipeline ingestion/transformation, dashboard Power BI bốn trang, AI Companion và AI Rule Advisor trong Ops Console. AI Rule Advisor dùng LLM để đề xuất rule metadata cho `movies`/`credits`; rule luôn bắt đầu ở trạng thái `DRAFT`, tắt cho đến khi được người dùng kiểm tra và phê duyệt. Việc có tính năng này không tự chứng minh mọi yêu cầu Generative AI đã đạt; các kết quả kiểm thử bên dưới là bằng chứng của từng lượt chạy, không phải tuyên bố mọi yêu cầu đã hoàn thành.
>>>>>>> f46db54 (docs: document AI rule advisor)

> Nếu cô/anh chấm lần đầu, hãy mở [HUONG_DAN_CHAY_TONG_QUAT.md](HUONG_DAN_CHAY_TONG_QUAT.md). File này chỉ trình bày thứ tự chạy hệ thống, không cần tra từng README của Mage/dbt/Power BI.

## 1. Sản phẩm bàn giao

| Sản phẩm | Vị trí |
|---|---|
<<<<<<< HEAD
| Dashboard tương tác | [powerbi_dashboard/TMDB_Movie_Dashboard.pbix](powerbi_dashboard/TMDB_Movie_Dashboard.pbix) |
| Bản PDF dashboard | [docs/diagrams/TMDB_Movie_Dashboard.pdf](docs/diagrams/TMDB_Movie_Dashboard.pdf) |
| Báo cáo tổng hợp | [docs/reports/BaoCao_TongHop_TMDB_Nhom5.pdf](docs/reports/BaoCao_TongHop_TMDB_Nhom5.pdf) |
| Phụ lục công thức DAX | [docs/reports/Phu_luc_C_60_DAX.pdf](docs/reports/Phu_luc_C_60_DAX.pdf) |
| Phụ lục kiểm chứng SQL-Power BI | [docs/reports/Phu_luc_D_Kiem_chung_PostgreSQL_PowerBI.pdf](docs/reports/Phu_luc_D_Kiem_chung_PostgreSQL_PowerBI.pdf) |
| Data Contract / mô hình dữ liệu | [Schema_Report.md](Schema_Report.md) |
| Kết quả kiểm chứng Data Warehouse | [DW_Verification_Report.md](DW_Verification_Report.md) |
| Hướng dẫn xem tài liệu | [HUONG_DAN_DOC_TAI_LIEU.md](HUONG_DAN_DOC_TAI_LIEU.md) |
| Hướng dẫn chạy toàn hệ thống | [HUONG_DAN_CHAY_TONG_QUAT.md](HUONG_DAN_CHAY_TONG_QUAT.md) |
| Hướng dẫn chạy test chi tiết | [test/HUONG_DAN_CHAY_TEST.md](test/HUONG_DAN_CHAY_TEST.md) |
=======
| Dashboard tương tác | [TMDB_Movie_Dashboard.pbix](powerbi_dashboard/TMDB_Movie_Dashboard.pbix) |
| Mở, Refresh và sử dụng Power BI | [README Power BI](powerbi_dashboard/README.md) |
| Bản PDF dashboard | [TMDB_Movie_Dashboard.pdf](docs/diagrams/TMDB_Movie_Dashboard.pdf) |
| Phụ lục công thức DAX | [Phụ lục C — 60 DAX](docs/reports/Phu_luc_C_60_DAX.pdf) |
| Phụ lục đối chiếu SQL–Power BI | [Phụ lục D — Kiểm chứng](docs/reports/Phu_luc_D_Kiem_chung_PostgreSQL_PowerBI.pdf) |
| Thiết kế mô hình / Data Contract | [Schema_Report.md](Schema_Report.md) |
| Kiểm chứng kho dữ liệu đã ghi nhận | [DW_Verification_Report.md](DW_Verification_Report.md) |
| Tổng quan AI sinh rule trong Ops Console | [AI console.md](AI%20console.md) |
| Cài đặt và vận hành dbt | [README dbt](dbt_transform/README.md) |
| Chạy test từng bước 3.1–3.4 | [HUONG_DAN_CHAY_TEST.md](test/HUONG_DAN_CHAY_TEST.md), bắt đầu từ phần 10 |
| Ma trận yêu cầu và test cases | [MATRIX.md](test/acceptance/MATRIX.md) |
| Kiểm tra Power BI thủ công | [CHECKLIST_POWERBI.md](test/acceptance/CHECKLIST_POWERBI.md) |
| Kịch bản quay demo | [VIDEO_DEMO.md](test/acceptance/VIDEO_DEMO.md) |
>>>>>>> f46db54 (docs: document AI rule advisor)

Dashboard có 4 trang:

1. Movie Portfolio Overview
2. Financial Drivers
3. Companies & Countries
4. Audience & Ratings

Các trang Dashboard, mốc KPI và quy tắc phân bổ được mô tả trong [powerbi_dashboard/README.md](powerbi_dashboard/README.md).

## 2. Kiến trúc chạy

| Thành phần | Trách nhiệm | Tài liệu riêng |
|---|---|---|
<<<<<<< HEAD
| Mage.ai | Đọc CSV, làm sạch cơ bản, nạp/append dữ liệu vào schema `stage` | [mage_pipeline/README_Ingestion.md](mage_pipeline/README_Ingestion.md) |
| PostgreSQL | Lưu `stage`, `staging`, `dds`, `control`; phục vụ dbt và Power BI | [postgres/](postgres/) |
| dbt | Chuẩn hóa dữ liệu, tạo 7 Dimension, 4 Bridge, 1 Fact và chạy test | [dbt_transform/README.md](dbt_transform/README.md) |
| Power BI | Trực quan hóa, semantic model và DAX | [powerbi_dashboard/README.md](powerbi_dashboard/README.md) |
| Bộ acceptance test | Kiểm tra source, pipeline, dbt, DW, Power BI và ghi evidence | [test/HUONG_DAN_CHAY_TEST.md](test/HUONG_DAN_CHAY_TEST.md) |
=======
| 3.1 — Mage | Full Load Movies/Credits, làm sạch và nạp `stage`; pipeline incremental dùng batch CSV | Đã nối watermark sau exporter, thêm bước tạo PK và cấu hình upsert theo ID. Loader đọc batch tĩnh, chưa lọc LSET/CET; replay/failure runtime cần bằng chứng riêng |
| 3.2 — dbt | 6 staging views, 7 dimensions, 4 bridges, 1 fact; 3 seeds; tests, contracts và docs | Build/rebuild cần nguồn stage hợp lệ; mô tả bốn staging association models còn bị DB13 phát hiện thiếu trong lượt test đã lưu |
| 3.3 — Data Warehouse | DDS có grain một dòng/phim, constraints, Unknown members và trọng số Bridge | Lượt integration gần nhất đã lưu đạt 43 PASS trong section 33; không suy rộng thành toàn bộ project PASS |
| 3.4 — Power BI | PBIX, semantic model, DAX và 4 trang dashboard; SQL tham chiếu, comparator 6 KPI | Refresh, filter context, drill-down, relationships và Q1–Q8 cần bằng chứng Desktop cùng snapshot |
| 3.5 — Generative AI | AI Companion hỗ trợ phân tích KPI/biểu đồ và hỏi đáp dữ liệu; Ops Console có AI Rule Advisor đề xuất rule metadata cho `movies`/`credits` ở trạng thái DRAFT, cần người dùng kiểm tra và phê duyệt | Không suy ra toàn bộ AI01–AI04 đã đạt chỉ từ việc có tính năng. Cần đối chiếu từng yêu cầu với acceptance case và lưu bằng chứng runtime phù hợp |
>>>>>>> f46db54 (docs: document AI rule advisor)

**Mô hình DDS:**

- 7 Dimension: Movie, Date, Language, Genre, Company, Country, Keyword.
- 4 Bridge: Movie-Genre, Movie-Company, Movie-Country, Movie-Keyword.
- 1 Fact: `dds.fact_movie`, mỗi dòng tương ứng một bộ phim.
- Dimension/Bridge/Fact được dbt tạo và quản lý vòng đời.

## 3. Bắt đầu nhanh

Yêu cầu: Windows 10/11, Docker Desktop bật Linux containers, Python 3.12 và Power BI Desktop nếu xem/dashboard.

### Bước 1 - Chuẩn bị môi trường

```powershell
Set-Location D:\DE-MiniProject-TMDB
Copy-Item .env.example .env
py -3.12 -m venv .venv

$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pip install --upgrade pip
& $py -m pip install "dbt-core==1.12.5" "dbt-postgres==1.11.0"
& $py -m pip install -r .\test\acceptance\requirements.txt
```

Sửa mật khẩu trong `.env`. CSV dữ liệu thô đặt vào `data/raw/`:

- `tmdb_5000_movies.csv`
- `tmdb_5000_credits.csv`
- `tmdb_new_batch.csv` nếu chạy incremental hoặc test đầy đủ

### Bước 2 - Cấu hình Mage và dbt

Tạo `mage_pipeline/io_config.yaml`:

```yaml
version: 0.1.1
default:
  POSTGRES_CONNECT_TIMEOUT: 10
  POSTGRES_DBNAME: warehouse
  POSTGRES_SCHEMA: stage
  POSTGRES_USER: labuser
  POSTGRES_PASSWORD: "mật_khẩu_giống_ở_.env"
  POSTGRES_HOST: postgres
  POSTGRES_PORT: 5432
```

Tạo profile dbt:

```powershell
Copy-Item .\dbt_transform\profiles.yml.example .\dbt_transform\profiles.yml
```

Sửa `host`, `user`, `password`, `port`, `dbname` trong profile sao cho khớp `.env`. Máy chạy dbt dùng `localhost`; Mage chạy trong Docker dùng `postgres`.

Không commit `.env`, `io_config.yaml`, `profiles.yml`, mật khẩu hoặc dữ liệu thô.

### Bước 3 - Khởi động và nạp dữ liệu

```powershell
docker compose up -d
docker compose ps
docker compose exec postgres pg_isready -U labuser -d warehouse
```

Mở Mage tại `http://localhost:6789`, chạy toàn pipeline `tmdb_ingestion`, đợi cả nhánh Movies và Credits thành công.

Sau đó build Data Warehouse:

```powershell
& .\.venv\Scripts\dbt.exe debug --project-dir .\dbt_transform --profiles-dir .\dbt_transform
& .\.venv\Scripts\dbt.exe build --project-dir .\dbt_transform --profiles-dir .\dbt_transform
& .\.venv\Scripts\dbt.exe docs generate --project-dir .\dbt_transform --profiles-dir .\dbt_transform
```

`postgres/init/01_init.sql` được Docker chạy khi tạo volume mới. `postgres/init/02_dds_schema.sql` là DDL tham chiếu; không chạy trước dbt và không coi đó là thay thế cho `dbt build`.

### Bước 4 - Mở và Refresh Power BI

Mở [powerbi_dashboard/TMDB_Movie_Dashboard.pbix](powerbi_dashboard/TMDB_Movie_Dashboard.pbix), kiểm `Data source settings`, kết nối đúng PostgreSQL và chọn `Home -> Refresh`.

PBIX có thể mở cùng dữ liệu Import đã lưu dù container đang tắt. Chỉ khi Refresh thành công mới xem đó là dữ liệu mới lấy từ PostgreSQL.

### Bước 5 - Chạy kiểm thử

```powershell
& $py .\test\acceptance\preflight.py --mode readonly --env-file .env
& $py .\test\acceptance\run.py --mode readonly --section all --env-file .env
```

Để integration, rebuild và kịch bản Mage cô lập, xem [HUONG_DAN_CHAY_TONG_QUAT.md](HUONG_DAN_CHAY_TONG_QUAT.md) hoặc [test/HUONG_DAN_CHAY_TEST.md](test/HUONG_DAN_CHAY_TEST.md).

## 4. Phân biệt trạng thái kiểm thử

| Trạng thái | Ý nghĩa |
|---|---|
| PASS | Assertion đạt trong phạm vi test |
| FAIL | Assertion không đạt hoặc evidence không phù hợp |
| BLOCKED | Thiếu điều kiện/runtime/evidence |
| SKIPPED | Không chạy trong mode được chọn |
| INFO | Quan sát hoặc số liệu tham chiếu, không phải chứng minh đạt |

Luồng test tạo report tại `test/results/acceptance_<UTC>_<id>/`. Không tự động xem report cũ là kết quả của lần chạy hiện tại.

## 5. Cấu trúc thư mục

| Thư mục | Nội dung |
|---|---|
| `mage_pipeline/` | Loaders, transformers, exporters và pipeline Mage |
| `dbt_transform/` | Models, seeds, macros, tests, profile mẫu |
| `postgres/init/` | SQL khởi tạo và DDL tham chiếu |
| `postgres/verify_dds_dw.sql` | SQL kiểm chứng kho dữ liệu |
| `powerbi_dashboard/` | PBIX và hướng dẫn Refresh |
| `docs/` | PDF dashboard, báo cáo và phụ lục |
| `test/acceptance/` | Runner, môi trường cô lập, scenario và checklist |
| `test/unit/` | Test hồi quy cho harness |
| `test/results/` | Evidence của các lượt test được lưu |
| `data/raw/` | CSV nguồn cục bộ; không commit |

## 6. Giới hạn cần trình bày

<<<<<<< HEAD
- Generative AI 3.5 **chưa triển khai** và không được trình bày là đã hoàn thành.
- Incremental hiện mô phỏng batch CSV, có upsert theo `id` và cập nhật watermark sau exporter; loader chưa lọc bản ghi theo LSET/CET.
- PBIX có thể chứa snapshot Import cũ; Refresh, tương tác và kết quả DAX cần evidence trên cùng nguồn/snapshot/filter.
- Một số mapping country/keyword/language có fallback; dữ liệu TMDB là snapshot nên năm phát hành không nhất thiết là năm ghi nhận doanh thu.
- Không chạy `docker compose down -v` để khắc phục lỗi thông thường vì lệnh này có thể xóa toàn bộ volume PostgreSQL.

Video demo chính thức được nhóm lưu tại [Google Drive](https://drive.google.com/drive/folders/1x6fNNB01GWwsOE6fa5XxfcngMb8h902G?usp=sharing).
=======
- Incremental đã có bước tạo PK, cấu hình upsert và graph cập nhật watermark sau exporter. Loader vẫn đọc batch tĩnh, chưa lọc LSET/CET; khả năng replay/failure cần đánh giá theo kịch bản thực đã chạy. Xem [README Mage](mage_pipeline/README_Ingestion.md).
- Một số surrogate keys sinh theo thứ tự natural key; thêm natural key mới có thể làm SK đổi khi rebuild. Dùng NK khi đối chiếu giữa các snapshot.
- Country/Keyword/Language mappings có fallback, chưa bao phủ mọi trường hợp. Dataset là snapshot; năm phát hành không phải năm ghi nhận doanh thu.
- Kiểm thử Power BI cần cùng nguồn, snapshot và bộ lọc. Refresh và tương tác phải có bằng chứng thật.
- AI Rule Advisor chỉ đề xuất rule DRAFT; người dùng chịu trách nhiệm kiểm tra, lưu, xác nhận và phê duyệt. Không mô tả việc sinh được rule là tự động kiểm chứng chất lượng nghiệp vụ hoặc là bằng chứng toàn bộ yêu cầu Generative AI đã đạt.

## 8. Checklist trước khi nộp

- [x] Bổ sung link thư mục video ở phần 1.
- [ ] Kiểm quyền xem video bằng phiên chưa đăng nhập tài khoản chủ sở hữu.
- [ ] Thêm file/link báo cáo tổng hợp PDF chốt và đồng bộ số liệu với đúng snapshot.
- [ ] Kiểm PBIX, PDF dashboard và các phụ lục là phiên bản muốn nộp.
- [ ] Lưu report kiểm thử đã chọn và checklist/ảnh Power BI; giải thích FAIL/BLOCKED còn lại.
- [ ] Mô tả đúng phạm vi AI Companion/AI Rule Advisor; lưu bằng chứng cho từng yêu cầu AI và nêu rõ giới hạn incremental.
- [ ] Kiểm tài liệu hướng dẫn và liên kết; cung cấp nguồn dataset theo yêu cầu nộp, không đóng gói credentials.
- [ ] Kiểm `git status` và diff trước khi commit; không đưa `.venv`, `.env`, `.runtime`, password hoặc CSV thô lên Git.

Không dùng `docker compose down -v` để sửa lỗi kết nối. `isolation.py down` cũng xóa volume **test**; muốn giữ dữ liệu để tiếp tục demo/test thì chỉ dừng container.

Nhóm tích hợp qua `develop`, làm việc trên `feat/<phạm-vi>-<tên>` và mở pull request theo quy ước nhóm. Việc chỉnh tài liệu không tự thực hiện commit/push hoặc thay đổi dữ liệu.
>>>>>>> f46db54 (docs: document AI rule advisor)
