# ETL Observability Guide

## Migrations

Migration co lap trong `postgres/migrations/001_control_observability.sql`. No tao cac bang audit trong schema `control` va idempotent.

Khong ap dung migration len database warehouse chinh. Tren moi truong test:

```powershell
python .\test\acceptance\isolation.py prepare
python .\test\acceptance\isolation.py up
```

Compose test mount migration vao init DB moi. Database da ton tai can ap dung migration bang psql tren 127.0.0.1:55432 sau khi xac nhan environment isolated va khong cong bo password tren terminal.

## Audit

`control.etl_runs` luu run, trang thai, thoi gian va rule set.
`control.etl_dataset_stats` luu row reconciliation.
`control.etl_rule_results` luu ket qua tung rule.
`control.etl_rejects` luu raw payload va violations.
`control.etl_rule_change_audit` luu lich su thay doi rule.
`control.etl_watermark` cu van duoc giu nguyen.

## Mage

Hai transformer goi chung Generic Rule Engine. Exporter chi ghi accepted DataFrame vao Stage. Rejected duoc ghi trong control sau khi export thanh cong/that bai.

Incremental van la batch CSV simulation, khong phai CDC real-time. Watermark chi duoc block update sau exporter incremental thanh cong.

Pipeline `tmdb_ingestion` tao mot `etl_run_id` va `started_at` tai block dau tien; Movies va Credits dung chung ID nay. Audit run gop trang thai/thoi luong cua ca hai exporter, con thong ke dataset va rule van tach rieng theo dataset. Ops Console hien timestamp theo gio Viet Nam (UTC+7). Pipeline `tmdb_incremental` chi xu ly Movies. Warning chi duoc luu tong hop theo rule; reject co raw payload va violations chi tiet.

## Ops Console

```powershell
& .\.venv\Scripts\python.exe -m pip install -r .\ops_console\requirements.txt
& .\.venv\Scripts\python.exe -m streamlit run .\ops_console\app.py --server.port 8502
```

Mo `http://localhost:8502`.
