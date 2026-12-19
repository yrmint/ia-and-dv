from dataops.validation.schema_validation import (
    validate_schema_fields,
)


def test_schema_passes_when_required_columns_and_types_match():
    fields = [
        {"name": "EntityId", "type": "string"},
        {"name": "Создан", "type": "timestamp"},
        {"name": "Вердикт", "type": "string"},
    ]
    contract = {
        "required_columns": ["EntityId", "Создан", "Вердикт"],
        "expected_types": {
            "EntityId": ["string", "integer"],
            "Создан": "timestamp",
            "Вердикт": "string",
        },
        "optional_columns": [],
        "fail_on_extra_columns": False,
    }

    result = validate_schema_fields(fields, contract)

    assert result["status"] == "passed"
    assert result["errors"] == []


def test_missing_required_column_fails():
    fields = [{"name": "EntityId", "type": "string"}]
    contract = {
        "required_columns": ["EntityId", "Создан"],
        "expected_types": {},
    }

    result = validate_schema_fields(fields, contract)

    assert result["status"] == "failed"
    assert result["missing_required_columns"] == ["Создан"]
    assert result["errors"][0]["code"] == "MISSING_REQUIRED_COLUMN"


def test_type_mismatch_fails():
    fields = [{"name": "Создан", "type": "string"}]
    contract = {
        "required_columns": ["Создан"],
        "expected_types": {"Создан": "timestamp"},
    }

    result = validate_schema_fields(fields, contract)

    assert result["status"] == "failed"
    assert any(error["code"] == "TYPE_MISMATCH" for error in result["errors"])


def test_extra_columns_warn_by_default():
    fields = [
        {"name": "EntityId", "type": "string"},
        {"name": "new_field", "type": "integer"},
    ]
    contract = {
        "required_columns": ["EntityId"],
        "expected_types": {"EntityId": "string"},
        "optional_columns": [],
        "fail_on_extra_columns": False,
    }

    result = validate_schema_fields(fields, contract)

    assert result["status"] == "passed"
    assert result["unexpected_columns"] == ["new_field"]
    assert len(result["warnings"]) == 1


def test_duplicate_column_names_fail():
    fields = [
        {"name": "EntityId", "type": "string"},
        {"name": "EntityId", "type": "string"},
    ]
    contract = {"required_columns": ["EntityId"], "expected_types": {}}

    result = validate_schema_fields(fields, contract)

    assert result["status"] == "failed"
    assert any(error["code"] == "DUPLICATE_COLUMN" for error in result["errors"])
