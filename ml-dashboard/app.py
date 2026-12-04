
from config import APP_TITLE
from src.analytics.charts import build_charts
from src.analytics.metrics import calculate_metrics
from src.analytics.temporal import build_temporal_charts
from src.analytics.thresholds import build_threshold_charts
from src.data.loader import load_data
from src.ui.pages import main_page
from src.ui.themes import DARK_THEME, LIGHT_THEME
from taipy.gui import Gui

predictions, incidents = load_data()


model_version = (
    predictions["version"].dropna().astype(str).mode().iloc[0]
    if "version" in predictions.columns and predictions["version"].notna().any()
    else "Не указана"
)

date_from = None
date_to = None
selected_criticalities = []
selected_sources = []
criticality_options = (
    sorted(predictions["Критичность"].dropna().astype(str).unique().tolist())
    if "Критичность" in predictions.columns
    else []
)
source_options = (
    sorted(predictions["Источник инцидента"].dropna().astype(str).unique().tolist())
    if "Источник инцидента" in predictions.columns
    else []
)

filters_open = False
prediction_threshold = 0.18

all_metrics = calculate_metrics(
    predictions,
    threshold=prediction_threshold,
)
metric_total = all_metrics["total"]
metric_labeled = all_metrics["labeled"]
metric_precision = format(round(all_metrics["precision"], 2), ".2f")
metric_recall = format(round(all_metrics["recall"], 2), ".2f")
metric_fnr = format(round(all_metrics["fnr"], 2), ".2f")
metric_fpr = format(round(all_metrics["fpr"], 2), ".2f")
metric_error_rate = format(round(all_metrics["error_rate"], 2), ".2f")

charts = build_charts(
    predictions,
    threshold=prediction_threshold,
)

threshold_charts = build_threshold_charts(
    predictions,
    threshold=prediction_threshold,
)

threshold_quality_chart = threshold_charts["quality"]
threshold_errors_chart = threshold_charts["errors"]
confusion_chart = charts["confusion"]
calibration_chart = charts["calibration"]
missed_incidents_chart = charts["missed_incidents"]

# Weekly model performance charts
temporal_charts = build_temporal_charts(
    predictions,
    threshold=prediction_threshold,
)

temporal_quality_chart = temporal_charts["quality"]
temporal_errors_chart = temporal_charts["errors"]

gui = Gui(page=main_page, css_file="src/ui/styles.css")
gui.run(
    title=APP_TITLE,
    use_reloader=False,
    port=5002,
    light_theme=LIGHT_THEME,
    dark_theme=DARK_THEME,
)
