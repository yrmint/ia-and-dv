import taipy.gui.builder as tgb
from src.ui.callbacks import on_card_change, refresh_dashboard

with tgb.Page() as main_page:     # noqa: SIM117
    with tgb.part(class_name="dashboard-page"):
        with tgb.layout(
            columns="1 auto",
            class_name="dashboard-header",
        ):
            with tgb.layout(
                columns="auto auto",
                class_name="dashboard-title-group",
            ):
                tgb.text(
                    "# Объяснение решений ML-модели SOC",
                    mode="md",
                )
                tgb.text(
                    "Команда: 10 · Всего карточек: {metric_total}",
                    class_name="text-secondary",
                )

            with tgb.layout(
                columns="auto auto",
                class_name="title-buttons-group",
            ):
                tgb.selector(
                    value="{selected_outcomes}",
                    lov="{outcome_options}",
                    multiple=True,
                    dropdown=True,
                    label="Тип результата",
                    class_name="outcome-selector",
                    on_change=refresh_dashboard,
                )
                tgb.toggle(
                    theme=True,
                    class_name="relative nolabel theme-toggle",
                )

        # KPI: три общих показателя и два сравнения ошибок.
        with tgb.part(class_name="kpi-section"):
            with tgb.layout(columns="1 1 1", class_name="kpi-row"):
                with tgb.part(class_name="kpi-card"):
                    tgb.text("**Выбрано карточек**", mode="md", class_name="kpi-label")
                    tgb.text("{metric_selected}", class_name="metric-value")
                    tgb.text("{metric_coverage_detail}", class_name="shap-kpi-detail")

                with tgb.part(class_name="kpi-card"):
                    tgb.text("**Вклад топ-3 признаков**", mode="md", class_name="kpi-label")
                    tgb.text("{metric_top3_share}", class_name="metric-value")
                    tgb.text("{metric_top_feature}", class_name="shap-kpi-detail")

                with tgb.part(class_name="kpi-card"):
                    tgb.text("**Проверка реконструкции**", mode="md", class_name="kpi-label")
                    tgb.text("{metric_reconstruction}", class_name="metric-value")
                    tgb.text("{metric_reconstruction_detail}", class_name="shap-kpi-detail")

            with tgb.layout(columns="1 1", class_name="shap-contrast-row"):
                with tgb.part(class_name="kpi-card shap-fp-card"):
                    tgb.text("**Различие FP / TP**", mode="md", class_name="kpi-label")
                    tgb.text("{metric_fp_tp}", class_name="metric-value shap-kpi-feature")
                    tgb.text("{metric_fp_tp_detail}", class_name="shap-kpi-detail")

                with tgb.part(class_name="kpi-card shap-fn-card"):
                    tgb.text("**Различие FN / TN**", mode="md", class_name="kpi-label")
                    tgb.text("{metric_fn_tn}", class_name="metric-value shap-kpi-feature")
                    tgb.text("{metric_fn_tn_detail}", class_name="shap-kpi-detail")

            tgb.text(
                "Средние различия SHAP не доказывают причинность; учебная выборка нерепрезентативна. "
                "Реконструкция sigmoid(base + сумма SHAP) проверяет численную согласованность "
                "(допуск 10⁻⁶), но не правильность прогноза. FP/TP и FN/TN не меняются при фильтрации.",
                class_name="shap-kpi-note",
            )

        # Два индивидуальных представления расположены рядом.
        with tgb.layout(columns="1 1", class_name="charts-top-row"):
            with tgb.part(class_name="chart-panel"):
                tgb.text("## Объяснение отдельной карточки", mode="md")
                tgb.chart(figure="{card_chart}")
                tgb.selector(
                    value="{selected_card}",
                    lov="{card_options}",
                    dropdown=True,
                    width="100%",
                    on_change=on_card_change,
                )

            with tgb.part(class_name="chart-panel"):
                tgb.text("## Что влияет на решение модели в целом?", mode="md")
                tgb.chart(figure="{global_chart}")
                tgb.text(
                    "Среднее |SHAP| показывает силу влияния, но не направление и не причинность.",
                    class_name="chart-note",
                )

        # Сравнение исходов занимает всю ширину.
        with tgb.part(class_name="chart-panel outcome-panel"):
            tgb.text("## Сравнение групп карточек", mode="md")
            tgb.chart(figure="{outcome_chart}")
            tgb.text(
                "Положительный SHAP сдвигает решение к классу «инцидент», отрицательный — к «не инцидент». "
                "При двух карточках в группе сравнение не является статистически устойчивым.",
                class_name="chart-note",
            )
