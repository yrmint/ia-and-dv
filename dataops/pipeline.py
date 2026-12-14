"""Run the SOC DataOps batch pipeline and publish successful batches."""

from __future__ import annotations

import argparse
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dataops.ingestion.extract import extract_batch
from dataops.quality.data_quality import run_data_quality
from dataops.validation.schema_validation import validate_batch

LOGGER = logging.getLogger("dataops.pipeline")
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Write JSON to a temporary file and atomically replace the destination."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _resolve_path(path: str | Path) -> Path:
    candidate = Path(path).expanduser()
    return candidate.resolve() if candidate.is_absolute() else (PROJECT_ROOT / candidate).resolve()


def run_pipeline(
    source_path: str | Path,
    *,
    raw_dir: str | Path = "dataops/storage/raw",
    reports_dir: str | Path = "dataops/storage/validation",
    processed_dir: str | Path = "dataops/storage/processed",
    schema_contract: str | Path = "dataops/config/soc_schema_contract.json",
    quality_contract: str | Path = "dataops/config/data_quality_contract.json",
    inspect_parquet: bool = True,
) -> dict[str, Any]:
    """Execute Extract -> Schema Validation -> Data Quality -> Publish.

    A batch becomes current only after schema validation and Data Quality
    complete successfully. Failed batches remain available for inspection.
    """
    started_at = datetime.now(UTC)
    source = _resolve_path(source_path)
    raw_root = _resolve_path(raw_dir)
    reports_root = _resolve_path(reports_dir)
    processed_root = _resolve_path(processed_dir)
    schema_contract_path = _resolve_path(schema_contract)
    quality_contract_path = _resolve_path(quality_contract)

    manifest = extract_batch(source, raw_root, inspect_parquet=inspect_parquet)
    batch_id = manifest["batch_id"]
    batch_dir = raw_root / batch_id
    batch_processed_dir = processed_root / batch_id

    report: dict[str, Any] = {
        "batch_id": batch_id,
        "started_at_utc": started_at.isoformat(),
        "source_file": str(source),
        "status": "running",
        "stages": {},
    }

    try:
        schema_report = validate_batch(
            batch_dir=batch_dir,
            contract_path=schema_contract_path,
            reports_dir=reports_root,
        )
        report["stages"]["schema_validation"] = {
            "status": schema_report["status"],
            "report_path": schema_report.get("report_path"),
            "errors_count": len(schema_report.get("errors", [])),
            "warnings_count": len(schema_report.get("warnings", [])),
        }
        if schema_report["status"] != "passed":
            report["status"] = "failed"
            report["failed_stage"] = "schema_validation"
            report["message"] = "Schema validation failed; Data Quality was not started."
            return _finish_report(report, batch_processed_dir)

        quality_report = run_data_quality(
            source=batch_dir / "source.parquet",
            contract_path=quality_contract_path,
            output_dir=processed_root,
            batch_id=batch_id,
        )
        dq_warnings = sum(
            check.get("status") == "warning" for check in quality_report.get("checks", [])
        )
        quality_status = "warning" if dq_warnings else "passed"
        report["stages"]["data_quality"] = {
            "status": quality_status,
            "report_path": str(batch_processed_dir / "data_quality_report.json"),
            "warnings_count": dq_warnings,
            "cleaned_rows": quality_report.get("cleaned_rows"),
            "rejected_rows": quality_report.get("rejected_rows"),
        }

        cleaned_path = batch_processed_dir / "cleaned.parquet"
        if not cleaned_path.is_file():
            raise FileNotFoundError(
                f"Data Quality did not produce the expected output: {cleaned_path}"
            )

        report["status"] = quality_status
        report["published"] = True
        report["cleaned_path"] = str(cleaned_path)
        report["finished_at_utc"] = datetime.now(UTC).isoformat()
        _write_json_atomic(batch_processed_dir / "pipeline_report.json", report)

        # Publish last: consumers never see a batch until all stages succeed.
        _write_json_atomic(
            processed_root / "current.json",
            {
                "batch_id": batch_id,
                "cleaned_path": f"{batch_id}/cleaned.parquet",
                "published_at_utc": datetime.now(UTC).isoformat(),
                "pipeline_status": quality_status,
            },
        )
        LOGGER.info("Published SOC batch %s (%s)", batch_id, quality_status)
        return report

    except Exception as error:
        report["status"] = "failed"
        report["failed_stage"] = (
            "data_quality" if "schema_validation" in report["stages"] else "schema_validation"
        )
        report["error"] = f"{type(error).__name__}: {error}"
        LOGGER.exception("DataOps pipeline failed for batch %s", batch_id)
        _finish_report(report, batch_processed_dir)
        raise


def _finish_report(report: dict[str, Any], batch_dir: Path) -> dict[str, Any]:
    report["finished_at_utc"] = datetime.now(UTC).isoformat()
    report["published"] = False
    _write_json_atomic(batch_dir / "pipeline_report.json", report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the SOC DataOps batch pipeline and publish the cleaned dataset."
    )
    parser.add_argument("--source", required=True, type=Path, help="Source Parquet file.")
    parser.add_argument("--raw-dir", default="dataops/storage/raw", type=Path)
    parser.add_argument("--reports-dir", default="dataops/storage/validation", type=Path)
    parser.add_argument("--processed-dir", default="dataops/storage/processed", type=Path)
    parser.add_argument(
        "--schema-contract",
        default="dataops/config/soc_schema_contract.json",
        type=Path,
    )
    parser.add_argument(
        "--quality-contract",
        default="dataops/config/data_quality_contract.json",
        type=Path,
    )
    parser.add_argument("--no-inspect", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    try:
        result = run_pipeline(
            source_path=args.source,
            raw_dir=args.raw_dir,
            reports_dir=args.reports_dir,
            processed_dir=args.processed_dir,
            schema_contract=args.schema_contract,
            quality_contract=args.quality_contract,
            inspect_parquet=not args.no_inspect,
        )
    except Exception as error:
        LOGGER.error("Pipeline failed: %s", error)
        raise SystemExit(1) from error

    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    if result["status"] == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
