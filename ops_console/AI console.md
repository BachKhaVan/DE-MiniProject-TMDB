# AI Rule Advisor — Ops Console

## Mục đích và phạm vi

AI Rule Advisor hỗ trợ người vận hành chuyển yêu cầu chất lượng dữ liệu thành một rule Metadata có cấu trúc cho dataset `movies` hoặc `credits`. Ứng dụng lấy hồ sơ và một mẫu nhỏ từ CSV nguồn, gửi yêu cầu cùng ngữ cảnh đó tới LLM đã cấu hình, sau đó hiển thị rule đề xuất dưới dạng YAML để người dùng xem xét.

AI chỉ tạo đề xuất. Rule mới luôn ở trạng thái `DRAFT`, `enabled: false`; không được tự động phê duyệt hoặc chạy trong ETL. Người dùng phải kiểm tra, lưu, xác nhận và phê duyệt thì rule mới trở thành `ACTIVE`.

Đây là tính năng AI trong Ops Console, khác với AI Companion ở `ai_assistant/` (phân tích KPI, biểu đồ và hỏi đáp dữ liệu). Việc có AI Rule Advisor không tự chứng minh mọi yêu cầu hoặc acceptance case của mục Generative AI đã được nghiệm thu.

## Thành phần

| Thành phần | Vai trò |
|---|---|
| [ops_console/app.py](ops_console/app.py) | Giao diện Streamlit: chọn dataset, xem hồ sơ dữ liệu, nhập yêu cầu, xem YAML và thao tác với các bước duyệt |
| [ops_console/rule_advisor.py](ops_console/rule_advisor.py) | Tạo hồ sơ/mẫu CSV, gọi LLM, phân tích phản hồi, kiểm tra và quản lý vòng đời rule |
| [ai_assistant/llm.py](ai_assistant/llm.py) | Client LLM dùng chung cho Groq hoặc Google Gemini |
| [mage_pipeline/metadata/data_quality_rules.yaml](mage_pipeline/metadata/data_quality_rules.yaml) | Nguồn metadata của rule cho từng dataset |
| [mage_pipeline/utils/data_quality_rule_engine.py](mage_pipeline/utils/data_quality_rule_engine.py) | Kiểm tra schema metadata và thực thi rule `ACTIVE` trong pipeline |
| [ops_console/database.py](ops_console/database.py) | Ghi audit thay đổi rule vào PostgreSQL |
| [postgres/migrations/001_control_observability.sql](postgres/migrations/001_control_observability.sql) | Tạo bảng `control.etl_rule_change_audit` cùng các bảng quan sát ETL |
| [test/unit/test_rule_advisor.py](test/unit/test_rule_advisor.py) | Kiểm thử tạo/parse rule, validation, versioning và audit |
| [test/unit/test_ops_console_rule_selection.py](test/unit/test_ops_console_rule_selection.py) | Kiểm thử nạp rule đã lưu và luồng xác nhận/phê duyệt trên giao diện |

Tài liệu về metadata và vận hành liên quan: [Data Quality Metadata Design](docs/DATA_QUALITY_METADATA_DESIGN.md), [ETL Observability Guide](docs/ETL_OBSERVABILITY_GUIDE.md).

## Dữ liệu đầu vào và kết quả

Trong tab **Cố vấn quy tắc AI**, người dùng chọn `movies` hoặc `credits`, xem hồ sơ CSV rồi nhập mô tả yêu cầu.

Hồ sơ được đọc trực tiếp từ `data/raw/`:

- `movies`: `tmdb_5000_movies.csv`; hồ sơ gồm số dòng/cột, kiểu dữ liệu, số ô trống, dòng trùng hoàn toàn và số ngày phát hành sai định dạng. Mẫu gửi vào prompt chỉ gồm những trường có sẵn trong `id`, `title`, `release_date`, tối đa 5 dòng.
- `credits`: `tmdb_5000_credits.csv`; hồ sơ gồm số dòng/cột, kiểu dữ liệu, số ô trống và dòng trùng hoàn toàn. Mẫu prompt chỉ gồm những trường có sẵn trong `movie_id`, `title`, tối đa 5 dòng.

