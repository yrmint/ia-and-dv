"""Immutable extraction of Parquet batches into the DataOps raw layer.

The Extract stage copies source files byte-for-byte. It does not transform data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger("dataops.extract")
PARQUET_MAGIC = b"PAR1"
CHUNK_SIZE = 1024 * 1024


def sha256_file(path: Path) -> str:
    """Return SHA-256 hex digest without loading the whole file into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def is_parquet_file(path: Path) -> bool:
    """Check the Parquet file's leading and trailing magic bytes."""
    if not path.is_file() or path.stat().st_size < 8:
        return False

    with path.open("rb") as file:
        header = file.read(4)
        file.seek(-4, 2)
        footer = file.read(4)

    return header == PARQUET_MAGIC and footer == PARQUET_MAGIC


def get_parquet_metadata(path: Path) -> dict[str, Any]:
    """Read optional Parquet schema/row-count metadata when PyArrow is installed.

    Extraction itself does not require PyArrow. If it is unavailable, these
    fields remain null and can be populated in a later validation stage.
    """
    try:
        import pyarrow.parquet as pq
    except ImportError:
        return {"row_count": None, "schema": None}

    parquet_file = pq.ParquetFile(path)
    schema = [
        {"name": field.name, "type": str(field.type), "nullable": field.nullable}
        for field in parquet_file.schema_arrow
    ]
    return {
        "row_count": parquet_file.metadata.num_rows,
        "schema": schema,
    }


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Write JSON through a temporary file and atomically replace destination."""
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def _append_registry(registry_path: Path, manifest: dict[str, Any]) -> None:
    """Append one compact record to the batch registry."""
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "batch_id": manifest["batch_id"],
        "extracted_at": manifest["extracted_at"],
        "source_filename": manifest["source_filename"],
        "stored_path": manifest["stored_path"],
        "size_bytes": manifest["size_bytes"],
        "sha256": manifest["sha256"],
        "status": manifest["status"],
    }
    with registry_path.open("a", encoding="utf-8") as registry:
        registry.write(json.dumps(record, ensure_ascii=False) + "\n")


def extract_batch(
    source_path: str | Path,
    raw_dir: str | Path,
    *,
    inspect_parquet: bool = True,
) -> dict[str, Any]:
    """Copy one Parquet source file into raw storage and register its batch.

    Args:
        source_path: Path to the original Parquet file.
        raw_dir: Root directory of the raw layer, e.g. dataops/storage/raw.
        inspect_parquet: If True, read schema/row count when PyArrow is available.

    Returns:
        The batch manifest as a dictionary.

    Raises:
        FileNotFoundError: Source file does not exist.
        ValueError: Source is not a Parquet file or is empty.
        OSError: File copy or metadata persistence failed.
    """
    source = Path(source_path).expanduser().resolve()
    destination_root = Path(raw_dir).expanduser().resolve()

    if not source.exists():
        raise FileNotFoundError(f"Source file does not exist: {source}")
    if not source.is_file():
        raise ValueError(f"Source path is not a file: {source}")
    if source.stat().st_size == 0:
        raise ValueError(f"Source file is empty: {source}")
    if not is_parquet_file(source):
        raise ValueError(
            f"File does not have valid Parquet magic bytes (PAR1): {source}"
        )

    extracted_at = datetime.now(UTC).isoformat(timespec="seconds")
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    batch_id = f"{timestamp}_{uuid.uuid4().hex[:8]}"

    batch_dir = destination_root / batch_id
    batch_dir.mkdir(parents=True, exist_ok=False)

    stored_file = batch_dir / "source.parquet"
    temporary_file = batch_dir / "source.parquet.tmp"

    try:
        shutil.copy2(source, temporary_file)
        temporary_file.replace(stored_file)

        source_hash = sha256_file(source)
        stored_hash = sha256_file(stored_file)
        if source_hash != stored_hash:
            raise OSError("SHA-256 mismatch after copying source file")

        parquet_metadata = (
            get_parquet_metadata(stored_file)
            if inspect_parquet
            else {"row_count": None, "schema": None}
        )

        manifest: dict[str, Any] = {
            "batch_id": batch_id,
            "extracted_at": extracted_at,
            "status": "extracted",
            "source_filename": source.name,
            "source_path": str(source),
            "stored_path": str(stored_file),
            "format": "parquet",
            "size_bytes": stored_file.stat().st_size,
            "sha256": stored_hash,
            "row_count": parquet_metadata["row_count"],
            "schema": parquet_metadata["schema"],
        }

        manifest_path = batch_dir / "manifest.json"
        _write_json_atomic(manifest_path, manifest)
        _append_registry(destination_root / "batches.jsonl", manifest)

        LOGGER.info(
            "Extracted batch %s: %s bytes, sha256=%s",
            batch_id,
            manifest["size_bytes"],
            manifest["sha256"],
        )
        return manifest

    except Exception:
        # Do not leave a partially extracted batch that could be mistaken
        # for a successfully registered batch.
        shutil.rmtree(batch_dir, ignore_errors=True)
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Copy a Parquet file into the DataOps raw layer."
    )
    parser.add_argument(
        "--source",
        required=True,
        help="Path to the source Parquet file.",
    )
    parser.add_argument(
        "--raw-dir",
        default="dataops/storage/raw",
        help="Raw storage directory (default: dataops/storage/raw).",
    )
    parser.add_argument(
        "--no-inspect",
        action="store_true",
        help="Skip optional schema/row-count inspection.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable informational logging.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    try:
        manifest = extract_batch(
            args.source,
            args.raw_dir,
            inspect_parquet=not args.no_inspect,
        )
    except (FileNotFoundError, ValueError, OSError) as error:
        LOGGER.error("%s", error)
        raise SystemExit(1) from error

    print("Extraction completed successfully.")
    print(f"Batch ID:   {manifest['batch_id']}")
    print(f"Stored at:  {manifest['stored_path']}")
    print(f"Size:       {manifest['size_bytes']} bytes")
    print(f"SHA-256:    {manifest['sha256']}")
    print(f"Rows:       {manifest['row_count'] if manifest['row_count'] is not None else 'not inspected'}")
    print(f"Manifest:   {Path(args.raw_dir).resolve() / manifest['batch_id'] / 'manifest.json'}")


if __name__ == "__main__":
    main()
