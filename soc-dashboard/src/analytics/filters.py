
import pandas as pd


def _to_utc_timestamp(value) -> pd.Timestamp:
    """Преобразует значение даты в Timestamp с временной зоной UTC."""
    timestamp = pd.Timestamp(value)

    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")

    return timestamp.tz_convert("UTC")


def apply_filters(
        df: pd.DataFrame,
        date_from,
        date_to,
        verdicts: list[str] | None = None,
        criticalities: list[str] | None = None,
) -> pd.DataFrame:
    result = df.copy()

    # Все даты приводим к UTC.
    registered_at = pd.to_datetime(
        result["registered_at"],
        errors="coerce",
        utc=True,
    )

    if date_from:
        start = _to_utc_timestamp(date_from)
        mask = registered_at >= start
        result = result.loc[mask]

    if date_to:
        end = _to_utc_timestamp(date_to) + pd.Timedelta(days=1)
        mask = registered_at.loc[result.index] < end
        result = result.loc[mask]

    if verdicts:
        result = result[result["verdict"].isin(verdicts)]

    if criticalities:
        result = result[result["criticality"].isin(criticalities)]

    return result