Yêu cầu nghiệp vụ, tên dataset, hồ sơ và mẫu nói trên được gửi tới nhà cung cấp LLM để sinh kết quả. Không đưa dữ liệu nhạy cảm vào yêu cầu hoặc CSV mẫu; chỉ dùng dữ liệu được phép chia sẻ với nhà cung cấp đã chọn.

LLM được yêu cầu trả một JSON object gồm `rule` và `explanation`. Rule có metadata như `rule_id`, `rule_code`, `version`, `priority`, `dataset`, `fields`, `expression`, `parameters`, `severity`, `on_success`, `on_failure`, `expected_type`, `description` và `rationale`. Ứng dụng chấp nhận rule lồng trong trường `rule` hoặc object chứa trực tiếp các trường rule; parser xử lý JSON và YAML, đồng thời hỗ trợ một số expression dạng `OPERATOR(field)` để chuẩn hóa thành object.

Các operator expression được hỗ trợ bởi Rule Engine là `IS_NOT_NULL`, `IS_NULL`, `NOT_EMPTY`, `AND`, `OR`, `PARSE_DATETIME`, `DEDUPLICATE` và `TRIM_WHITESPACE`. Cấu trúc biểu thức, field, tham số, action và các trường bắt buộc tiếp tục được kiểm tra bởi metadata validator; expression tùy ý hoặc operator không hỗ trợ sẽ không được thực thi.

## Vòng đời rule

```text
Yêu cầu + hồ sơ CSV
        ↓
LLM đề xuất rule → xem YAML và explanation
        ↓
Kiểm tra cấu trúc / Lưu DRAFT (tắt)
        ↓
Nạp DRAFT đã lưu → người dùng xác nhận VALIDATED
        ↓
Người dùng phê duyệt → ACTIVE, enabled=true
        ↓
Mage Rule Engine thực thi rule ACTIVE
        ↓
Người vận hành có thể tắt rule → DISABLED
```

1. **Đề xuất:** ứng dụng chỉ nhận dataset `movies` hoặc `credits`, từ chối yêu cầu rỗng, kiểm tra dataset LLM trả về khớp với dataset đã chọn, rồi đặt lại `enabled: false` và `approval_status: DRAFT`. Thông tin người tạo và thời gian tạo được bổ sung ở phía ứng dụng.
2. **Kiểm tra đề xuất:** nút kiểm tra xác thực candidate với metadata hiện tại; kết quả tại thời điểm này là trong phiên, chưa có nghĩa đã lưu hoặc đã được phê duyệt.
3. **Lưu bản nháp:** ghi rule vào YAML metadata dưới dạng `DRAFT`, `enabled: false`. Nếu rule cùng ID đã có và chưa active, phiên bản được tăng; không cho ghi đè rule đang active.
4. **Xác nhận DRAFT:** người dùng nạp rule đã lưu rồi xác nhận đã kiểm tra. Hệ thống cập nhật trạng thái thành `VALIDATED` sau khi metadata hợp lệ.
5. **Phê duyệt và kích hoạt:** chỉ rule `VALIDATED` mới được phê duyệt. Khi thành công, rule chuyển thành `ACTIVE`, `enabled: true`, và Rule Engine có thể áp dụng rule trong lần chạy ETL.
6. **Tắt rule:** từ danh mục rule, người dùng có thể tắt một rule `ACTIVE`; trạng thái chuyển thành `DISABLED`, giữ lại metadata và lịch sử thay đổi.

Mỗi thay đổi được ghi với rule ID, version/trạng thái cũ và mới, người thao tác, lý do và thời gian trong `control.etl_rule_change_audit`. Metadata được ghi bằng file tạm rồi thay thế nguyên tử. Nếu ghi audit thất bại, ứng dụng cố gắng khôi phục metadata cũ và báo lỗi thay vì hiển thị thành công.

