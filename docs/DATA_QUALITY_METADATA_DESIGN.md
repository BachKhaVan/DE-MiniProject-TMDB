# Data Quality Metadata Design

He thong Data Quality dung file `mage_pipeline/metadata/data_quality_rules.yaml` lam nguon quy tac duy nhat.

## Cau truc

- `metadata_schema_version`: phien ban schema metadata.
- `datasets.<dataset>.rules`: danh sach rule cua movies hoac credits.
- Moi rule co `rule_id`, `rule_code`, `version`, `enabled`, `approval_status`, `priority`, `dataset`, `fields`, expression, parameters, severity, on_success, on_failure, description va rationale.

`priority` quy dinh thu tu thuc thi. Moi expression chi dung whitelist operator: `IS_NOT_NULL`, `IS_NULL`, `NOT_EMPTY`, `AND`, `OR`, `PARSE_DATETIME`, `DEDUPLICATE`, `TRIM_WHITESPACE`.

## Hanh vi mac dinh

- Movies: deduplicate full row, dropna `id/title`, parse `release_date` bang `errors='coerce'`.
- Credits: deduplicate full row, dropna `movie_id`.
- Rule `MOVIES_RELEASE_DATE_REQUIRED` mac dinh DISABLED.
- Khi ACTIVE, release_date NULL/sai dinh dang duoc quarantine va khong vao Stage.

## Rule Engine

`mage_pipeline/utils/data_quality_rule_engine.py` doc va validate metadata, sap xep ACTIVE rule, thuc thi expression va tra accepted DataFrame cung rejected, thong ke, rule result va rule set hash.

De tuong thich voi Mage variable storage, transformer truyen envelope noi bo duoi dang DataFrame mot dong chua JSON string; exporter decode lai accepted DataFrame truoc khi ghi Stage. Cot envelope khong duoc ghi vao Stage.

Khong dung `eval`, `exec`, Python tuy y trong YAML hay SQL tu LLM. Metadata loi hoac operator khong ho tro lam fail ro rang.

## Phan loai

- `PASS`: du lieu dat rule.
- `NORMALIZED`: da chuan hoa, vi du parse datetime.
- `WARNING`: giu du lieu neu action la WARNING_KEEP.
- `QUARANTINED`: khong vao Stage.

Stage khong chua cot noi bo cua Rule Engine.
