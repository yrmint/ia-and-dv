from config import APP_TITLE, DEFAULT_CARD_ID
from src.analytics.charts import build_card_chart, build_global_chart, build_outcome_chart
from src.analytics.metrics import build_metrics
from src.data.loader import load_data
from src.ui.pages import main_page
from src.ui.themes import DARK_THEME, LIGHT_THEME
from taipy.gui import Gui

filters_open = False

cards, shap_values, feature_columns = load_data()

metrics = build_metrics(cards)

metric_total = metrics["total"]
metric_fn = metrics["fn"]
metric_fp = metrics["fp"]
metric_recall = f'{metrics["recall"]:.1%}'
metric_precision = f'{metrics["precision"]:.1%}'
metric_f1 = f'{metrics["f1"]:.1%}'
metric_mean_probability = metrics["mean_probability"]

card_options = [
    f"{int(row.EntityId)} — {row.outcome} — {row.proba:.4f}"
    for row in cards.itertuples()
]
selected_card = next(
    (item for item in card_options if item.startswith(str(DEFAULT_CARD_ID))),
    card_options[0] if card_options else "",
)

selected_entity_id = int(selected_card.split("—", 1)[0].strip())
card_chart = build_card_chart(shap_values, selected_entity_id, feature_columns)
global_chart = build_global_chart(shap_values, feature_columns)
outcome_chart = build_outcome_chart(shap_values, cards, feature_columns)


gui = Gui(page=main_page, css_file="src/ui/styles.css")
gui.run(
    title=APP_TITLE,
    use_reloader=False,
    port=5003,
    light_theme=LIGHT_THEME,
    dark_theme=DARK_THEME,
)
