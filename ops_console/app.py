from __future__ import annotations

import copy

import pandas as pd
import streamlit as st

from database import query
from chart_data import (
    DASHBOARD_TIMEZONE,
    latest_run_dataset_chart,
    localize_timestamp,
    localize_timestamp_series,
)
from rule_advisor import (
    approve_rule,
    disable_rule,
    generate_rule_yaml,
    list_saved_rules,
    profile_sample,
    save_draft,
    validate_rule,
    validate_saved_rule,
)

import yaml


DATASET_LABELS = {
    "movies": "Phim (movies)",
    "credits": "Diễn viên và ê-kíp (credits)",
}
PIPELINE_LABELS = {
    "tmdb_ingestion": "Nạp đầy đủ TMDB (tmdb_ingestion)",
    "tmdb_incremental": "Nạp tăng dần (tmdb_incremental)",
    "tmdb_sim_pipeline": "Pipeline mô phỏng (tmdb_sim_pipeline)",
}
STATUS_LABELS = {
    "SUCCESS": "Thành công (SUCCESS)",
    "FAILED": "Thất bại (FAILED)",
    "RUNNING": "Đang chạy (RUNNING)",
}
STATUS_COLORS = {
    "SUCCESS": "#F2C94C",
    "FAILED": "#B8860B",
    "RUNNING": "#FFF1A8",
}
LOAD_TYPE_LABELS = {
    "FULL": "Nạp đầy đủ (FULL)",
    "INCREMENTAL": "Nạp tăng dần (INCREMENTAL)",
}
APPROVAL_LABELS = {
    "DRAFT": "Bản nháp (DRAFT)",
    "VALIDATED": "Đã kiểm tra (VALIDATED)",
    "ACTIVE": "Đã duyệt, đang áp dụng (ACTIVE)",
    "DISABLED": "Đã tắt (DISABLED)",
}
SEVERITY_LABELS = {
    "INFO": "Thông tin (INFO)",
    "WARNING": "Cảnh báo (WARNING)",
    "ERROR": "Lỗi (ERROR)",
    "CRITICAL": "Nghiêm trọng (CRITICAL)",
}


def _localized_frame(frame: pd.DataFrame, value_maps: dict[str, dict[str, str]]) -> pd.DataFrame:
    localized = frame.copy()
    for column in ("started_at", "finished_at"):
        if column in localized.columns:
            localized[column] = localize_timestamp_series(localized[column])
    for column, mapping in value_maps.items():
        if column in localized.columns:
            localized[column] = localized[column].map(
                lambda value: mapping.get(value, value)
            )
    return localized


def _dataset_label(value: str) -> str:
    return DATASET_LABELS.get(value, value)


def _pipeline_label(value: str) -> str:
    return PIPELINE_LABELS.get(value, value)


def _localized_violation(violation: dict) -> dict:
    reason = str(violation.get("reason", ""))
    reason_prefixes = {
        "IS_NOT_NULL failed for ": "Thiếu giá trị bắt buộc ở trường ",
        "IS_NULL failed for ": "Trường phải để trống: ",
        "NOT_EMPTY failed for ": "Trường không được để trống: ",
        "PARSE_DATETIME failed for ": "Không đọc được ngày ở trường ",
        "TRIM_WHITESPACE failed for ": "Không chuẩn hóa được khoảng trắng ở trường ",
        "Duplicate FULL_ROW": "Dòng trùng toàn bộ",
    }
    for prefix, translated in reason_prefixes.items():
        if reason.startswith(prefix):
            reason = reason.replace(prefix, translated, 1)
            break
    result = {
        "Mã quy tắc": violation.get("rule_id"),
        "Phiên bản": violation.get("rule_version"),
        "Mức độ": SEVERITY_LABELS.get(
            violation.get("severity"),
            violation.get("severity"),
        ),
        "Lý do": reason,
    }
    return {key: value for key, value in result.items() if value is not None}


st.set_page_config(page_title="TMDB – Giám sát ETL", layout="wide")
st.title("Bảng điều khiển chất lượng dữ liệu và ETL")

tabs = st.tabs(["Cố vấn quy tắc AI", "Danh mục quy tắc", "Giám sát ETL"])

