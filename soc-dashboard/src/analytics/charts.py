import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from src.ui.plot_styles import get_plot_colors


def incidents_over_time(df: pd.DataFrame, days: int = 7):
    if df.empty:
        return px.bar(title="Нет данных")

    if days not in (7, 30):
        raise ValueError("days must be either 7 or 30")

    data = df.copy()
    data["registered_at"] = pd.to_datetime(
        data["registered_at"],
        errors="coerce",
    )
    data = data.dropna(subset=["registered_at"])

    if data.empty:
        return px.bar(title="Нет данных")

    data["registered_at"] = data["registered_at"].dt.normalize()

    start_date = data["registered_at"].min()
    end_date = data["registered_at"].max()

    data["period_start"] = start_date + (
        (data["registered_at"] - start_date).dt.days // days
    ) * pd.Timedelta(days=days)

    grouped = data.groupby("period_start").size().reset_index(name="incidents")

    period_range = pd.date_range(
        start=start_date,
        end=end_date,
        freq=f"{days}D",
    )

    # Классифицируем вердикты. Неизвестные и пустые значения относятся к категории «Прочие».
    verdict_col = "Вердикт" if "Вердикт" in data.columns else "verdict"
    if verdict_col in data.columns:
        verdict = data[verdict_col].fillna("").astype(str).str.strip().str.casefold()
    else:
        verdict = pd.Series("", index=data.index, dtype="object")

    data["verdict_category"] = verdict.map(
        {
            "решён": "True Positive (TP)",
            "false positive": "False Positive (FP)",
        }
    ).fillna("Прочие")

    categories = ["True Positive (TP)", "False Positive (FP)", "Прочие"]
    verdict_counts = (
        data.groupby(["period_start", "verdict_category"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=period_range, columns=categories, fill_value=0)
    )

    total_counts = (
        data.groupby("period_start")
        .size()
        .reindex(period_range, fill_value=0)
    )

    # Считаем нарушения SLA как абсолютное количество инцидентов в периоде.
    sla_col = "SLA просрочен (взятие в работу)"
    if sla_col in data.columns:
        sla_values = data[sla_col].astype("string").str.strip().str.casefold()
        sla_violated = sla_values.isin({"true", "1", "yes", "да"})
        sla_counts = (
            data.loc[sla_violated]
            .groupby("period_start")
            .size()
            .reindex(period_range, fill_value=0)
        )
    else:
        sla_counts = pd.Series(0, index=period_range, dtype="int64")

    colors = get_plot_colors()
    category_colors = {
        "False Positive (FP)": colors["blue"],
        "True Positive (TP)": colors["green"],
        "Прочие": colors["default"],
    }

    fig = go.Figure()

    # Режим 1: состав инцидентов по вердиктам (столбцы с накоплением).
    for category in categories:
        fig.add_trace(
            go.Bar(
                x=period_range,
                y=verdict_counts[category],
                name=category,
                marker_color=category_colors[category],
                visible=True,
                hovertemplate=(
                    "Начало периода: %{x|%d.%m.%Y}<br>"
                    f"{category}: %{{y}}<extra></extra>"
                ),
            )
        )

    # Режим 2: общее число инцидентов и число нарушений SLA.
    fig.add_trace(
        go.Bar(
            x=period_range,
            y=total_counts,
            name="Все инциденты",
            marker_color=colors["default"],
            visible=False,
            hovertemplate=(
                "Начало периода: %{x|%d.%m.%Y}<br>"
                "Все инциденты: %{y}<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Bar(
            x=period_range,
            y=sla_counts,
            name="Нарушения SLA",
            marker_color=colors["red"],
            visible=False,
            hovertemplate=(
                "Начало периода: %{x|%d.%m.%Y}<br>"
                "Нарушения SLA: %{y}<extra></extra>"
            ),
        )
    )

    title_by_verdict = f"Количество инцидентов по вердиктам за каждые {days} дней"
    title_incidents_sla = f"Инциденты и нарушения SLA за каждые {days} дней"

    fig.update_layout(
        title=title_by_verdict,
        xaxis={
            "type": "date",
            "tickformatstops": [
                {"dtickrange": [None, "M1"], "value": "%d %b"},
                {"dtickrange": ["M1", "M12"], "value": "%b, %Y"},
                {"dtickrange": ["M12", None], "value": "%Y"},
            ],
        },
        xaxis_title="Период",
        yaxis_title="Количество инцидентов",
        barmode="stack",
        hovermode="x",
        showlegend=True,
        legend_title_text="Вердикт",
        updatemenus=[
            {
                "type": "buttons",
                "direction": "right",
                "active": 0,
                "showactive": False,
                "x": 1,
                "xanchor": "right",
                "y": 1.18,
                "yanchor": "top",
                "buttons": [
                    {
                        "label": "FP / TP / Прочие",
                        "method": "update",
                        "args": [
                            {"visible": [True, True, True, False, False]},
                            {
                                "title": title_by_verdict,
                                "barmode": "stack",
                                "yaxis": {"title": "Количество инцидентов"},
                                "legend": {"title": {"text": "Вердикт"}},
                            },
                        ],
                    },
                    {
                        "label": "Инциденты / SLA",
                        "method": "update",
                        "args": [
                            {"visible": [False, False, False, True, True]},
                            {
                                "title": title_incidents_sla,
                                "barmode": "group",
                                "yaxis": {"title": "Количество инцидентов"},
                                "legend": {"title": {"text": "Показатель"}},
                            },
                        ],
                    },
                ],
            }
        ],
        margin={"t": 110},
    )

    return fig


def sla_violations_over_time(df: pd.DataFrame, days: int = 7):
    sla_col = "SLA просрочен (взятие в работу)"

    if df.empty:
        return px.bar(title="Нет данных")

    if days not in (7, 30):
        raise ValueError("days must be either 7 or 30")

    data = df[["registered_at", sla_col]].copy()

    data["registered_at"] = pd.to_datetime(
        data["registered_at"],
        errors="coerce",
    )

    data = data.dropna(subset=["registered_at"])

    if data.empty:
        return px.bar(title="Нет данных")

    data["registered_at"] = data["registered_at"].dt.normalize()

    start_date = data["registered_at"].min()
    end_date = data["registered_at"].max()

    data["period_start"] = start_date + (
        (data["registered_at"] - start_date).dt.days // days
    ) * pd.Timedelta(days=days)

    data["sla_violated"] = data[sla_col].map(
        {
            True: True,
            False: False,
            "True": True,
            "False": False,
        }
    )

    known_sla = data.dropna(subset=["sla_violated"])

    grouped = known_sla.groupby("period_start")["sla_violated"].agg(
        violations="sum",
        total="count",
    )

    period_range = pd.date_range(
        start=start_date,
        end=end_date,
        freq=f"{days}D",
    )

    grouped = grouped.reindex(period_range, fill_value=0).rename_axis("period_start").reset_index()

    grouped["violation_rate"] = (
        grouped["violations"] / grouped["total"].replace(0, pd.NA) * 100
    ).fillna(0)

    max_rate = grouped["violation_rate"].max()
    colors = get_plot_colors()

    grouped["color"] = colors["default"]

    if max_rate > 0:
        grouped.loc[
            grouped["violation_rate"] == max_rate,
            "color",
        ] = colors["red"]

    fig = px.bar(
        grouped,
        x="period_start",
        y="violation_rate",
        color="color",
        color_discrete_map={
            colors["default"]: colors["default"],
            colors["red"]: colors["red"],
        },
        title=f"Доля нарушений SLA за каждые {days} дней",
        labels={
            "period_start": "Начало периода",
            "violation_rate": "Доля нарушений SLA",
        },
        custom_data=["violations", "total"],
        hover_data={"color": False},
    )

    fig.update_traces(
        hovertemplate=(
            "Начало периода: %{x|%d.%m.%Y}<br>"
            "Доля нарушений: %{y:.1f}%<br>"
            "Нарушений: %{customdata[0]}<br>"
            "Всего инцидентов с известным SLA: %{customdata[1]}"
            "<extra></extra>"
        )
    )

    fig.update_layout(
        xaxis={
            "type": "date",
            "tickformatstops": [
                {"dtickrange": [None, "M1"], "value": "%d %b"},
                {"dtickrange": ["M1", "M12"], "value": "%b, %Y"},
                {"dtickrange": ["M12", None], "value": "%Y"},
            ],
        },
        xaxis_title="Период",
        yaxis_title="Доля нарушений SLA",
        yaxis_ticksuffix="%",
        yaxis_range=[0, 100],
        showlegend=False,
        hovermode="x",
    )

    return fig


def verdict_distribution(df: pd.DataFrame):
    if df.empty:
        return px.bar(title="Нет данных")

    grouped = (
        df["verdict"]
        .fillna("Не указано")
        .astype(str)
        .value_counts()
        .rename_axis("verdict")
        .reset_index(name="count")
        .sort_values("count", ascending=True)
    )

    colors = get_plot_colors()

    fig = px.bar(
        grouped,
        x="count",
        y="verdict",
        orientation="h",
        color_discrete_sequence=[colors["default"]],
        title="Распределение по вердиктам",
        labels={
            "verdict": "Вердикт",
            "count": "Количество инцидентов",
        },
    )

    fig.update_layout(
        xaxis_title="Количество инцидентов",
        yaxis_title="Вердикт",
    )

    return fig


def noisy_incident_types(df: pd.DataFrame, top_n: int = 10):
    if df.empty:
        return px.bar(title="Нет данных")

    type_col = "incident_type" if "incident_type" in df.columns else "Тип инцидента"

    verdict_col = "verdict" if "verdict" in df.columns else "Вердикт"

    if type_col not in df.columns or verdict_col not in df.columns:
        return px.bar(title="Нет данных")

    data = df[[type_col, verdict_col]].copy()

    data[type_col] = data[type_col].fillna("Не указано").astype(str)

    data[verdict_col] = data[verdict_col].fillna("Не указано").astype(str)

    summary = (
        data.groupby(type_col)
        .agg(
            total=(verdict_col, "size"),
            false_positive=(
                verdict_col,
                lambda values: (values == "False Positive").sum(),
            ),
        )
        .reset_index()
    )

    summary["other"] = summary["total"] - summary["false_positive"]

    summary["fp_rate"] = (summary["false_positive"] / summary["total"] * 100).round(1)

    summary = summary.nlargest(top_n, "total").sort_values("total")

    chart_data = summary.melt(
        id_vars=[type_col, "total", "fp_rate"],
        value_vars=["false_positive", "other"],
        var_name="category",
        value_name="count",
    )

    chart_data["category"] = chart_data["category"].map(
        {
            "false_positive": "False Positive",
            "other": "Остальные",
        }
    )

    colors = get_plot_colors()

    fig = px.bar(
        chart_data,
        x="count",
        y=type_col,
        color="category",
        orientation="h",
        barmode="stack",
        custom_data=["total", "fp_rate"],
        title="Топ-10 типов инцидентов: поток и False Positive",
        labels={
            type_col: "Тип инцидента",
            "count": "Количество карточек",
            "category": "Вердикт",
        },
        color_discrete_map={
            "False Positive": colors["blue"],
            "Остальные": colors["default"],
        },
    )

    fig.update_traces(
        hovertemplate=(
            "<b>%{y}</b><br>"
            "%{fullData.name}: %{x}<br>"
            "Всего карточек: %{customdata[0]}<br>"
            "Доля False Positive: %{customdata[1]}%"
            "<extra></extra>"
        )
    )

    fig.update_layout(
        xaxis_title="Количество карточек",
        yaxis_title="Тип инцидента",
        legend_title="Вердикт",
    )

    return fig


def critical_incident_types(df: pd.DataFrame, top_n: int = 10):
    if df.empty:
        return px.bar(title="Нет данных")

    type_col = "incident_type" if "incident_type" in df.columns else "Тип инцидента"

    criticality_col = "criticality" if "criticality" in df.columns else "Критичность"

    if type_col not in df.columns or criticality_col not in df.columns:
        return px.bar(title="Нет данных")

    data = df[[type_col, criticality_col]].copy()

    data[type_col] = data[type_col].fillna("Не указано").astype(str)

    data[criticality_col] = data[criticality_col].fillna("Отсутствует").astype(str)

    summary = (
        data.groupby(type_col)
        .agg(
            total=(criticality_col, "size"),
            critical=(
                criticality_col,
                lambda values: (values == "Критическая").sum(),
            ),
            high=(
                criticality_col,
                lambda values: (values == "Высокая").sum(),
            ),
        )
        .reset_index()
    )

    summary["high_risk"] = summary["critical"] + summary["high"]

    summary["other"] = summary["total"] - summary["high_risk"]

    summary["high_risk_rate"] = (summary["high_risk"] / summary["total"] * 100).round(1)

    summary = summary.nlargest(top_n, "high_risk").sort_values("high_risk")

    chart_data = summary.melt(
        id_vars=[
            type_col,
            "total",
            "high_risk",
            "high_risk_rate",
        ],
        value_vars=[
            "critical",
            "high",
            "other",
        ],
        var_name="category",
        value_name="count",
    )

    chart_data["category"] = chart_data["category"].map(
        {
            "critical": "Критическая",
            "high": "Высокая",
            "other": "Остальные",
        }
    )

    colors = get_plot_colors()

    fig = px.bar(
        chart_data,
        x="count",
        y=type_col,
        color="category",
        orientation="h",
        barmode="stack",
        custom_data=[
            "total",
            "high_risk",
            "high_risk_rate",
        ],
        title="Топ-10 типов инцидентов по уровню риска",
        labels={
            type_col: "Тип инцидента",
            "count": "Количество карточек",
            "category": "Критичность",
        },
        color_discrete_map={
            "Критическая": colors["red"],
            "Высокая": colors["orange"],
            "Остальные": colors["default"],
        },
    )

    fig.update_traces(
        hovertemplate=(
            "<b>%{y}</b><br>"
            "%{fullData.name}: %{x}<br>"
            "Всего карточек: %{customdata[0]}<br>"
            "Критические + высокие: %{customdata[1]}<br>"
            "Доля высокого риска: %{customdata[2]}%"
            "<extra></extra>"
        )
    )

    fig.update_layout(
        xaxis_title="Количество карточек",
        yaxis_title="Тип инцидента",
        legend_title="Критичность",
    )

    return fig


def resolution_time_by_type(df: pd.DataFrame, top_n: int = 10):
    resolve_col = "Время решения"
    type_col = "Тип инцидента" if "Тип инцидента" in df.columns else "incident_type"

    if df.empty or resolve_col not in df.columns or type_col not in df.columns:
        return px.bar(title="Нет данных")

    data = df[[type_col, resolve_col]].copy()
    data[type_col] = data[type_col].fillna("Не указано").astype(str)
    data["resolve_sec"] = data[resolve_col].where(data[resolve_col].notna())
    # Правое значение выбрано, потому что много инцендетов типа "Перенос файлов" имеют значения около
    # 1.719895e+12, из-за чего график ломается. Надо что-то с этим сделать
    data["resolve_sec"] = data[resolve_col].where(
        data[resolve_col].between(0, 1580469396.7492, "right")
    )

    if data.empty:
        return px.bar(title="Нет данных")

    summary = (
        data.groupby(type_col)
        .agg(
            median_sec=("resolve_sec", "median"),
            count=("resolve_sec", "size"),
        )
        .reset_index()
    )

    summary = summary[summary["count"] >= 20]
    summary = summary.nlargest(top_n, "median_sec").sort_values("median_sec")

    summary["median_hours"] = (summary["median_sec"] / 3600).round(1)

    colors = get_plot_colors()

    fig = px.bar(
        summary,
        x="median_hours",
        y=type_col,
        orientation="h",
        color_discrete_sequence=[colors["default"]],
        custom_data=["count", "median_sec"],
        title="Медианное время решения по типам (часы)",
        labels={
            type_col: "Тип инцидента",
            "median_hours": "Медианное время, ч",
        },
    )

    fig.update_traces(
        hovertemplate=(
            "<b>%{y}</b><br>Медиана: %{x:.1f} ч<br>Карточек: %{customdata[0]}<extra></extra>"
        )
    )

    fig.update_layout(
        xaxis_title="Медианное время решения, часы",
        yaxis_title="Тип инцидента",
        showlegend=False,
    )

    return fig
