
import pandas as pd


def _format_duration(seconds: float | None) -> str:
    """Форматирует секунды в человекочитаемый вид."""
    if seconds is None or pd.isna(seconds) or seconds < 0:
        return "—"

    seconds = float(seconds)

    days = int(seconds // 86400)
    hours = int((seconds % 86400) // 3600)
    minutes = int((seconds % 3600) // 60)

    parts = []

    if days > 0:
        parts.append(f"{days} дн.")
    if hours > 0 or days > 0:
        parts.append(f"{hours} ч.")

    parts.append(f"{minutes} мин.")

    return " ".join(parts)


def _duration_to_seconds(series: pd.Series) -> pd.Series:
    """
    Преобразует длительность в секунды.

    Поддерживает:
    - timedelta64;
    - pd.Timedelta в object Series;
    - числовые значения в миллисекундах (старый формат);
    - строки с длительностью.
    """
    if pd.api.types.is_timedelta64_dtype(series):
        return series.dt.total_seconds()

    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce") / 1000

    non_null = series.dropna()

    if non_null.empty:
        return pd.Series(float("nan"), index=series.index)

    first_value = non_null.iloc[0]

    if isinstance(first_value, (pd.Timedelta,)):
        return pd.to_timedelta(series, errors="coerce").dt.total_seconds()

    numeric = pd.to_numeric(series, errors="coerce")

    if numeric.notna().any():
        return numeric / 1000

    return pd.to_timedelta(
        series,
        errors="coerce",
    ).dt.total_seconds()


def _get_duration_stats(
        df: pd.DataFrame,
        column: str,
) -> tuple[float | None, float | None]:
    """Возвращает среднее и медианное время в секундах."""
    if column not in df.columns:
        return None, None

    seconds = _duration_to_seconds(df[column])

    # Отрицательные длительности не учитываем.
    seconds = seconds[seconds >= 0]

    if seconds.empty:
        return None, None

    return seconds.mean(), seconds.median()


def calculate_metrics(df: pd.DataFrame) -> dict:
    if df.empty:
        return {
            "total": 0,
            "open": 0,
            "critical": 0,
            "confirmed": 0,
            "sla_violation_rate": 0.0,
            "avg_take_time": "—",
            "median_take_time": "—",
            "avg_resolve_time": "—",
            "median_resolve_time": "—",
        }

    status = df["status"].fillna("").astype(str)
    criticality = df["criticality"].fillna("").astype(str)
    verdict = df["verdict"].fillna("").astype(str)

    # SLA
    sla_col = "SLA просрочен (взятие в работу)"

    if sla_col in df.columns:
        sla_values = (
            df[sla_col]
            .astype("string")
            .str.strip()
            .str.casefold()
        )

        known_sla = sla_values[sla_values.isin({"true", "false", "1", "0", "да", "нет"})]

        sla_violated = known_sla.isin({"true", "1", "да"})

        sla_rate = (
            sla_violated.sum() / len(known_sla) * 100
            if not known_sla.empty
            else 0.0
        )
    else:
        sla_rate = 0.0

    # Время взятия в работу
    avg_take, median_take = _get_duration_stats(
        df,
        "Период взятия в работу",
    )

    # Время решения
    avg_resolve, median_resolve = _get_duration_stats(
        df,
        "Время решения",
    )

    return {
        "total": len(df),
        "open": status.str.contains(
            r"Новый|В работе|Ожидание",
            regex=True,
            na=False,
        ).sum(),
        "critical": (criticality == "Критическая").sum(),
        "confirmed": (verdict == "Подтвержденный инцидент").sum(),
        "sla_violation_rate": round(float(sla_rate), 1),
        "avg_take_time": _format_duration(avg_take),
        "median_take_time": _format_duration(median_take),
        "avg_resolve_time": _format_duration(avg_resolve),
        "median_resolve_time": _format_duration(median_resolve),
    }
