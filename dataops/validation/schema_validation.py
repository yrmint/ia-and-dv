"""Parquet schema validation for extracted SOC data batches."""

from __future__ import annotations

import argparse
import json
import logging
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger("dataops.schema_validation")


def load_contract(contract_path: str | Path) -> dict[str, Any]:
    """Load and minimally validate the JSON schema contract."""
    path = Path(contract_path)
    if not path.is_file():
        raise FileNotFoundError(f"Schema contract does not exist: {path}")

    contract = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(contract.get("required_columns", []), list):
        raise ValueError("'required_columns' must be a JSON array")
    if not isinstance(contract.get("expected_types", {}), dict):
        raise ValueError("'expected_types' must be a JSON object")

    return contract


def normalize_arrow_type(arrow_type: Any) -> str:
    """Map a PyArrow type to a small set of logical types."""
    import pyarrow as pa

    if pa.types.is_dictionary(arrow_type):
        return normalize_arrow_type(arrow_type.value_type)
    if pa.types.is_string(arrow_type) or pa.types.is_large_string(arrow_type):
        return "string"
    if pa.types.is_timestamp(arrow_type):
        return "timestamp"
    if pa.types.is_date(arrow_type):
        return "date"
    if pa.types.is_boolean(arrow_type):
        return "boolean"
    if pa.types.is_integer(arrow_type):
        return "integer"
    if pa.types.is_floating(arrow_type) or pa.types.is_decimal(arrow_type):
        return "number"
    if pa.types.is_binary(arrow_type) or pa.types.is_large_binary(arrow_type):
        return "binary"
    if pa.types.is_list(arrow_type) or pa.types.is_large_list(arrow_type):
        return "list"
    if pa.types.is_struct(arrow_type):
        return "struct"
    return str(arrow_type)


def type_matches(actual: str, expected: str | list[str]) -> bool:
    """Check a normalized actual type against one or more allowed types."""
    allowed = [expected] if isinstance(expected, str) else expected
    return actual in allowed


def validate_schema_fields(
    fields: list[dict[str, Any]],
    contract: dict[str, Any],
) -> dict[str, Any]:
    """Validate a serializable list of schema fields against a contract.

    This function is separated from PyArrow so its business rules can be
    unit-tested without requiring a Parquet engine.
    """
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    names = [field["name"] for field in fields]
    duplicates = sorted(name for name, count in Counter(names).items() if count > 1)
    for name in duplicates:
        errors.append(
            {
                "code": "DUPLICATE_COLUMN",
                "column": name,
                "message": f"Column name '{name}' occurs more than once.",
            }
        )

    required_columns = contract.get("required_columns", [])
    missing = [name for name in required_columns if name not in names]
    for name in missing:
        errors.append(
            {
                "code": "MISSING_REQUIRED_COLUMN",
                "column": name,
                "message": f"Required column '{name}' is missing.",
            }
        )

    actual_types = {field["name"]: field["type"] for field in fields}
    for name, expected in contract.get("expected_types", {}).items():
        if name not in actual_types:
            # Missing required columns are already reported above.
            continue
        actual = actual_types[name]
        if not type_matches(actual, expected):
            allowed = [expected] if isinstance(expected, str) else expected
            errors.append(
                {
                    "code": "TYPE_MISMATCH",
                    "column": name,
                    "message": (
                        f"Column '{name}' has type '{actual}', "
                        f"expected one of: {', '.join(allowed)}."
                    ),
                }
            )

    expected_names = set(required_columns) | set(contract.get("expected_types", {}))
    known_optional = set(contract.get("optional_columns", []))
    extra = sorted(set(names) - expected_names - known_optional)
    for name in extra:
        warnings.append(
            {
                "code": "UNEXPECTED_COLUMN",
                "column": name,
                "message": (
                    f"Column '{name}' is not listed in the schema contract. "
                    "It is retained; review whether the contract should be updated."
                ),
            }
        )

    if contract.get("fail_on_extra_columns", False) and extra:
        for item in warnings:
            errors.append(
                {
                    "code": "UNEXPECTED_COLUMN_BLOCKING",
                    "column": item["column"],
                    "message": item["message"],
                }
            )

    return {
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "warnings": warnings,
        "columns_count": len(fields),
        "columns": fields,
        "missing_required_columns": missing,
        "unexpected_columns": extra,
    }