with tabs[0]:
    st.subheader("Cố vấn quy tắc chất lượng dữ liệu bằng AI")
    rule_action_notice = st.session_state.pop("rule_action_notice", None)
    if rule_action_notice:
        st.success(rule_action_notice)
    dataset = st.selectbox(
        "Tập dữ liệu",
        ["movies", "credits"],
        format_func=_dataset_label,
        key="advisor_dataset",
    )
    saved_rules = list_saved_rules(dataset, statuses={"DRAFT", "VALIDATED"})
    saved_rule_options = {
        (
            f'{rule["rule_id"]} — v{rule["version"]} — '
            f'{APPROVAL_LABELS[rule["approval_status"]]} — '
            f'{str(rule.get("created_at", "Ngày tạo không rõ"))[:19]}'
        ): rule
        for rule in saved_rules
    }
    empty_saved_rule_label = "— Chọn rule DRAFT/VALIDATED đã lưu —"
    selected_saved_rule = st.selectbox(
        "Rule đã lưu cần tiếp tục",
        [empty_saved_rule_label, *saved_rule_options],
        key="saved_rule_selection",
    )
    if st.button(
        "Nạp rule đã chọn",
        disabled=selected_saved_rule == empty_saved_rule_label,
        key="load_saved_rule",
    ):
        st.session_state["draft_rule"] = copy.deepcopy(
            saved_rule_options[selected_saved_rule]
        )
        st.session_state["draft_rule_saved"] = True
        st.success(f'Đã nạp rule {st.session_state["draft_rule"]["rule_id"]}.')
    st.caption(
        "Danh sách chỉ gồm rule DRAFT/VALIDATED đã lưu cho tập dữ liệu đang chọn; "
        "rule mới tạo nằm ở trên cùng."
    )

    profile = profile_sample(dataset)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Số dòng trong CSV nguồn", profile["rows"])
    c2.metric("Số cột", profile["columns"])
    c3.metric("Dòng thuộc nhóm trùng hoàn toàn", profile["exact_duplicate_rows"])
    invalid_dates = profile.get("invalid_release_dates")
    c4.metric(
        "Ngày phát hành sai định dạng",
        invalid_dates if invalid_dates is not None else "Không áp dụng",
    )
    st.caption(
        "Hồ sơ được tính trực tiếp từ tệp CSV; con số này không có nghĩa dữ liệu "
        "đã được nạp vào PostgreSQL."
    )

    with st.expander("Xem thống kê chi tiết và 5 dòng mẫu"):
        profile_details = pd.DataFrame({
            "Tên trường trong CSV": list(profile["dtypes"]),
            "Kiểu dữ liệu": list(profile["dtypes"].values()),
            "Số ô trống": [
                profile["null_counts"].get(column, 0)
                for column in profile["dtypes"]
            ],
        })
        st.dataframe(profile_details, hide_index=True, use_container_width=True)
        sample = pd.DataFrame(profile["sample"]).rename(columns={
            "id": "Mã phim (id)",
            "movie_id": "Mã phim (movie_id)",
            "title": "Tên phim (title)",
            "release_date": "Ngày phát hành (release_date)",
        })
        st.dataframe(sample, hide_index=True, use_container_width=True)
        st.caption(
            "Tên trường trong mẫu được giữ theo CSV để bạn có thể đối chiếu với "
            "rule và dữ liệu nguồn."
        )

    request = st.text_area(
        "Mô tả yêu cầu chất lượng dữ liệu",
        "Phim bắt buộc phải có ngày phát hành hợp lệ.",
    )
    if st.button("Đề xuất quy tắc"):
        st.session_state.pop("draft_rule", None)
        st.session_state.pop("draft_rule_saved", None)
        st.session_state.pop("draft_rule_explanation", None)
        try:
            rule, explanation = generate_rule_yaml(dataset, request)
            st.session_state["draft_rule"] = rule
            st.session_state["draft_rule_saved"] = False
            st.session_state["draft_rule_explanation"] = explanation
        except Exception as exc:
            st.error(f"Không thể đề xuất quy tắc: {exc}")

    if st.session_state.get("draft_rule"):
        rule = st.session_state["draft_rule"]
        rule_dataset = rule["dataset"]
        rule_status = rule["approval_status"]
        is_saved_rule = st.session_state.get("draft_rule_saved", False)
        if st.session_state.get("draft_rule_explanation"):
            st.success(st.session_state["draft_rule_explanation"])
        st.caption(
            "Phần bên dưới là YAML kỹ thuật. Tên trường và giá trị rule được "
            "giữ nguyên để hệ thống có thể thực thi."
        )
        st.code(
            yaml.safe_dump({"rule": rule}, allow_unicode=True, sort_keys=False),
            language="yaml",
        )
        shown_status = APPROVAL_LABELS.get(rule_status, rule_status)
        if not is_saved_rule and rule_status == "VALIDATED":
            shown_status = "Đã kiểm tra trong phiên, chưa lưu"
        st.info(
            f'Đang thao tác với {rule["rule_id"]} — '
            f'{_dataset_label(rule_dataset)} — v{rule["version"]} — '
            f'{shown_status}'
        )
        changed_by = st.text_input("Người thực hiện / phê duyệt", "Người demo")
        reason = st.text_input(
            "Lý do thay đổi",
            "Phê duyệt quy tắc theo yêu cầu nghiệp vụ",
        )
        if not is_saved_rule:
            col1, col2 = st.columns(2)
            if col1.button("Kiểm tra quy tắc", key="validate_proposed_rule"):
                try:
                    st.session_state["draft_rule"] = validate_rule(rule)
                    st.success("Quy tắc đã được kiểm tra.")
                except Exception as exc:
                    st.error(f"Không thể kiểm tra quy tắc: {exc}")
            if col2.button("Lưu bản nháp", key="save_proposed_rule"):
                try:
                    saved_rule = save_draft(rule, changed_by, reason)
                    st.session_state["draft_rule"] = saved_rule
                    st.session_state["draft_rule_saved"] = True
                    st.session_state["rule_action_notice"] = (
                        "Đã lưu bản nháp DRAFT vào Metadata TEST."
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Không thể lưu bản nháp: {exc}")
        elif rule_status == "DRAFT":
            if st.button("Xác nhận đã kiểm tra", key="validate_saved_rule"):
                try:
                    validate_saved_rule(
                        rule["rule_id"], rule_dataset, changed_by, reason,
                    )
                    updated_rule = copy.deepcopy(rule)
                    updated_rule["approval_status"] = "VALIDATED"
                    st.session_state["draft_rule"] = updated_rule
                    st.session_state["rule_action_notice"] = (
                        "Quy tắc đã được xác nhận là VALIDATED."
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Không thể xác nhận quy tắc: {exc}")
        elif rule_status == "VALIDATED":
            if st.button("Phê duyệt và kích hoạt", key="approve_saved_rule"):
                try:
                    approve_rule(rule["rule_id"], rule_dataset, changed_by, reason)
                    updated_rule = copy.deepcopy(rule)
                    updated_rule["enabled"] = True
                    updated_rule["approval_status"] = "ACTIVE"
                    st.session_state["draft_rule"] = updated_rule
                    st.session_state["rule_action_notice"] = (
                        "Đã phê duyệt và kích hoạt quy tắc."
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Không thể kích hoạt quy tắc: {exc}")
        else:
            st.info("Rule này không còn thao tác duyệt trong tab Cố vấn.")

with tabs[1]:
    st.subheader("Danh mục quy tắc chất lượng dữ liệu")
    catalog = []
    rule_options = {}
    for rule in list_saved_rules():
        dataset_name = rule["dataset"]
        catalog.append({
            "Mã quy tắc": rule["rule_id"],
            "Mã nghiệp vụ": rule["rule_code"],
            "Tập dữ liệu": _dataset_label(dataset_name),
            "Phiên bản": rule["version"],
            "Ngày tạo": str(rule.get("created_at", "Không rõ")),
            "Mức độ": SEVERITY_LABELS.get(rule["severity"], rule["severity"]),
            "Trạng thái": "Đang áp dụng" if rule["enabled"] else "Đã tắt",
            "Phê duyệt": APPROVAL_LABELS.get(
                rule["approval_status"],
                rule["approval_status"],
            ),
        })
        option_label = (
            f'{rule["rule_id"]} — {_dataset_label(dataset_name)} · '
            f'v{rule["version"]} · {APPROVAL_LABELS.get(rule["approval_status"], rule["approval_status"])}'
        )
        rule_options[option_label] = (dataset_name, rule)
    st.caption("Danh mục được sắp xếp theo ngày tạo mới nhất trước.")
    st.dataframe(
        pd.DataFrame(catalog),
        hide_index=True,
        use_container_width=True,
    )
    selected_rule = st.selectbox(
        "Chọn quy tắc để xem chi tiết",
        list(rule_options),
    )
    dataset_name, rule = rule_options[selected_rule]
    rule_id = rule["rule_id"]
    st.caption(
        "Các mã trường và trạng thái trong YAML là giá trị kỹ thuật; giữ nguyên "
        "để đối chiếu với Metadata."
    )
    st.code(yaml.safe_dump(rule, allow_unicode=True, sort_keys=False), language="yaml")
    if st.button("Tắt quy tắc"):
        disable_rule(
            rule_id,
            dataset_name,
            "Người demo",
            "Tắt quy tắc từ Ops Console",
        )
        st.warning("Đã tắt quy tắc. Lịch sử và dữ liệu audit vẫn được giữ.")

with tabs[2]:
    st.subheader("Giám sát quá trình ETL")
    try:
        runs = query(
            """
            SELECT r.etl_run_id, r.pipeline_name, r.load_type, r.status,
                   r.started_at, r.finished_at, r.duration_ms, r.source_name,
                   r.rule_set_hash, r.error_message, r.lset_before, r.lset_after, r.cet,
                   d.dataset_name, d.rows_read, d.rows_accepted, d.rows_rejected,
                   d.rows_normalized, d.rows_warned
            FROM control.etl_runs r
            LEFT JOIN control.etl_dataset_stats d USING (etl_run_id)
            ORDER BY r.started_at DESC
            LIMIT 500
            """
        )
        if runs.empty:
            st.info(
                "Chưa có lịch sử chạy ETL trong database TEST. Hãy chạy pipeline "
                "trên Mage TEST, rồi tải lại trang."
            )
        else:
            latest_run_id, dataset_chart = latest_run_dataset_chart(runs)
            latest_run = runs[runs["etl_run_id"] == latest_run_id].iloc[0]
            latest_started = localize_timestamp(latest_run["started_at"])
            latest_run_caption = (
                f'{_pipeline_label(latest_run["pipeline_name"])} · '
                f'ETL {latest_run_id} · '
                f'{STATUS_LABELS.get(latest_run["status"], latest_run["status"])} · '
                f'{latest_started:%Y-%m-%d %H:%M:%S} giờ Việt Nam (UTC+7)'
            )
            has_latest_stats = not dataset_chart.empty
            latest_rows_read = (
                int(dataset_chart["Đọc từ nguồn"].sum()) if has_latest_stats else "—"
            )
            latest_rows_accepted = (
                int(dataset_chart["Nạp vào Stage"].sum()) if has_latest_stats else "—"
            )
            latest_rows_rejected = (
                int(dataset_chart["Cách ly"].sum()) if has_latest_stats else "—"
            )
            duration_ms = latest_run["duration_ms"]
            if pd.isna(duration_ms):
                duration_label = "—"
            elif duration_ms >= 60_000:
                duration_label = f"{duration_ms / 60_000:.1f} phút"
            else:
                duration_label = f"{duration_ms / 1_000:.1f} giây"

            c1, c2, c3, c4, c5, c6 = st.columns(6)
            c1.metric("Quy trình gần nhất", _pipeline_label(latest_run["pipeline_name"]))
            c2.metric("Trạng thái run", STATUS_LABELS.get(latest_run["status"], latest_run["status"]))
            c3.metric("Thời lượng run", duration_label)
            c4.metric("Dòng đọc từ nguồn", latest_rows_read)
            c5.metric("Dòng nạp vào Stage", latest_rows_accepted)
            c6.metric("Dòng bị cách ly", latest_rows_rejected)
            st.caption(
                f"KPI bên trên chỉ phản ánh lần chạy gần nhất: {latest_run_caption}. "
                "Bộ lọc lịch sử phía dưới không thay đổi các KPI này."
            )

            filter_columns = st.columns(4)
            pipeline_options = [
                "All",
                *sorted(runs["pipeline_name"].dropna().unique().tolist()),
            ]
            pipeline_filter = filter_columns[0].selectbox(
                "Quy trình",
                pipeline_options,
                format_func=lambda value: (
                    "Tất cả" if value == "All" else _pipeline_label(value)
                ),
            )
            dataset_filter = filter_columns[1].selectbox(
                "Tập dữ liệu",
                ["All"] + sorted(runs["dataset_name"].dropna().unique().tolist()),
                format_func=lambda value: (
                    "Tất cả" if value == "All" else _dataset_label(value)
                ),
            )
            status_filter = filter_columns[2].selectbox(
                "Trạng thái",
                ["All", "SUCCESS", "FAILED", "RUNNING"],
                format_func=lambda value: (
                    "Tất cả" if value == "All" else STATUS_LABELS.get(value, value)
                ),
            )
            date_range = filter_columns[3].date_input(
                "Khoảng ngày chạy",
                value=None,
            )
            filtered_runs = runs.copy()
            if pipeline_filter != "All":
                filtered_runs = filtered_runs[filtered_runs["pipeline_name"] == pipeline_filter]
            if dataset_filter != "All":
                filtered_runs = filtered_runs[filtered_runs["dataset_name"] == dataset_filter]
            if status_filter != "All":
                filtered_runs = filtered_runs[filtered_runs["status"] == status_filter]
            if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
                start = (
                    pd.Timestamp(date_range[0])
                    .tz_localize(DASHBOARD_TIMEZONE)
                    .tz_convert("UTC")
                )
                end = (
                    (pd.Timestamp(date_range[1]) + pd.Timedelta(days=1))
                    .tz_localize(DASHBOARD_TIMEZONE)
                    .tz_convert("UTC")
                )
                started = pd.to_datetime(filtered_runs["started_at"], utc=True)
                filtered_runs = filtered_runs[(started >= start) & (started < end)]

            ds = query(
                """
                SELECT dataset_name, rows_read AS input_rows,
                       rows_accepted AS accepted_rows,
                       rows_rejected AS rejected_rows,
                       rows_normalized AS normalized_rows,
                       rows_warned AS warned_rows
                FROM control.etl_dataset_stats
                WHERE etl_run_id = %s
                ORDER BY dataset_name
                """,
                (latest_run_id,),
            )
            rules = query(
                """
                SELECT r.rule_id, r.rule_version, r.dataset_name,
                       SUM(r.failed_rows) AS failed_rows,
                       SUM(r.warned_rows) AS warned_rows,
                       SUM(r.rejected_rows) AS rejected_rows
                FROM control.etl_rule_results r
                WHERE r.etl_run_id = %s
                GROUP BY r.rule_id, r.rule_version, r.dataset_name
                ORDER BY r.rule_id
                """,
                (latest_run_id,),
            )

            filtered_run_totals = filtered_runs.drop_duplicates(subset=["etl_run_id"])
            run_chart = (
                filtered_run_totals
                .groupby(["pipeline_name", "status"])
                .size()
                .unstack(fill_value=0)
                .sort_index()
            )
            status_order = [
                status for status in ("SUCCESS", "FAILED", "RUNNING")
                if status in run_chart.columns
            ]
            status_order.extend(
                status for status in run_chart.columns if status not in status_order
            )
            run_colors = [STATUS_COLORS.get(status, "#D4AF37") for status in status_order]
            run_chart = run_chart[status_order].rename(columns=STATUS_LABELS)
            run_chart.index = run_chart.index.map(_pipeline_label)

            dataset_chart.index = dataset_chart.index.map(_dataset_label)
            rule_chart = rules.copy()
            if not rule_chart.empty:
                rule_chart["rule_label"] = (
                    rule_chart["rule_id"].astype(str)
                    + " v"
                    + rule_chart["rule_version"].astype(str)
                    + " ("
                    + rule_chart["dataset_name"].map(_dataset_label)
                    + ")"
                )
                rule_chart = (
                    rule_chart
                    .sort_values("failed_rows", ascending=False)
                    .set_index("rule_label")[["warned_rows", "rejected_rows"]]
                    .rename(columns={
                        "warned_rows": "Cảnh báo, vẫn giữ",
                        "rejected_rows": "Cách ly",
                    })
                )

            st.subheader("Biểu đồ kiểm soát ETL")
            chart1, chart2 = st.columns(2)
            with chart1:
                st.markdown("**Số lần chạy theo trạng thái**")
                st.caption(
                    "Cho biết lịch sử run thành công/thất bại theo quy trình. Mỗi "
                    "etl_run_id chỉ tính một lần; các bộ lọc phía trên được áp dụng."
                )
                if run_chart.empty:
                    st.info("Không có lần chạy phù hợp với bộ lọc.")
                else:
                    st.bar_chart(run_chart, color=run_colors)
            with chart2:
                st.markdown("**Số dòng nạp theo tập dữ liệu — lần chạy Mage gần nhất**")
                st.caption(
                    f"Lần chạy: {latest_run_caption}. So sánh số dòng đọc từ nguồn, "
                    "nạp vào Stage và cách ly; không cộng dồn lịch sử và không phụ "
                    "thuộc các bộ lọc lịch sử phía trên."
                )
                if dataset_chart.empty:
                    st.info("Lần chạy gần nhất chưa có thống kê theo tập dữ liệu.")
                else:
                    st.bar_chart(
                        dataset_chart,
                        color=["#FFF1A8", "#F2C94C", "#B8860B"],
                    )
            st.markdown("**Kết quả quy tắc — lần chạy Mage gần nhất**")
            st.caption(
                f"Lần chạy: {latest_run_caption}. Cảnh báo là vẫn giữ dòng; cách ly "
                "là không nạp dòng vào Stage nhưng vẫn lưu bản gốc và lý do."
            )
            if rule_chart.empty:
                st.info("Lần chạy gần nhất chưa ghi nhận kết quả quy tắc.")
            else:
                st.bar_chart(rule_chart, color=["#F2C94C", "#B8860B"])

            st.subheader("Lịch sử chạy")
            run_display = _localized_frame(
                filtered_runs.rename(columns={
                    "etl_run_id": "Mã lần chạy",
                    "pipeline_name": "Quy trình",
                    "load_type": "Kiểu nạp",
                    "status": "Trạng thái",
                    "started_at": "Thời điểm bắt đầu",
                    "finished_at": "Thời điểm kết thúc",
                    "duration_ms": "Thời lượng (mili giây)",
                    "source_name": "Nguồn dữ liệu",
                    "rule_set_hash": "Mã bộ quy tắc",
                    "error_message": "Chi tiết lỗi",
                    "lset_before": "LSET trước khi chạy",
                    "lset_after": "LSET sau khi chạy",
                    "cet": "CET",
                    "dataset_name": "Tập dữ liệu",
                    "rows_read": "Số dòng đã đọc",
                    "rows_accepted": "Số dòng được giữ",
                    "rows_rejected": "Số dòng cách ly",
                }),
                {
                    "Quy trình": PIPELINE_LABELS,
                    "Kiểu nạp": LOAD_TYPE_LABELS,
                    "Trạng thái": STATUS_LABELS,
                    "Tập dữ liệu": DATASET_LABELS,
                },
            )
            st.dataframe(run_display, hide_index=True, use_container_width=True)

            st.subheader("Thống kê ETL theo tập dữ liệu — lần chạy gần nhất")
            st.caption(f"Lần chạy: {latest_run_caption}. Mỗi dòng là một dataset của run này.")
            dataset_display = ds.rename(columns={
                "dataset_name": "Tập dữ liệu",
                "input_rows": "Số dòng đầu vào",
                "accepted_rows": "Số dòng được giữ",
                "rejected_rows": "Số dòng cách ly",
                "normalized_rows": "Số dòng đã chuẩn hóa",
                "warned_rows": "Số dòng cảnh báo",
            })
            dataset_display["Tập dữ liệu"] = dataset_display["Tập dữ liệu"].map(
                lambda value: DATASET_LABELS.get(value, value)
            )
            st.dataframe(dataset_display, hide_index=True, use_container_width=True)

            st.subheader("Kết quả quy tắc — lần chạy Mage gần nhất")
            st.caption(f"Lần chạy: {latest_run_caption}. Không cộng dồn kết quả các run cũ.")
            rule_display = rules.rename(columns={
                "rule_id": "Mã quy tắc",
                "rule_version": "Phiên bản",
                "dataset_name": "Tập dữ liệu",
                "failed_rows": "Số dòng vi phạm",
                "warned_rows": "Số dòng cảnh báo",
                "rejected_rows": "Số dòng cách ly",
            })
            rule_display["Tập dữ liệu"] = rule_display["Tập dữ liệu"].map(
                lambda value: DATASET_LABELS.get(value, value)
            )
            st.dataframe(rule_display, hide_index=True, use_container_width=True)

            rejects = query(
                """
                SELECT reject_id, etl_run_id, dataset_name, source_file,
                       source_row_number, business_key, raw_record, violations, rejected_at
                FROM control.etl_rejects
                ORDER BY rejected_at DESC
                LIMIT 500
                """
            )
            st.subheader("Dữ liệu bị cách ly")
            st.caption(
                "Cách ly không phải xóa dữ liệu: dòng vi phạm không được nạp vào "
                "Stage, nhưng bản ghi gốc và lý do vẫn được lưu trong nhật ký."
            )
            reject_display = rejects.rename(columns={
                "reject_id": "Mã bản ghi cách ly",
                "etl_run_id": "Mã lần chạy",
                "dataset_name": "Tập dữ liệu",
                "source_file": "Tệp nguồn",
                "source_row_number": "Số dòng trong tệp",
                "business_key": "Khóa định danh",
                "raw_record": "Bản ghi gốc",
                "violations": "Các vi phạm",
                "rejected_at": "Thời điểm cách ly",
            })
            if "Tập dữ liệu" in reject_display.columns:
                reject_display["Tập dữ liệu"] = reject_display["Tập dữ liệu"].map(
                    lambda value: DATASET_LABELS.get(value, value)
                )
            st.dataframe(reject_display, hide_index=True, use_container_width=True)
            if not rejects.empty:
                selected_reject = st.selectbox(
                    "Chọn bản ghi cách ly để xem chi tiết",
                    rejects["reject_id"].tolist(),
                )
                reject = rejects[rejects["reject_id"] == selected_reject].iloc[0]
                st.json({
                    "Khóa định danh": reject["business_key"],
                    "Bản ghi gốc (tên trường giữ theo CSV)": reject["raw_record"],
                    "Các vi phạm": [
                        _localized_violation(item)
                        for item in reject["violations"]
                    ],
                })

            errors = runs[runs["status"] == "FAILED"]
            st.subheader("Các lần chạy thất bại")
            error_display = _localized_frame(
                errors.rename(columns={
                    "etl_run_id": "Mã lần chạy",
                    "pipeline_name": "Quy trình",
                    "load_type": "Kiểu nạp",
                    "status": "Trạng thái",
                    "started_at": "Thời điểm bắt đầu",
                    "finished_at": "Thời điểm kết thúc",
                    "duration_ms": "Thời lượng (mili giây)",
                    "source_name": "Nguồn dữ liệu",
                    "rule_set_hash": "Mã bộ quy tắc",
                    "error_message": "Chi tiết lỗi",
                    "lset_before": "LSET trước khi chạy",
                    "lset_after": "LSET sau khi chạy",
                    "cet": "CET",
                    "dataset_name": "Tập dữ liệu",
                    "rows_read": "Số dòng đã đọc",
                    "rows_accepted": "Số dòng được giữ",
                    "rows_rejected": "Số dòng cách ly",
                }),
                {
                    "Quy trình": PIPELINE_LABELS,
                    "Kiểu nạp": LOAD_TYPE_LABELS,
                    "Trạng thái": STATUS_LABELS,
                    "Tập dữ liệu": DATASET_LABELS,
                },
            )
            st.dataframe(error_display, hide_index=True, use_container_width=True)

            watermark = query(
                """
                SELECT pipeline_name, lset
                FROM control.etl_watermark
                """
            )
            st.subheader("Mốc dữ liệu tăng dần")
            watermark_display = watermark.rename(columns={
                "pipeline_name": "Quy trình",
                "lset": "Mốc LSET",
            })
            watermark_display["Quy trình"] = watermark_display["Quy trình"].map(
                lambda value: PIPELINE_LABELS.get(value, value)
            )
            st.dataframe(watermark_display, hide_index=True, use_container_width=True)
            st.caption(
                "LSET/CET là các mốc thời gian kỹ thuật. Nếu được ghi nhận theo "
                "lần chạy, xem các cột LSET trước/sau và CET trong Lịch sử chạy."
            )
            st.caption(
                "Nạp tăng dần hiện là mô phỏng bằng batch CSV; Loader chưa lọc "
                "dữ liệu nguồn theo LSET/CET và đây chưa phải CDC thời gian thực."
            )
    except Exception as exc:
        st.error(f"Không truy vấn được dữ liệu kiểm soát ETL: {exc}")
