import json
from pathlib import Path

import pytest

from dataops import pipeline


def _create_pipeline_inputs(tmp_path):
    source_path = tmp_path / "source.parquet"
    source_path.write_bytes(b"fake parquet content")

    schema_contract = tmp_path / "schema.json"
    schema_contract.write_text("{}", encoding="utf-8")

    quality_contract = tmp_path / "quality.json"
    quality_contract.write_text("{}", encoding="utf-8")

    return source_path, schema_contract, quality_contract


def test_pipeline_does_not_publish_when_schema_fails(tmp_path, monkeypatch):
    raw_dir = tmp_path / "raw"
    batch_id = "batch-001"
    batch_dir = raw_dir / batch_id
    batch_dir.mkdir(parents=True)
    (batch_dir / "manifest.json").write_text(json.dumps({"batch_id": batch_id}))

    source_path, schema_contract, quality_contract = _create_pipeline_inputs(tmp_path)

    def fake_extract(*args, **kwargs):
        return {
            "batch_id": batch_id,
            "sha256": pipeline.sha256_file(source_path),
            "size_bytes": source_path.stat().st_size,
            "row_count": None,
        }

    monkeypatch.setattr(
        pipeline,
        "extract_batch",
        fake_extract,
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
        source_path,
        raw_dir=raw_dir,
        reports_dir=tmp_path / "validation",
        processed_dir=tmp_path / "processed",
        schema_contract=schema_contract,
        quality_contract=quality_contract,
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
    source_path, schema_contract, quality_contract = _create_pipeline_inputs(tmp_path)

    def fake_extract(*args, **kwargs):
        return {
            "batch_id": batch_id,
            "sha256": pipeline.sha256_file(source_path),
            "size_bytes": source_path.stat().st_size,
            "row_count": None,
        }

    monkeypatch.setattr(
        pipeline,
        "extract_batch",
        fake_extract,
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
        return {
            "checks": [{"status": "warning"}],
            "source_rows": 11,
            "cleaned_rows": 10,
            "rejected_rows": 1,
        }

    monkeypatch.setattr(pipeline, "run_data_quality", fake_quality)

    result = pipeline.run_pipeline(
        source_path,
        raw_dir=raw_dir,
        reports_dir=tmp_path / "validation",
        processed_dir=processed_dir,
        schema_contract=schema_contract,
        quality_contract=quality_contract,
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

    source_path, schema_contract, quality_contract = _create_pipeline_inputs(tmp_path)

    def fake_extract(*args, **kwargs):
        return {
            "batch_id": batch_id,
            "sha256": pipeline.sha256_file(source_path),
            "size_bytes": source_path.stat().st_size,
            "row_count": None,
        }

    monkeypatch.setattr(
        pipeline,
        "extract_batch",
        fake_extract,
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

    source_path, schema_contract, quality_contract = _create_pipeline_inputs(tmp_path)

    with pytest.raises(RuntimeError, match="DQ failure"):
        pipeline.run_pipeline(
            source_path,
            raw_dir=raw_dir,
            reports_dir=tmp_path / "validation",
            processed_dir=processed_dir,
            schema_contract=schema_contract,
            quality_contract=quality_contract,
        )

    assert json.loads((processed_dir / "current.json").read_text()) == previous


def test_pipeline_skips_unchanged_source(tmp_path, monkeypatch):
    # Подготавливаем входные файлы
    source_path = tmp_path / "source.parquet"
    source_path.write_bytes(b"fake parquet content")

    schema_contract = tmp_path / "schema.json"
    schema_contract.write_text("{}", encoding="utf-8")

    quality_contract = tmp_path / "quality.json"
    quality_contract.write_text("{}", encoding="utf-8")

    raw_dir = tmp_path / "raw"
    reports_dir = tmp_path / "validation"
    processed_dir = tmp_path / "processed"

    # Счётчик вызовов Extract
    extracted_batches = []

    def fake_extract(source, output_dir, inspect_parquet=True):
        batch_id = f"batch-{len(extracted_batches) + 1:03d}"
        extracted_batches.append(batch_id)

        batch_dir = Path(output_dir) / batch_id
        batch_dir.mkdir(parents=True)

        manifest = {
            "batch_id": batch_id,
            "sha256": pipeline.sha256_file(source),
            "size_bytes": Path(source).stat().st_size,
            "row_count": 10,
        }

        (batch_dir / "manifest.json").write_text(
            json.dumps(manifest),
            encoding="utf-8",
        )

        return manifest

    monkeypatch.setattr(
        pipeline,
        "extract_batch",
        fake_extract,
    )

    # Schema Validation успешно проходит
    monkeypatch.setattr(
        pipeline,
        "validate_batch",
        lambda **kwargs: {
            "status": "passed",
            "errors": [],
            "warnings": [],
        },
    )

    # Data Quality создаёт очищенный файл
    def fake_quality(source, contract_path, output_dir, batch_id):
        batch_processed_dir = Path(output_dir) / batch_id
        batch_processed_dir.mkdir(parents=True)
        (batch_processed_dir / "cleaned.parquet").write_bytes(b"cleaned test data")

        return {
            "checks": [],
            "source_rows": 10,
            "cleaned_rows": 10,
            "rejected_rows": 0,
        }

    monkeypatch.setattr(
        pipeline,
        "run_data_quality",
        fake_quality,
    )

    # Первый запуск: создаётся и публикуется batch
    first_result = pipeline.run_pipeline(
        source_path,
        raw_dir=raw_dir,
        reports_dir=reports_dir,
        processed_dir=processed_dir,
        schema_contract=schema_contract,
        quality_contract=quality_contract,
    )

    assert first_result["published"] is True
    assert first_result["status"] != "failed"

    # Сохраняем исходное состояние current.json
    current_path = processed_dir / "current.json"

    assert current_path.is_file()

    current_before = current_path.read_bytes()
    current_data = json.loads(current_before)

    # Проверяем, что хеши сохранены в указателе опубликованной версии
    assert current_data["source_sha256"] == pipeline.sha256_file(source_path)
    assert current_data["schema_contract_sha256"] == pipeline.sha256_file(schema_contract)
    assert current_data["quality_contract_sha256"] == pipeline.sha256_file(quality_contract)

    batches_before = sorted(path.name for path in raw_dir.iterdir() if path.is_dir())

    assert batches_before == ["batch-001"]

    # Второй запуск с теми же данными и контрактами
    result = pipeline.run_pipeline(
        source_path,
        raw_dir=raw_dir,
        reports_dir=reports_dir,
        processed_dir=processed_dir,
        schema_contract=schema_contract,
        quality_contract=quality_contract,
    )

    # Pipeline должен пропустить обработку
    assert result["status"] == "skipped"
    assert result["published"] is False

    # Extract не должен запускаться повторно
    assert extracted_batches == ["batch-001"]

    # Новая batch-директория не появилась
    batches_after = sorted(path.name for path in raw_dir.iterdir() if path.is_dir())

    assert batches_after == batches_before

    # current.json остался полностью неизменным
    assert current_path.read_bytes() == current_before


def test_pipeline_reprocesses_changed_source(
    tmp_path,
    monkeypatch,
):
    source_path, schema_contract, quality_contract = _create_pipeline_inputs(tmp_path)

    raw_dir = tmp_path / "raw"
    processed_dir = tmp_path / "processed"
    reports_dir = tmp_path / "validation"

    extracted_batches = []

    def fake_extract(source, output_dir, inspect_parquet=True):
        batch_id = f"batch-{len(extracted_batches) + 1:03d}"
        extracted_batches.append(batch_id)

        batch_dir = Path(output_dir) / batch_id
        batch_dir.mkdir(parents=True)

        manifest = {
            "batch_id": batch_id,
            "sha256": pipeline.sha256_file(source),
            "size_bytes": Path(source).stat().st_size,
            "row_count": 10,
        }

        (batch_dir / "manifest.json").write_text(
            json.dumps(manifest),
            encoding="utf-8",
        )

        return manifest

    monkeypatch.setattr(
        pipeline,
        "extract_batch",
        fake_extract,
    )

    monkeypatch.setattr(
        pipeline,
        "validate_batch",
        lambda **kwargs: {
            "status": "passed",
            "errors": [],
            "warnings": [],
        },
    )

    def fake_quality(source, contract_path, output_dir, batch_id):
        target = Path(output_dir) / batch_id
        target.mkdir(parents=True)

        (target / "cleaned.parquet").write_bytes(b"cleaned data")

        return {
            "checks": [],
            "source_rows": 10,
            "cleaned_rows": 10,
            "rejected_rows": 0,
        }

    monkeypatch.setattr(
        pipeline,
        "run_data_quality",
        fake_quality,
    )

    first = pipeline.run_pipeline(
        source_path,
        raw_dir=raw_dir,
        reports_dir=reports_dir,
        processed_dir=processed_dir,
        schema_contract=schema_contract,
        quality_contract=quality_contract,
    )

    assert first["published"] is True

    # Изменяем исходный файл.
    source_path.write_bytes(b"updated fake parquet content")

    second = pipeline.run_pipeline(
        source_path,
        raw_dir=raw_dir,
        reports_dir=reports_dir,
        processed_dir=processed_dir,
        schema_contract=schema_contract,
        quality_contract=quality_contract,
    )

    assert second["published"] is True
    assert second["status"] != "skipped"

    assert extracted_batches == ["batch-001", "batch-002"]
    assert second["batch_id"] == "batch-002"


def test_pipeline_does_not_publish_when_quality_gate_fails(
    tmp_path,
    monkeypatch,
):
    raw_dir = tmp_path / "raw"
    batch_id = "batch-quality-failed"

    batch_dir = raw_dir / batch_id
    batch_dir.mkdir(parents=True)

    (batch_dir / "manifest.json").write_text(
        json.dumps({"batch_id": batch_id}),
        encoding="utf-8",
    )

    processed_dir = tmp_path / "processed"
    processed_dir.mkdir()

    previous = {
        "batch_id": "old-batch",
        "cleaned_path": "old-batch/cleaned.parquet",
    }

    current_path = processed_dir / "current.json"
    current_path.write_text(
        json.dumps(previous),
        encoding="utf-8",
    )

    source_path, schema_contract, quality_contract = _create_pipeline_inputs(tmp_path)

    quality_contract.write_text(
        json.dumps(
            {
                "quality_gates": {
                    "max_rejected_ratio": 0.10,
                },
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        pipeline,
        "extract_batch",
        lambda *args, **kwargs: {
            "batch_id": batch_id,
            "sha256": pipeline.sha256_file(source_path),
            "size_bytes": source_path.stat().st_size,
            "row_count": 100,
        },
    )

    monkeypatch.setattr(
        pipeline,
        "validate_batch",
        lambda **kwargs: {
            "status": "passed",
            "errors": [],
            "warnings": [],
        },
    )

    def fake_quality(source, contract_path, output_dir, batch_id):
        target = Path(output_dir) / batch_id
        target.mkdir(parents=True)

        (target / "cleaned.parquet").write_bytes(b"cleaned data")

        return {
            "checks": [],
            "source_rows": 100,
            "cleaned_rows": 85,
            "rejected_rows": 15,
        }

    monkeypatch.setattr(
        pipeline,
        "run_data_quality",
        fake_quality,
    )

    result = pipeline.run_pipeline(
        source_path,
        raw_dir=raw_dir,
        reports_dir=tmp_path / "validation",
        processed_dir=processed_dir,
        schema_contract=schema_contract,
        quality_contract=quality_contract,
    )

    assert result["status"] == "failed"
    assert result["published"] is False
    assert result["failed_stage"] == "data_quality"

    assert result["stages"]["data_quality"]["status"] == "failed"
    assert result["stages"]["data_quality"]["rejected_ratio"] == 0.15

    # Старый указатель публикации не должен измениться.
    assert json.loads(current_path.read_text()) == previous

    # Отчёт о неудачном batch должен сохраниться.
    assert (processed_dir / batch_id / "pipeline_report.json").is_file()
