from config import DEFAULT_CARD_ID
from src.analytics.charts import build_card_chart, build_global_chart, build_outcome_chart
from src.analytics.filters import filter_cards
from src.analytics.metrics import build_explanation_metrics


def refresh_dashboard(state):
    filtered_cards, filtered_values = filter_cards(
        state.cards,
        state.shap_values,
        state.selected_outcomes,
    )

    metrics = build_explanation_metrics(
        filtered_cards,
        filtered_values,
        state.feature_columns,
    )

    state.metric_selected = (
        f"{metrics['selected']} / {metrics['total']}"
    )

    state.metric_coverage_detail = (
        f"Признаков: {metrics['feature_count']} · "
        f"Покрытие: {metrics['coverage']:.0%}"
    )

    state.metric_top3_share = (
        f"{metrics['top3_share']:.1%}"
        if metrics["top3_share"] is not None
        else "—"
    )

    state.metric_top_feature = (
        f"Лидер: {metrics['top_feature']}"
        if metrics["top_feature"] is not None
        else "Нет данных"
    )

    state.metric_reconstruction = (
        f"{metrics['reconstruction_passed']} / "
        f"{metrics['reconstruction_total']}"
    )

    state.metric_reconstruction_detail = (
        f"Макс. ошибка: {metrics['max_reconstruction_error']:.2e}"
        if metrics["max_reconstruction_error"] is not None
        else "Нет данных для проверки"
    )

    state.card_options = [
        f"{int(row.EntityId)} — {row.outcome} — {row.proba:.4f}"
        for row in filtered_cards.itertuples()
    ]

    state.selected_card = next(
        (
            item for item in state.card_options
            if item.startswith(str(DEFAULT_CARD_ID))
        ),
        state.card_options[0] if state.card_options else "",
    )

    state.selected_entity_id = int(
        state.selected_card.split("—", 1)[0].strip()
    )

    state.card_chart = build_card_chart(
        filtered_values,
        state.selected_entity_id,
        state.feature_columns,
    )

    state.global_chart = build_global_chart(
        filtered_values,
        state.feature_columns,
    )

    state.outcome_chart = build_outcome_chart(
        filtered_values,
        filtered_cards,
        state.feature_columns,
    )


def on_card_change(state, var_name, var_value):
    if var_name != "selected_card" or not var_value:
        return

    try:
        entity_id = int(str(var_value).split("—", 1)[0].strip())
    except (ValueError, IndexError):
        return

    state.selected_entity_id = entity_id
    state.card_chart = build_card_chart(
        state.shap_values, entity_id, state.feature_columns
    )
