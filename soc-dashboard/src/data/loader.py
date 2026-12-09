
from pathlib import Path

import pandas as pd

from config import DATA_PATH


def format_work_period(value: object) -> str | None:
    """Formats a normalized duration as days, hours and minutes."""
    if pd.isna(value):
        return None

    if not isinstance(value, pd.Timedelta):
        # Backward compatibility with datasets containing milliseconds.
        value = pd.to_timedelta(value, unit="ms")

    total_minutes = int(value.total_seconds() // 60)
    sign = "-" if total_minutes < 0 else ""
    total_minutes = abs(total_minutes)

    days, remainder = divmod(total_minutes, 24 * 60)
    hours, minutes = divmod(remainder, 60)

    return f"{sign}{days} дн. {hours} ч. {minutes} мин."


def load_data(path: str | Path = DATA_PATH) -> pd.DataFrame:
    """Loads and prepares a Data Quality dataset for the SOC dashboard."""
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"Файл с данными не найден: {path}")

    df = pd.read_parquet(path)

    required_columns = ["EntityId", "Создан"]
    missing_columns = [col for col in required_columns if col not in df.columns]

    if missing_columns:
        raise ValueError(
            f"В датасете отсутствуют обязательные колонки: {missing_columns}"
        )

    # Normalize incident type for dashboard display.
    if "Тип инцидента" in df.columns:
        df["Тип инцидента"] = df["Тип инцидента"].str.replace(
            "~~||~~", " / ", regex=False
        )

    # Format work period.
    if "Период взятия в работу" in df.columns:
        df["work_period"] = df["Период взятия в работу"].apply(
            format_work_period
        )
    else:
        df["work_period"] = None

    # Normalize incident count.
    if "Количество инцидентов" in df.columns:
        df["Количество инцидентов"] = (
            pd.to_numeric(df["Количество инцидентов"], errors="coerce")
            .fillna(0)
            .astype(int)
        )
    else:
        df["Количество инцидентов"] = 0

    # Map source columns to dashboard column names.
    column_mapping = {
        "ID": "EntityId",
        "registered_at": "Создан",
        "verdict": "Вердикт",
        "criticality": "Критичность",
        "status": "Фаза реагирования",
        "source": "Источник инцидента",
        "asset": "Hostname Цели",
        "description": "Описание инцидента",
        "analyst": "Ответственный",
    }

    for new_column, source_column in column_mapping.items():
        if source_column in df.columns:
            df[new_column] = df[source_column]
        else:
            df[new_column] = pd.NA

    # Use alert as a fallback for missing descriptions.
    if "Алерт" in df.columns:
        df["description"] = df["description"].fillna(df["Алерт"])

    # Format creation date for display.
    df["Создан"] = (
        pd.to_datetime(df["Создан"], utc=True, errors="coerce")
        .dt.strftime("%d.%m.%Y %H:%M:%S")
    )

    # Fill missing values in dashboard text fields.
    text_columns = [
        "verdict",
        "criticality",
        "status",
        "source",
        "asset",
        "description",
        "analyst",
    ]

    for column in text_columns:
        df[column] = df[column].fillna("Не указано").astype(str)

    return df