def read_parquet_schema(parquet_path: Path) -> list[dict[str, Any]]:
    """Read Parquet schema metadata without loading the table into memory."""
    try:
        import pyarrow.parquet as pq
    except ImportError as error:
        raise RuntimeError(
            "PyArrow is required for Schema Validation. Install it with: uv add pyarrow"
        ) from error

    schema = pq.read_schema(parquet_path)
    return [
        {
            "name": field.name,
            "type": normalize_arrow_type(field.type),
            "arrow_type": str(field.type),
            "nullable": field.nullable,
        }
        for field in schema
    ]


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def validate_batch(
    batch_dir: str | Path,
    contract_path: str | Path,
    reports_dir: str | Path,
) -> dict[str, Any]:
    """Validate schema of an extracted batch and save a JSON report."""
    batch_path = Path(batch_dir).expanduser().resolve()
    manifest_path = batch_path / "manifest.json"
    parquet_path = batch_path / "source.parquet"

    if not manifest_path.is_file():
        raise FileNotFoundError(f"Batch manifest not found: {manifest_path}")
    if not parquet_path.is_file():
        raise FileNotFoundError(f"Extracted Parquet file not found: {parquet_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    batch_id = manifest.get("batch_id", batch_path.name)
    contract = load_contract(contract_path)

    fields = read_parquet_schema(parquet_path)
    result = validate_schema_fields(fields, contract)

    report = {
        "batch_id": batch_id,
        "validated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "stage": "schema_validation",
        "status": result["status"],
        "source_file": str(parquet_path),
        "source_sha256": manifest.get("sha256"),
        "contract_name": contract.get("name", Path(contract_path).stem),
        "contract_version": contract.get("version", "1.0"),
        "columns_count": result["columns_count"],
        "columns": result["columns"],
        "missing_required_columns": result["missing_required_columns"],
        "unexpected_columns": result["unexpected_columns"],
        "errors": result["errors"],
        "warnings": result["warnings"],
    }

    report_path = Path(reports_dir).expanduser().resolve() / batch_id / "schema_validation.json"
    _write_json_atomic(report_path, report)
    report["report_path"] = str(report_path)

    LOGGER.info(
        "Schema validation for batch %s: %s (%d errors, %d warnings)",
        batch_id,
        report["status"],
        len(report["errors"]),
        len(report["warnings"]),
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate the Parquet schema of an extracted DataOps batch."
    )
    parser.add_argument(
        "--batch-dir",
        required=True,
        help="Path to one Extract batch directory containing source.parquet and manifest.json.",
    )
    parser.add_argument(
        "--contract",
        default="dataops/config/soc_schema_contract.json",
        help="Path to the expected schema contract JSON.",
    )
    parser.add_argument(
        "--reports-dir",
        default="dataops/storage/validation",
        help="Directory for validation reports.",
    )
    parser.add_argument("--verbose", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    try:
        report = validate_batch(args.batch_dir, args.contract, args.reports_dir)
    except (FileNotFoundError, ValueError, RuntimeError, OSError, json.JSONDecodeError) as error:
        LOGGER.error("%s", error)
        raise SystemExit(1) from error

    print(f"Batch ID: {report['batch_id']}")
    print(f"Schema validation: {report['status'].upper()}")
    print(f"Columns: {report['columns_count']}")
    print(f"Errors: {len(report['errors'])}")
    print(f"Warnings: {len(report['warnings'])}")
    print(f"Report: {report['report_path']}")

    for item in report["errors"]:
        print(f"ERROR [{item['code']}] {item['message']}")
    for item in report["warnings"]:
        print(f"WARNING [{item['code']}] {item['message']}")

    if report["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
