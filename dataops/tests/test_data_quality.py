import pandas as pd

from dataops.quality.data_quality import (
    _apply_aliases,
    _feature_stats,
    _normalize_text_columns,
    _normalize_types,
)


def test_normalize_blank_text_to_na():
    frame = pd.DataFrame({"name": [" Alice ", "", "  ", None]})
    result = _normalize_text_columns(frame)
    assert result.loc[0, "name"] == "Alice"
    assert result["name"].isna().sum() == 3


def test_apply_date_alias_only_when_canonical_absent():
    frame = pd.DataFrame({"Дата закрытия (факт) / Дата закрытия": ["2025-01-01"]})
    result, applied = _apply_aliases(
        frame, {"Дата закрытия (факт)": ["Дата закрытия (факт) / Дата закрытия"]}
    )
    assert "Дата закрытия (факт)" in result
    assert applied == {"Дата закрытия (факт) / Дата закрытия": "Дата закрытия (факт)"}


def test_normalize_types_counts_unparseable_values():
    frame = pd.DataFrame(
        {"Создан": ["2025-01-01", "not-a-date"], "Количество инцидентов": ["3", "x"]}
    )
    contract = {
        "date_columns": ["Создан"],
        "numeric_columns": ["Количество инцидентов"],
        "boolean_columns": [],
    }
    result, failures, epoch_values, sentinel_replacements = _normalize_types(frame, contract)
    assert str(result["Создан"].dtype).startswith("datetime64")
    assert failures["Создан"] == 1
    assert failures["Количество инцидентов"] == 1
    assert epoch_values == {}
    assert sentinel_replacements == {}


def test_feature_stats_reports_missing_and_categories():
    frame = pd.DataFrame({"Критичность": ["Высокая", "Высокая", None]})
    result = _feature_stats(frame, 5)[0]
    assert result["missing_count"] == 1
    assert result["unique_count"] == 1
    assert result["top_values"][0] == {"value": "Высокая", "count": 2}


def test_duration_milliseconds_become_timedelta_and_epoch_outliers_are_split():
    frame = pd.DataFrame({"Время решения": [128556.7569, 1755076862977.0, -1000.0]})
    contract = {
        "date_columns": [],
        "numeric_columns": [],
        "duration_columns": {
            "Время решения": {"unit": "ms", "epoch_timestamp_threshold": 100000000000}
        },
        "boolean_columns": [],
    }
    result, failures, epoch_values, sentinel_replacements = _normalize_types(frame, contract)
    assert str(result["Время решения"].dtype).startswith("timedelta64")
    assert result.loc[0, "Время решения"] == pd.Timedelta(milliseconds=128556.7569)
    assert pd.isna(result.loc[1, "Время решения"])
    assert result.loc[1, "Время решения__epoch_datetime"] == pd.Timestamp(
        "2025-08-13 09:21:02.977", tz="UTC"
    )
    assert result.loc[2, "Время решения"] == pd.Timedelta(milliseconds=-1000)
    assert epoch_values["Время решения"] == 1
    assert sentinel_replacements == {}


def test_mixed_epoch_seconds_and_milliseconds_become_utc_datetime():
    frame = pd.DataFrame({"задержка перед автоназначением": [1719327540.0, 1725616274506.0]})
    contract = {
        "date_columns": [],
        "numeric_columns": [],
        "duration_columns": {},
        "epoch_datetime_columns": {
            "задержка перед автоназначением": {"unit": "auto_seconds_or_milliseconds"}
        },
        "boolean_columns": [],
    }
    result, failures, epoch_values, sentinel_replacements = _normalize_types(frame, contract)
    assert str(result["задержка перед автоназначением"].dtype).startswith("datetime64")
    assert result.loc[0, "задержка перед автоназначением"] == pd.Timestamp(
        1719327540, unit="s", tz="UTC"
    )
    assert result.loc[1, "задержка перед автоназначением"] == pd.Timestamp(
        1725616274506, unit="ms", tz="UTC"
    )


def test_epoch_sentinel_date_is_set_to_missing_and_counted():
    frame = pd.DataFrame({"Время Решения": ["1970-01-01T00:00:00Z", "2025-01-02T00:00:00Z"]})
    contract = {
        "date_columns": ["Время Решения"],
        "date_sentinel_values": {"Время Решения": ["1970-01-01T00:00:00+00:00"]},
        "numeric_columns": [],
        "duration_columns": {},
        "boolean_columns": [],
    }
    result, failures, epoch_values, sentinel_replacements = _normalize_types(frame, contract)
    assert pd.isna(result.loc[0, "Время Решения"])
    assert result.loc[1, "Время Решения"] == pd.Timestamp("2025-01-02", tz="UTC")
    assert sentinel_replacements == {"Время Решения": 1}
