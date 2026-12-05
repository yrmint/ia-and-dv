from config import APP_TITLE, DEFAULT_CARD_ID
from src.analytics.charts import (
    build_card_chart,
    build_global_chart,
    build_outcome_chart,
)
from src.analytics.metrics import build_explanation_metrics
from src.data.loader import load_data
from src.ui.pages import main_page
from src.ui.themes import DARK_THEME, LIGHT_THEME
from taipy.gui import Gui


def format_contrast(contrast):
    feature = contrast["feature"]
    difference = contrast["difference"]

    if feature is None or difference is None:
        return "—", "Недостаточно данных"

    detail = (
        f"Δ SHAP: {difference:+.4f} · "
        f"N: {contrast['n_first']} / {contrast['n_second']}"
    )

    return feature, detail


outcome_options = ["TP", "FP", "TN", "FN"]
selected_outcomes = ["TP", "FP", "TN", "FN"]

cards, shap_values, feature_columns = load_data()

metrics = build_explanation_metrics(
    cards,
    shap_values,
    feature_columns,
)

metric_total = metrics["total"]

metric_selected = (
    f"{metrics['selected']} / {metrics['total']}"
)

metric_coverage_detail = (
    f"Признаков: {metrics['feature_count']} · "
    f"Покрытие: {metrics['coverage']:.0%}"
)

metric_top3_share = (
    f"{metrics['top3_share']:.1%}"
    if metrics["top3_share"] is not None
    else "—"
)

metric_top_feature = (
    f"Лидер: {metrics['top_feature']}"
    if metrics["top_feature"] is not None
    else "Нет данных"
)

metric_reconstruction = (
    f"{metrics['reconstruction_passed']} / "
    f"{metrics['reconstruction_total']}"
)

metric_reconstruction_detail = (
    f"Макс. ошибка: {metrics['max_reconstruction_error']:.2e}"
    if metrics["max_reconstruction_error"] is not None
    else "Нет данных для проверки"
)

metric_fp_tp, metric_fp_tp_detail = format_contrast(
    metrics["fp_tp"]
)

metric_fn_tn, metric_fn_tn_detail = format_contrast(
    metrics["fn_tn"]
)

card_options = [
    f"{int(row.EntityId)} — {row.outcome} — {row.proba:.4f}"
    for row in cards.itertuples()
]

selected_card = next(
    (
        item for item in card_options
        if item.startswith(str(DEFAULT_CARD_ID))
    ),
    card_options[0] if card_options else "",
)

selected_entity_id = int(
    selected_card.split("—", 1)[0].strip()
)

card_chart = build_card_chart(
    shap_values,
    selected_entity_id,
    feature_columns,
)

global_chart = build_global_chart(
    shap_values,
    feature_columns,
)

outcome_chart = build_outcome_chart(
    shap_values,
    cards,
    feature_columns,
)

gui = Gui(
    page=main_page,
    css_file="src/ui/styles.css",
)

gui.run(
    title=APP_TITLE,
    use_reloader=False,
    port=5003,
    light_theme=LIGHT_THEME,
    dark_theme=DARK_THEME,
)
