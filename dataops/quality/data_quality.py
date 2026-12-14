from __future__ import annotations

import argparse
import contextlib
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

LOGGER = logging.getLogger(__name__)


def _load_contract(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def _is_missing(value: Any) -> bool:
    if pd.isna(value):
        return True
    if isinstance(value, str):
        return value.strip().lower() in {"", "nan", "none", "null", "nat"}
    return False


def _normalize_text_columns(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()
    for column in result.select_dtypes(include=["object", "string"]).columns:
        values = result[column].astype("string").str.strip()
        result[column] = values.mask(values.str.lower().isin(["", "nan", "none", "null", "nat"]))
    return result


def _apply_aliases(
    df: pd.DataFrame, aliases: dict[str, list[str]]
) -> tuple[pd.DataFrame, dict[str, str]]:
    result = df.copy()
    applied: dict[str, str] = {}
    for canonical, candidates in aliases.items():
        if canonical in result.columns:
            continue
        for candidate in candidates:
            if candidate in result.columns:
                result = result.rename(columns={candidate: canonical})
                applied[candidate] = canonical
                break
    return result, applied


def _normalize_types(
    df: pd.DataFrame, contract: dict[str, Any]
) -> tuple[pd.DataFrame, dict[str, int], dict[str, int], dict[str, int]]:
    """Normalize dates, numeric values, durations in milliseconds and epoch timestamps."""
    result = df.copy()
    conversion_failures: dict[str, int] = {}
    epoch_values: dict[str, int] = {}
    sentinel_replacements: dict[str, int] = {}

    for column in contract.get("date_columns", []):
        if column in result.columns:
            original = result[column]
            converted = pd.to_datetime(original, errors="coerce", utc=True)
            conversion_failures[column] = int((original.notna() & converted.isna()).sum())
            replaced = 0
            for sentinel in contract.get("date_sentinel_values", {}).get(column, []):
                sentinel_ts = pd.to_datetime(sentinel, utc=True)
                sentinel_mask = converted.eq(sentinel_ts)
                replaced += int(sentinel_mask.sum())
                converted = converted.mask(sentinel_mask)
            if replaced:
                sentinel_replacements[column] = replaced
            result[column] = converted

    duration_columns = contract.get("duration_columns", {})
    for column, settings in duration_columns.items():
        if column not in result.columns:
            continue
        original = pd.to_numeric(result[column], errors="coerce")
        conversion_failures[column] = int((result[column].notna() & original.isna()).sum())
        threshold = float(settings.get("epoch_timestamp_threshold", 100_000_000_000))
        epoch_mask = original.abs() >= threshold
        epoch_count = int(epoch_mask.sum())
        epoch_values[column] = epoch_count

        # Some source rows contain Unix epoch milliseconds in a duration field.
        # Preserve their timestamp meaning in a companion column instead of
        # turning them into implausible multi-decade durations.
        if epoch_count:
            epoch_column = f"{column}__epoch_datetime"
            result[epoch_column] = pd.to_datetime(
                original.where(epoch_mask), unit="ms", errors="coerce", utc=True
            )
        duration_ms = original.mask(epoch_mask)
        result[column] = pd.to_timedelta(duration_ms, unit="ms", errors="coerce")

    for column in contract.get("numeric_columns", []):
        if column in result.columns:
            original = result[column]
            converted = pd.to_numeric(original, errors="coerce")
            conversion_failures[column] = int((original.notna() & converted.isna()).sum())
            result[column] = converted

    # This source field stores epoch timestamps, sometimes in seconds and
    # sometimes in milliseconds. Normalize both representations to UTC.
    for column, settings in contract.get("epoch_datetime_columns", {}).items():
        if column not in result.columns:
            continue
        original = pd.to_numeric(result[column], errors="coerce")
        conversion_failures[column] = int((result[column].notna() & original.isna()).sum())
        if settings.get("unit") == "auto_seconds_or_milliseconds":
            is_ms = original.abs() >= 100_000_000_000
            seconds_values = original.where(~is_ms)
            milliseconds_values = original.where(is_ms)
            seconds_dt = pd.to_datetime(seconds_values, unit="s", errors="coerce", utc=True)
            milliseconds_dt = pd.to_datetime(
                milliseconds_values, unit="ms", errors="coerce", utc=True
            )
            result[column] = seconds_dt.combine_first(milliseconds_dt)
        else:
            result[column] = pd.to_datetime(
                original, unit=settings.get("unit", "ms"), errors="coerce", utc=True
            )

    truthy = {
        "true": True,
        "1": True,
        "да": True,
        "yes": True,
        "false": False,
        "0": False,
        "нет": False,
        "no": False,
    }
    for column in contract.get("boolean_columns", []):
        if column in result.columns:
            original = result[column]
            normalized = original.astype("string").str.strip().str.lower()
            converted = normalized.map(truthy).astype("boolean")
            conversion_failures[column] = int((original.notna() & converted.isna()).sum())
            result[column] = converted

    return result, conversion_failures, epoch_values, sentinel_replacements


def _feature_stats(df: pd.DataFrame, top_categories: int) -> list[dict[str, Any]]:
    stats: list[dict[str, Any]] = []
    row_count = len(df)
    for column in df.columns:
        series = df[column]
        non_null = series.dropna()
        item: dict[str, Any] = {
            "column": column,
            "dtype": str(series.dtype),
            "rows": row_count,
            "missing_count": int(series.isna().sum()),
            "missing_pct": round(float(series.isna().mean() * 100), 2) if row_count else 0.0,
            "unique_count": int(non_null.nunique(dropna=True)),
        }
        if pd.api.types.is_timedelta64_dtype(series):
            if len(non_null):
                seconds = non_null.dt.total_seconds()
                item.update(
                    {
                        "min": str(non_null.min()),
                        "max": str(non_null.max()),
                        "mean_seconds": float(seconds.mean()),
                        "median_seconds": float(seconds.median()),
                        "negative_count": int((seconds < 0).sum()),
                    }
                )
        elif pd.api.types.is_numeric_dtype(series):
            if len(non_null):
                item.update(
                    {
                        "min": _json_value(non_null.min()),
                        "max": _json_value(non_null.max()),
                        "mean": _json_value(non_null.mean()),
                        "median": _json_value(non_null.median()),
                        "std": _json_value(non_null.std()),
                        "negative_count": int((non_null < 0).sum()),
                    }
                )
        elif pd.api.types.is_datetime64_any_dtype(series):
            if len(non_null):
                item["min"] = _json_value(non_null.min())
                item["max"] = _json_value(non_null.max())
        else:
            if len(non_null):
                counts = non_null.astype(str).value_counts().head(top_categories)
                item["top_values"] = [{"value": str(k), "count": int(v)} for k, v in counts.items()]
                if series.dtype == "object" or pd.api.types.is_string_dtype(series):
                    lengths = non_null.astype(str).str.len()
                    item["text_length_mean"] = round(float(lengths.mean()), 2)
                    item["text_length_max"] = int(lengths.max())
        stats.append(item)
    return stats


def _json_value(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return value


def _write_parquet(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False, engine="pyarrow")


def run_data_quality(
    source: Path,
    contract_path: Path,
    output_dir: Path,
    batch_id: str | None = None,
) -> dict[str, Any]:
    """Clean a raw Parquet batch, create dashboard feature tables and quality reports."""
    contract = _load_contract(contract_path)
    batch_id = batch_id or source.parent.name
    output_dir = output_dir / batch_id
    output_dir.mkdir(parents=True, exist_ok=True)

    raw = pd.read_parquet(source, engine="pyarrow")
    source_rows, source_columns = raw.shape
    df = _normalize_text_columns(raw)
    df, aliases_applied = _apply_aliases(df, contract.get("date_aliases", {}))
    df, conversion_failures, epoch_values, sentinel_replacements = _normalize_types(df, contract)

    required = [c for c in contract.get("required_row_fields", []) if c in df.columns]
    absent_required = sorted(set(contract.get("required_row_fields", [])) - set(df.columns))
    if absent_required:
        raise ValueError(f"Required columns are absent from source: {absent_required}")

    invalid_mask = df[required].isna().any(axis=1)
    rejected = df.loc[invalid_mask].copy()
    if not rejected.empty:
        rejected.insert(0, "_dq_rejection_reason", "missing_required_field")
    accepted = df.loc[~invalid_mask].copy()

    exact_duplicates = int(accepted.duplicated().sum())
    accepted = accepted.drop_duplicates().copy()
    duplicate_entity_ids = (
        int(accepted["EntityId"].duplicated(keep=False).sum()) if "EntityId" in accepted else 0
    )

    explicit_drop = [c for c in contract.get("explicit_drop_columns", []) if c in accepted.columns]
    accepted = accepted.drop(columns=explicit_drop)
    all_null_columns = [c for c in accepted.columns if accepted[c].isna().all()]
    if contract.get("drop_all_null_columns_from_cleaned", True):
        accepted = accepted.drop(columns=all_null_columns)

    _write_parquet(accepted, output_dir / "cleaned.parquet")
    if not rejected.empty:
        _write_parquet(rejected, output_dir / "rejected_rows.parquet")
    else:
        # A rerun for the same batch must not retain a stale rejection artifact.
        with contextlib.suppress(FileNotFoundError):
            (output_dir / "rejected_rows.parquet").unlink()

    feature_tables: dict[str, dict[str, Any]] = {}
    feature_stats: list[dict[str, Any]] = []
    for group_name, requested_columns in contract.get("feature_groups", {}).items():
        present = [c for c in requested_columns if c in accepted.columns]
        # Include derived UTC timestamps that were separated from duration fields.
        for requested in requested_columns:
            companion = f"{requested}__epoch_datetime"
            if companion in accepted.columns:
                present.append(companion)
        # Distinguish a column absent in the source from a present-but-all-null column
        # that was removed by the cleaning policy.
        missing = [c for c in requested_columns if c not in df.columns]
        all_null_requested = [c for c in requested_columns if c in all_null_columns]
        if "EntityId" in accepted.columns and "EntityId" not in present:
            present.insert(0, "EntityId")
        table = accepted.loc[:, list(dict.fromkeys(present))].copy()
        dropped_constants: list[str] = []
        if contract.get("drop_constant_columns_from_feature_tables", False):
            dropped_constants = [
                c for c in table.columns if c != "EntityId" and table[c].nunique(dropna=True) <= 1
            ]
            table = table.drop(columns=dropped_constants)
        _write_parquet(table, output_dir / "features" / f"{group_name}.parquet")
        feature_tables[group_name] = {
            "file": f"features/{group_name}.parquet",
            "rows": len(table),
            "columns": list(table.columns),
            "missing_requested_columns": missing,
            "all_null_requested_columns": all_null_requested,
            "dropped_constant_columns": dropped_constants,
        }
        feature_stats.extend(_feature_stats(table, int(contract.get("top_categories", 20))))

    # Column-level diagnostics for the cleaned dataset (including columns not selected as features).
    all_stats = _feature_stats(accepted, int(contract.get("top_categories", 20)))
    stats_frame = pd.DataFrame(all_stats)
    stats_frame.to_csv(output_dir / "feature_statistics.csv", index=False, encoding="utf-8-sig")
    with (output_dir / "feature_statistics.json").open("w", encoding="utf-8") as stream:
        json.dump(all_stats, stream, ensure_ascii=False, indent=2, default=str)

    # Business-rule checks are warnings; only missing EntityId/Создан cause row rejection.
    checks: list[dict[str, Any]] = []
    checks.append(
        {
            "check": "required_row_fields_present",
            "status": "pass",
            "invalid_rows": int(invalid_mask.sum()),
        }
    )
    checks.append(
        {
            "check": "exact_duplicate_rows",
            "status": "warning" if exact_duplicates else "pass",
            "count": exact_duplicates,
        }
    )
    checks.append(
        {
            "check": "duplicate_entity_ids",
            "status": "warning" if duplicate_entity_ids else "pass",
            "rows_in_duplicate_groups": duplicate_entity_ids,
        }
    )
    for column, count in conversion_failures.items():
        checks.append(
            {
                "check": f"type_conversion:{column}",
                "status": "warning" if count else "pass",
                "failed_values": count,
            }
        )

    for column in contract.get("numeric_columns", []):
        if column in accepted.columns:
            negatives = int((accepted[column].dropna() < 0).sum())
            checks.append(
                {
                    "check": f"non_negative:{column}",
                    "status": "warning" if negatives else "pass",
                    "negative_values": negatives,
                }
            )

    for column in contract.get("duration_columns", {}):
        if column in accepted.columns:
            negatives = int((accepted[column].dropna() < pd.Timedelta(0)).sum())
            checks.append(
                {
                    "check": f"non_negative_duration_ms:{column}",
                    "status": "warning" if negatives else "pass",
                    "negative_values": negatives,
                    "unit_converted_from": "milliseconds",
                    "epoch_timestamp_values_separated": epoch_values.get(column, 0),
                }
            )
            if epoch_values.get(column, 0):
                checks.append(
                    {
                        "check": f"epoch_values_in_duration_field:{column}",
                        "status": "warning",
                        "count": epoch_values[column],
                        "action": f"Moved to {column}__epoch_datetime; duration value set to null",
                    }
                )

    for rule in contract.get("date_order_checks", []):
        column, reference = rule["column"], rule["reference"]
        if column in accepted.columns and reference in accepted.columns:
            invalid_order = int(
                (
                    accepted[column].notna()
                    & accepted[reference].notna()
                    & (accepted[column] < accepted[reference])
                ).sum()
            )
            checks.append(
                {
                    "check": f"date_not_before:{column}:{reference}",
                    "status": "warning" if invalid_order else "pass",
                    "invalid_rows": invalid_order,
                }
            )

    phase_column = "Фаза реагирования"
    close_column = contract.get("closed_phase_date_column")
    if phase_column in accepted.columns and close_column in accepted.columns:
        closed_values = set(contract.get("closed_phase_values", []))
        is_closed = (
            accepted[phase_column]
            .astype("string")
            .str.split("~~\\|\\|~~")
            .apply(lambda parts: any(part.strip() in closed_values for part in parts))
        )
        missing_close = int((is_closed & accepted[close_column].isna()).sum())
        checks.append(
            {
                "check": f"closed_phase_missing_date:{close_column}",
                "status": "warning" if missing_close else "pass",
                "rows": missing_close,
            }
        )

    report = {
        "batch_id": batch_id,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "source_file": str(source),
        "source_rows": source_rows,
        "source_columns_count": source_columns,
        "cleaned_rows": len(accepted),
        "rejected_rows": len(rejected),
        "exact_duplicate_rows_removed": exact_duplicates,
        "rows_with_duplicate_entity_id_after_exact_deduplication": duplicate_entity_ids,
        "required_row_fields": contract.get("required_row_fields", []),
        "missing_required_columns": absent_required,
        "applied_column_aliases": aliases_applied,
        "all_null_columns_removed": all_null_columns
        if contract.get("drop_all_null_columns_from_cleaned", True)
        else [],
        "explicitly_dropped_columns": explicit_drop,
        "feature_tables": feature_tables,
        "checks": checks,
        "epoch_timestamp_values_separated_from_duration_fields": epoch_values,
        "date_sentinel_values_replaced": sentinel_replacements,
    }
    with (output_dir / "data_quality_report.json").open("w", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, default=str)
    LOGGER.info("Data Quality completed: %s", output_dir)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SOC Data Quality and dashboard feature extraction"
    )
    parser.add_argument("--source", type=Path, required=True, help="Path to raw source.parquet")
    parser.add_argument(
        "--contract", type=Path, default=Path("dataops/config/data_quality_contract.json")
    )
    parser.add_argument("--output-dir", type=Path, default=Path("dataops/storage/processed"))
    parser.add_argument("--batch-id", default=None)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s: %(message)s"
    )
    report = run_data_quality(args.source, args.contract, args.output_dir, args.batch_id)
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
