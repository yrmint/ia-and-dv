import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.analytics.metrics import calculate_metrics

PLOT_TEMPLATE = "plotly_white"
COLORS = {"default": "#959595", "red": "#D64C4C", "orange": "#ff983d", "muted": "#c4c4c4"}


def _empty(title, message="Недостаточно данных для построения графика"):
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font={"color": COLORS["muted"], "size": 13},
    )
    fig.update_layout(
        title=title, template=PLOT_TEMPLATE, height=330, margin={"l": 25, "r": 20, "t": 55, "b": 25}
    )
    return fig


def _style(fig, title, height=330):
    fig.update_layout(
        title=title,
        template=PLOT_TEMPLATE,
        height=height,
        margin={"l": 25, "r": 20, "t": 55, "b": 35},
        legend_title_text="",
    )
    return fig


def build_charts(df, threshold):
    m = calculate_metrics(df, threshold)
    ev = m["evaluated"]

    if len(ev):
        matrix = [
            [m["tn"], m["fp"]],
            [m["fn"], m["tp"]],
        ]

        color_matrix = [
            [0, 1],
            [2, 3],
        ]

        colorscale = [
            [0.0, COLORS["muted"]],
            [0.2499, COLORS["muted"]],
            [0.25, COLORS["orange"]],
            [0.4999, COLORS["orange"]],
            [0.5, COLORS["red"]],
            [0.7499, COLORS["red"]],
            [0.75, COLORS["muted"]],
            [1.0, COLORS["muted"]],
        ]

        confusion = go.Figure(data=go.Heatmap(
            z=color_matrix,
            x=["Прогноз: не инцидент", "Прогноз: инцидент"],
            y=["Факт: не инцидент", "Факт: инцидент"],
            text=matrix,
            texttemplate="%{text}",
            colorscale=colorscale,
            zmin=0,
            zmax=3,
            showscale=False,
            hovertemplate="Количество: %{text}<extra></extra>",
        ))

        confusion = _style(
            confusion,
            "Совпадение прогноза с фактической меткой",
            height=450
        )
    else:
        confusion = _empty("Совпадение прогноза с фактической меткой")

    prob = pd.to_numeric(df["y_pred_proba"], errors="coerce").dropna()
    prob = prob[prob.between(0, 1)]

    if not prob.empty:
        threshold = 0.18

        edges = np.sort(np.unique(np.r_[np.linspace(0, 1, 21), threshold]))

        counts, edges = np.histogram(prob, bins=edges)

        centers = (edges[:-1] + edges[1:]) / 2
        widths = np.diff(edges)

        colors = [COLORS["default"] for _ in centers]

        risk = go.Figure(
            go.Bar(
                x=centers,
                y=counts,
                width=widths,
                marker={
                    "color": colors,
                },
                customdata=np.column_stack((edges[:-1], edges[1:])),
                hovertemplate=(
                    "Интервал: %{customdata[0]:.0%}–%{customdata[1]:.0%}"
                    "<br>Количество: %{y}"
                    "<extra></extra>"
                ),
            )
        )

        risk.update_xaxes(
            range=[0, 1],
            tickvals=np.linspace(0, 1, 11),
            tickformat=".0%",
            title="Вероятность инцидента",
        )
        risk.update_yaxes(
            title="Количество событий",
            rangemode="tozero",
        )

        risk = _style(risk, "Распределение оценок вероятности инцидента", height=450)
    else:
        risk = _empty("Распределение оценок вероятности инцидента")

    return {
        "confusion": confusion,
        "risk": risk,
    }


def calibration_curve(evaluated, n_bins=10):
    title = "Калибровка вероятностей модели"

    required = {"y", "y_pred_proba"}

    if evaluated.empty or not required.issubset(evaluated.columns):
        return _empty(title)

    data = evaluated[["y", "y_pred_proba"]].copy()

    data["_y"] = pd.to_numeric(data["y"], errors="coerce")
    data["_prob"] = pd.to_numeric(
        data["y_pred_proba"], errors="coerce"
    )

    data = data.dropna(subset=["_y", "_prob"])
    data = data[
        data["_y"].isin([0, 1])
        & data["_prob"].between(0, 1)
        ]

    if data.empty:
        return _empty(title, "Нет данных для оценки калибровки")

    bins = np.linspace(0, 1, n_bins + 1)

    data["_bin"] = pd.cut(
        data["_prob"],
        bins=bins,
        include_lowest=True,
    )

    summary = (
        data.groupby("_bin", observed=True)
        .agg(
            mean_probability=("_prob", "mean"),
            actual_rate=("_y", "mean"),
            count=("_y", "size"),
        )
        .reset_index()
    )

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=[0, 1],
            y=[0, 1],
            mode="lines",
            name="Идеальная калибровка",
            line={
                "color": COLORS["default"],
                "dash": "dash",
                "width": 2,
            },
            hoverinfo="skip",
        )
    )

    fig.add_trace(
        go.Scatter(
            x=summary["mean_probability"],
            y=summary["actual_rate"],
            mode="lines+markers",
            name="Модель",
            line={
                "color": COLORS["orange"],
                "width": 2,
            },
            marker={
                "size": 10,
                "color": COLORS["orange"],
            },
            customdata=summary[["count"]].to_numpy(),
            hovertemplate=(
                "Предсказанная вероятность: %{x:.1%}"
                "<br>Фактическая доля: %{y:.1%}"
                "<br>Количество карточек: %{customdata[0]}"
                "<extra></extra>"
            ),
        )
    )

    fig.update_xaxes(
        range=[0, 1],
        tickvals=np.linspace(0, 1, 11),
        tickformat=".0%",
        title="Средняя предсказанная вероятность",
    )

    fig.update_yaxes(
        range=[0, 1],
        tickvals=np.linspace(0, 1, 11),
        tickformat=".0%",
        title="Фактическая доля инцидентов",
    )

    return _style(fig, title, height=450)
