import json
from pathlib import Path

import pytest

from dataops import pipeline


def test_pipeline_does_not_publish_when_schema_fails(tmp_path, monkeypatch):
    raw_dir = tmp_path / "raw"
    batch_id = "batch-001"
    batch_dir = raw_dir / batch_id
    batch_dir.mkdir(parents=True)
    (batch_dir / "manifest.json").write_text(json.dumps({"batch_id": batch_id}))

    monkeypatch.setattr(
        pipeline,
        "extract_batch",
        lambda *args, **kwargs: {"batch_id": batch_id},
    )
    monkeypatch.setattr(
        pipeline,
        "validate_batch",
        lambda **kwargs: {
            "status": "failed",
            "errors": [{"code": "MISSING_REQUIRED_COLUMN"}],
            "warnings": [],
        },
    )
    monkeypatch.setattr(
        pipeline,
        "run_data_quality",
        lambda **kwargs: pytest.fail("Data Quality must not run after schema failure"),
    )

    result = pipeline.run_pipeline(
        tmp_path / "source.parquet",
        raw_dir=raw_dir,
        reports_dir=tmp_path / "validation",
        processed_dir=tmp_path / "processed",
        schema_contract=tmp_path / "schema.json",
        quality_contract=tmp_path / "quality.json",
    )

    assert result["status"] == "failed"
    assert result["published"] is False
    assert not (tmp_path / "processed" / "current.json").exists()
    assert (tmp_path / "processed" / batch_id / "pipeline_report.json").is_file()


def test_pipeline_publishes_only_after_quality_output_exists(tmp_path, monkeypatch):
    raw_dir = tmp_path / "raw"
    batch_id = "batch-002"
    batch_dir = raw_dir / batch_id
    batch_dir.mkdir(parents=True)
    (batch_dir / "manifest.json").write_text(json.dumps({"batch_id": batch_id}))
    processed_dir = tmp_path / "processed"

    monkeypatch.setattr(
        pipeline,
        "extract_batch",
        lambda *args, **kwargs: {"batch_id": batch_id},
    )
    monkeypatch.setattr(
        pipeline,
        "validate_batch",
        lambda **kwargs: {"status": "passed", "errors": [], "warnings": []},
    )

    def fake_quality(source, contract_path, output_dir, batch_id):
        target = Path(output_dir) / batch_id
        target.mkdir(parents=True)
        (target / "cleaned.parquet").write_bytes(b"test")
        return {"checks": [{"status": "warning"}], "cleaned_rows": 10, "rejected_rows": 1}

    monkeypatch.setattr(pipeline, "run_data_quality", fake_quality)

    result = pipeline.run_pipeline(
        tmp_path / "source.parquet",
        raw_dir=raw_dir,
        reports_dir=tmp_path / "validation",
        processed_dir=processed_dir,
        schema_contract=tmp_path / "schema.json",
        quality_contract=tmp_path / "quality.json",
    )

    pointer = json.loads((processed_dir / "current.json").read_text())
    assert result["status"] == "warning"
    assert result["published"] is True
    assert pointer["batch_id"] == batch_id
    assert pointer["cleaned_path"] == f"{batch_id}/cleaned.parquet"


def test_pipeline_keeps_previous_pointer_when_quality_raises(tmp_path, monkeypatch):
    raw_dir = tmp_path / "raw"
    batch_id = "batch-003"
    batch_dir = raw_dir / batch_id
    batch_dir.mkdir(parents=True)
    (batch_dir / "manifest.json").write_text(json.dumps({"batch_id": batch_id}))
    processed_dir = tmp_path / "processed"
    processed_dir.mkdir()
    previous = {"batch_id": "old-batch", "cleaned_path": "old-batch/cleaned.parquet"}
    (processed_dir / "current.json").write_text(json.dumps(previous))

    monkeypatch.setattr(
        pipeline,
        "extract_batch",
        lambda *args, **kwargs: {"batch_id": batch_id},
    )
    monkeypatch.setattr(
        pipeline,
        "validate_batch",
        lambda **kwargs: {"status": "passed", "errors": [], "warnings": []},
    )
    monkeypatch.setattr(
        pipeline,
        "run_data_quality",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("DQ failure")),
    )

    with pytest.raises(RuntimeError, match="DQ failure"):
        pipeline.run_pipeline(
            tmp_path / "source.parquet",
            raw_dir=raw_dir,
            reports_dir=tmp_path / "validation",
            processed_dir=processed_dir,
            schema_contract=tmp_path / "schema.json",
            quality_contract=tmp_path / "quality.json",
        )

    assert json.loads((processed_dir / "current.json").read_text()) == previous
