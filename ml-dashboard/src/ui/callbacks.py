from src.analytics.charts import build_charts
from src.analytics.filters import apply_filters
from src.analytics.metrics import calculate_metrics
from src.analytics.temporal import build_temporal_charts
from src.analytics.thresholds import build_threshold_charts


def toggle_filters(state):
    state.filters_open = not state.filters_open


def refresh_dashboard(state):
    filtered = apply_filters(
        state.predictions,
        state.date_from,
        state.date_to,
        state.selected_criticalities,
        state.selected_sources,
    )

    m = calculate_metrics(
        filtered,
        threshold=state.prediction_threshold,
    )

    state.metric_total = m["total"]
    state.metric_labeled = m["labeled"]
    state.metric_precision = format(round(m["precision"], 2), ".2f") if m["precision"] else "—"
    state.metric_recall = format(round(m["recall"], 2), ".2f") if m["recall"] else "—"
    state.metric_fnr = format(round(m["fnr"], 2), ".2f") if m["fnr"] else "—"
    state.metric_fpr = format(round(m["fpr"], 2), ".2f") if m["fpr"] else "—"
    state.metric_error_rate = format(round(m["error_rate"], 2), ".2f") if m["error_rate"] else "—"

    charts = build_charts(
        filtered,
        threshold=state.prediction_threshold,
    )

    threshold_charts = build_threshold_charts(
        filtered,
        threshold=state.prediction_threshold,
    )

    state.threshold_quality_chart = threshold_charts["quality"]
    state.threshold_errors_chart = threshold_charts["errors"]

    state.confusion_chart = charts["confusion"]
    state.missed_incidents_chart = charts["missed_incidents"]
    state.calibration_chart = charts["calibration"]

    # Update weekly model performance charts
    temporal_charts = build_temporal_charts(
        filtered,
        threshold=state.prediction_threshold,
    )

    state.temporal_quality_chart = temporal_charts["quality"]
    state.temporal_errors_chart = temporal_charts["errors"]

    state.filters_open = False


def reset_filters(state):
    state.date_from = None
    state.date_to = None
    state.selected_criticalities = []
    state.selected_sources = []
    state.prediction_threshold = 0.18

    refresh_dashboard(state)

    state.filters_open = False
