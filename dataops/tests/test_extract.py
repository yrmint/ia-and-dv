import json
from pathlib import Path

import pytest

from dataops.ingestion.extract import extract_batch, is_parquet_file, sha256_file


def test_extract_copies_source_and_registers_batch(tmp_path: Path):
    # Minimal byte-level fixture with Parquet magic markers.
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1" + b"test payload" + b"PAR1")
    raw_dir = tmp_path / "raw"

    manifest = extract_batch(source, raw_dir, inspect_parquet=False)

    stored = Path(manifest["stored_path"])
    assert stored.exists()
    assert stored.read_bytes() == source.read_bytes()
    assert manifest["sha256"] == sha256_file(source)
    assert manifest["status"] == "extracted"

    saved_manifest = json.loads(
        (stored.parent / "manifest.json").read_text(encoding="utf-8")
    )
    assert saved_manifest["batch_id"] == manifest["batch_id"]

    registry_lines = (raw_dir / "batches.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(registry_lines) == 1
    assert json.loads(registry_lines[0])["batch_id"] == manifest["batch_id"]


def test_repeated_extraction_creates_separate_batches(tmp_path: Path):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1" + b"payload" + b"PAR1")
    raw_dir = tmp_path / "raw"

    first = extract_batch(source, raw_dir, inspect_parquet=False)
    second = extract_batch(source, raw_dir, inspect_parquet=False)

    assert first["batch_id"] != second["batch_id"]
    assert len(list(raw_dir.glob("*/manifest.json"))) == 2


def test_rejects_non_parquet_file(tmp_path: Path):
    source = tmp_path / "not_parquet.txt"
    source.write_text("not parquet", encoding="utf-8")

    with pytest.raises(ValueError, match="Parquet"):
        extract_batch(source, tmp_path / "raw")


def test_parquet_magic_check(tmp_path: Path):
    source = tmp_path / "sample.parquet"
    source.write_bytes(b"PAR1" + b"content" + b"PAR1")
    assert is_parquet_file(source)
