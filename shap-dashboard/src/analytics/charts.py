import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

OUTCOME_ORDER = ["TP", "TN", "FP", "FN"]
OUTCOME_COLORS = {"TP": "#64748B", "TN": "#94A3B8", "FP": "#D6964C", "FN": "#D64C4C"}


def _style(fig, height=300):
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin={"l": 10, "r": 10, "t": 42, "b": 30},
        font={"family": "Inter, Arial, sans-serif", "size": 11},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def build_card_chart(shap_values, entity_id, feature_columns, top_n=12):
    row = (
        shap_values.loc[
            shap_values["EntityId"].eq(entity_id),
            feature_columns,
        ]
        .iloc[0]
        .astype(float)
    )

    top = row.reindex(row.abs().sort_values(ascending=False).head(top_n).index)
    top = top.sort_values()

    colors = ["#D64C4C" if value > 0 else "#64748B" for value in top.values]

    fig = go.Figure(
        go.Bar(
            x=top.values,
            y=top.index,
            orientation="h",
            marker_color=colors,
            hovertemplate="%{y}<br>SHAP: %{x:+.4f}<extra></extra>",
        )
    )

    fig.add_vline(x=0, line_color="#64748B", line_width=1)

    fig.update_layout(
        title="Вклады признаков в решение выбранной карточки",
        xaxis_title="SHAP-вклад (положительный — в сторону класса 1)",
        yaxis_title="",
    )

    return _style(fig, 285)


def build_global_chart(shap_values, feature_columns, top_n=15):
    importance = shap_values[feature_columns].abs().mean().sort_values(ascending=False).head(top_n)
    importance = importance.sort_values()
    fig = go.Figure(
        go.Bar(
            x=importance.values,
            y=importance.index,
            orientation="h",
            marker_color="#64748B",
            hovertemplate="%{y}<br>Средний |SHAP|: %{x:.4f}<extra></extra>",
        )
    )
    fig.update_layout(
        title="Глобальная важность признаков",
        xaxis_title="Среднее абсолютное значение SHAP",
        yaxis_title="",
    )
    return _style(fig, 285)


def build_outcome_chart(shap_values, cards, feature_columns, top_n=5):
    joined = cards[["EntityId", "outcome"]].merge(
        shap_values[["EntityId", *feature_columns]],
        on="EntityId",
        how="left",
        validate="one_to_one",
    )
    top_features = (
        joined[feature_columns].abs().mean().sort_values(ascending=False).head(top_n).index
    )
    rows = []
    for outcome in OUTCOME_ORDER:
        group = joined.loc[joined["outcome"].eq(outcome)]
        if group.empty:
            continue
        for feature in top_features:
            rows.append(
                {
                    "Результат": outcome,
                    "Признак": feature,
                    "Среднее значение SHAP": group[feature].mean(),
                }
            )
    frame = pd.DataFrame(rows)
    fig = px.bar(
        frame,
        x="Среднее значение SHAP",
        y="Признак",
        color="Результат",
        barmode="group",
        orientation="h",
        category_orders={"Результат": OUTCOME_ORDER},
        color_discrete_map=OUTCOME_COLORS,
    )
    fig.update_layout(
        title="Направление влияния признаков в группах",
        legend={"orientation": "h", "y": 1.08, "x": 0},
    )
    return _style(fig, 350)
