"""Run the SOC DataOps batch pipeline and publish successful batches."""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dataops.ingestion.extract import extract_batch, sha256_file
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

    # Metainfo
    pipeline_started = time.monotonic()

    # Calculate hashes before Extract.
    source_hash = sha256_file(source)
    schema_hash = sha256_file(schema_contract_path)
    quality_hash = sha256_file(quality_contract_path)

    current_path = processed_root / "current.json"

    # Check whether the current published batch is still valid.
    if current_path.is_file():
        try:
            current = json.loads(
                current_path.read_text(encoding="utf-8")
            )

            unchanged = (
                current.get("pipeline_status") in {"passed", "warning"}
                and current.get("source_sha256") == source_hash
                and current.get("schema_contract_sha256") == schema_hash
                and current.get("quality_contract_sha256") == quality_hash
            )

            if unchanged:
                result = {
                    "batch_id": current.get("batch_id"),
                    "status": "skipped",
                    "published": False,
                    "reason": "Source data and contracts are unchanged.",
                    "finished_at_utc": datetime.now(UTC).isoformat(),
                }

                LOGGER.info(
                    "Skipping unchanged source. Current batch: %s",
                    current.get("batch_id"),
                )

                return result

        except (OSError, json.JSONDecodeError) as error:
            LOGGER.warning(
                "Cannot read current.json; continuing with a new batch: %s",
                error,
            )

    # Extract runs only when source or contracts have changed.
    extract_started = time.monotonic()

    manifest = extract_batch(
        source,
        raw_root,
        inspect_parquet=inspect_parquet,
    )

    extract_duration = time.monotonic() - extract_started

    batch_id = manifest["batch_id"]
    batch_dir = raw_root / batch_id
    batch_processed_dir = processed_root / batch_id

    report: dict[str, Any] = {
        "batch_id": batch_id,
        "started_at_utc": started_at.isoformat(),
        "source_file": str(source),
        "status": "running",
        "source_sha256": manifest["sha256"],
        "source_size_bytes": manifest["size_bytes"],
        "source_rows": manifest.get("row_count"),
        "stages": {
            "extract": {
                "status": "passed",
                "duration_seconds": round(extract_duration, 3),
                "sha256": manifest["sha256"],
                "size_bytes": manifest["size_bytes"],
                "row_count": manifest.get("row_count"),
            }
        },
    }

    try:
        schema_started = time.monotonic()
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
            "duration_seconds": round(time.monotonic() - schema_started, 3),
        }
        if schema_report["status"] != "passed":
            report["status"] = "failed"
            report["failed_stage"] = "schema_validation"
            report["message"] = "Schema validation failed; Data Quality was not started."
            return _finish_report(report, batch_processed_dir)

        quality_started = time.monotonic()
        quality_report = run_data_quality(
            source=batch_dir / "source.parquet",
            contract_path=quality_contract_path,
            output_dir=processed_root,
            batch_id=batch_id,
        )
        dq_warnings = sum(
            check.get("status") == "warning" for check in quality_report.get("checks", [])
        )

        # Проверка порога процента пройденных записей
        quality_config = json.loads(
            quality_contract_path.read_text(encoding="utf-8")
        )

        quality_gates = quality_config.get("quality_gates", {})

        max_rejected_ratio = quality_gates.get(
            "max_rejected_ratio"
        )

        source_rows = int(
            quality_report.get("source_rows", 0)
        )

        rejected_rows = int(
            quality_report.get("rejected_rows", 0)
        )

        rejected_ratio = (
            rejected_rows / source_rows
            if source_rows > 0
            else 1.0
        )

        if max_rejected_ratio is not None:

            if not 0 <= float(max_rejected_ratio) <= 1:
                raise ValueError(
                    "max_rejected_ratio must be between 0 and 1"
                )

            if rejected_ratio > float(max_rejected_ratio):

                report["stages"]["data_quality"].update({
                    "status": "failed",
                    "rejected_ratio": rejected_ratio,
                    "max_rejected_ratio": max_rejected_ratio,
                })

                report["status"] = "failed"
                report["failed_stage"] = "data_quality"
                report["message"] = (
                    "Data Quality gate failed: "
                    "rejected rows ratio exceeds configured threshold."
                )

                report["finished_at_utc"] = (
                    datetime.now(UTC).isoformat()
                )

                _finish_report(
                    report,
                    batch_processed_dir
                )

                return report

        quality_status = "warning" if dq_warnings else "passed"
        report["stages"]["data_quality"] = {
            "status": quality_status,
            "report_path": str(batch_processed_dir / "data_quality_report.json"),
            "warnings_count": dq_warnings,
            "cleaned_rows": quality_report.get("cleaned_rows"),
            "rejected_rows": quality_report.get("rejected_rows"),
            "source_rows": quality_report.get("source_rows"),
            "duration_seconds": round(time.monotonic() - quality_started, 3),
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
        report["duration_seconds"] = round(time.monotonic() - pipeline_started, 3)

        report["output_size_bytes"] = cleaned_path.stat().st_size
        _write_json_atomic(batch_processed_dir / "pipeline_report.json", report)

        # Publish last: consumers never see a batch until all stages succeed.
        _write_json_atomic(
            processed_root / "current.json",
            {
                "batch_id": batch_id,
                "cleaned_path": f"{batch_id}/cleaned.parquet",
                "published_at_utc": datetime.now(UTC).isoformat(),
                "pipeline_status": quality_status,
                "source_sha256": manifest["sha256"],
                "schema_contract_sha256": schema_hash,
                "quality_contract_sha256": quality_hash,
                "source_file": source.name,
                "source_rows": quality_report.get("source_rows"),
                "cleaned_rows": quality_report.get("cleaned_rows"),
                "rejected_rows": quality_report.get("rejected_rows"),
                "pipeline_report": f"{batch_id}/pipeline_report.json",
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
        report["duration_seconds"] = round(time.monotonic() - pipeline_started, 3)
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