Rule Engine chỉ chọn rule có cả `enabled: true` và `approval_status: ACTIVE`, sắp thứ tự theo `priority` rồi `rule_id`. Rule lỗi metadata hoặc operator không hỗ trợ làm pipeline báo lỗi rõ ràng. Xem [Data Quality Metadata Design](docs/DATA_QUALITY_METADATA_DESIGN.md) để biết hành vi thực thi và quarantine.

## Cấu hình LLM

Ops Console gọi chung cấu hình LLM của `ai_assistant/llm.py`. Đặt các biến trong `.env` ở thư mục gốc; không commit khóa API:

```env
# Nếu không đặt LLM_PROVIDER, Groq được ưu tiên khi có GROQ_API_KEY.
GROQ_API_KEY=your_groq_api_key
# GROQ_MODEL=openai/gpt-oss-120b

# Để chọn Gemini, đặt LLM_PROVIDER=gemini và cung cấp khóa tương ứng.
# LLM_PROVIDER=gemini
# GEMINI_API_KEY=your_gemini_api_key
# GEMINI_MODEL=gemini-2.5-flash-lite
```

`LLM_PROVIDER` nhận `groq` hoặc `gemini`. Nếu bỏ trống, provider được chọn theo khóa Groq hiện có; nếu không có khóa Groq, cấu hình mặc định chọn Gemini và cần có `GEMINI_API_KEY`. Cấu hình provider không phải cơ chế tự động chuyển provider khi lời gọi thất bại. Model có thể thay bằng `GROQ_MODEL` hoặc `GEMINI_MODEL` nếu model đó được API key cho phép. Khởi động lại ứng dụng sau khi cập nhật cấu hình.

## Cài đặt và khởi chạy trên Windows

Chạy tại thư mục gốc repository; cần có `.env`, file CSV nguồn và cấu hình database Mage cho Ops Console:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r .\ops_console\requirements.txt
& .\.venv\Scripts\python.exe -m streamlit run .\ops_console\app.py --server.port 8502
```

Mở <http://localhost:8502>. Nếu dùng đường dẫn cấu hình PostgreSQL riêng cho Ops Console, đặt `TMDB_OPS_IO_CONFIG` trỏ tới file phù hợp; mặc định ứng dụng đọc `mage_pipeline/io_config.yaml`. Chức năng AI cần khóa/provider LLM hợp lệ; các tính năng danh mục và giám sát cũng cần PostgreSQL cùng các bảng tương ứng.

## Kiểm thử

Các unit test hiện có cho AI Rule Advisor và luồng giao diện:

```powershell
& .\.venv\Scripts\python.exe -m pytest .\test\unit\test_rule_advisor.py .\test\unit\test_ops_console_rule_selection.py .\test\unit\test_data_quality_rule_engine.py
```

Các test của advisor giả lập phản hồi LLM để kiểm tra hành vi parser và vòng đời mà không cần gọi API thật. Kết quả unit test không thay thế kiểm thử tích hợp với provider, PostgreSQL, Mage hoặc xác nhận nghiệm thu nghiệp vụ.

## Giới hạn cần lưu ý

- Đề xuất của LLM có thể sai hoặc không khớp ý định nghiệp vụ. Người có trách nhiệm cần xem YAML, kiểm tra trên dữ liệu thử và phê duyệt; không kích hoạt tự động.
- Whitelist operator và metadata validator giới hạn cú pháp thực thi; yêu cầu nghiệp vụ không biểu diễn được bằng các operator hỗ trợ cần được thiết kế/triển khai riêng, không dùng code tùy ý do LLM sinh.
- Hồ sơ/mẫu dựa trên CSV cục bộ, không phải tự động đọc kết quả của PostgreSQL hay dữ liệu đã xử lý trong pipeline.
- Việc tạo được rule không đồng nghĩa đã kiểm chứng tính phù hợp thống kê/nghiệp vụ, hoặc đã đáp ứng toàn bộ yêu cầu Generative AI của project. Đối chiếu trạng thái acceptance và lưu bằng chứng chạy thật trước khi báo cáo hoàn thành.
