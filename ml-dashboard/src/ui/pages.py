import taipy.gui.builder as tgb

from src.ui.callbacks import refresh_dashboard, reset_filters, toggle_filters

with tgb.Page() as main_page:
    with tgb.layout(columns="1 auto", class_name="dashboard-header"):
        with tgb.layout(columns="auto auto", class_name="dashboard-title-group"):
            tgb.text("# Качество ML-инференса SOC", mode="md")
            tgb.text("Всего обработано: {metric_total}, "
                     "с валидными метками: {metric_labeled}, "
                     "текущий порог: {prediction_threshold}",
                     class_name="text-secondary")

        with tgb.layout(columns="auto auto", class_name="title-buttons-group"):
            tgb.button("Фильтры", on_action=toggle_filters, class_name="relative nolabel")
            tgb.toggle(theme=True, class_name="relative nolabel theme-toggle")

    # sliding out filters panel
    with tgb.pane(open="{filters_open}"):  # noqa: SIM117
        with tgb.layout(columns="1", class_name="filters-content", gap="16px"):
            tgb.text("## Фильтры", mode="md")

            with tgb.layout(columns="4 1 4", gap="6px"):
                tgb.date("{date_from}", label="От")

                with tgb.layout(
                    columns="1",
                    class_name="dash-container",
                ):
                    tgb.text("—", class_name="dash-text")

                tgb.date("{date_to}", label="До")

            with tgb.layout(columns="1 1", gap="6px"):
                tgb.selector(
                    value="{selected_criticalities}",
                    lov="{criticality_options}",
                    multiple=True,
                    dropdown=True,
                    label="Критичность",
                )

                tgb.selector(
                    value="{selected_sources}",
                    lov="{source_options}",
                    multiple=True,
                    dropdown=True,
                    label="Источник инцидента",
                )

            with tgb.layout(gap="6px"):
                tgb.text("Порог вероятности инцидента")

                tgb.slider(
                    "{prediction_threshold}",
                    min=0.0,
                    max=1.0,
                    step=0.01,
                    continuous=False,
                    width="100%",
                )

                tgb.text("Текущий порог: {prediction_threshold}")

            with tgb.layout("1 1", gap="10px"):
                tgb.button(
                    "Применить",
                    on_action=refresh_dashboard,
                )
                tgb.button(
                    "Сбросить",
                    on_action=reset_filters,
                )

    # metrics
    with tgb.part("card", class_name="kpi-row"), tgb.layout(columns="1 1 1 1 1"):
        with tgb.part(class_name="kpi-card"):
            tgb.text("**Precision**", mode="md", class_name="kpi-label")
            tgb.text("{metric_precision}", class_name="metric-value")
        with tgb.part(class_name="kpi-card"):
            tgb.text("**Recall**", mode="md", class_name="kpi-label")
            tgb.text("{metric_recall}", class_name="metric-value")
        with tgb.part(class_name="kpi-card"):
            tgb.text("**FNR**", mode="md", class_name="kpi-label")
            tgb.text("{metric_fnr}", class_name="metric-value metric-danger")
        with tgb.part(class_name="kpi-card"):
            tgb.text("**FPR**", mode="md", class_name="kpi-label")
            tgb.text("{metric_fpr}", class_name="metric-value metric-warning")
        with tgb.part(class_name="error-rate-card"):
            tgb.text("**Error rate**", mode="md", class_name="kpi-label")
            tgb.text("{metric_error_rate}", class_name="metric-value")

    # charts
    with tgb.layout(columns="1 1", columns__mobile="1", gap="8px"):
        with tgb.part(class_name="chart-bottom-spacing"):
            tgb.text("## Как модель классифицирует реальные и ложные инциденты?", mode="md")
            tgb.chart(figure="{confusion_chart}")
        with tgb.part(class_name="chart-bottom-spacing"):
            tgb.text("## Насколько можно доверять вероятности модели?",
                     mode="md")
            tgb.chart(figure="{calibration_chart}")
            tgb.text("Точка на диагонали — прогноз соответствует реальной частоте.",
                     class_name="text-secondary")
            tgb.text("Точка выше диагонали — модель недооценивает вероятность инцидента.",
                     class_name="text-secondary")
            tgb.text("Точка ниже диагонали — модель переоценивает вероятность инцидента.",
                     class_name="text-secondary")

    # threshold analysis
    tgb.text("## Как выбрать порог предсказания?",
             mode="md",)
    with tgb.layout(columns="1 1", columns__mobile="1", gap="8px"):
        with tgb.part(class_name="chart-bottom-spacing"):
            tgb.chart(figure="{threshold_quality_chart}")
        with tgb.part(class_name="chart-bottom-spacing"):
            tgb.chart(figure="{threshold_errors_chart}")

    tgb.text("## Какие категории инцидентов модель пропускает чаще всего? ",
             mode="md",)
    with tgb.part(lass_name="chart-bottom-spacing"):
        tgb.chart(figure="{missed_incidents_chart}")

    # Weekly model performance
    tgb.text(
        "## Как меняется качество модели со временем?",
        mode="md",
    )

    with tgb.layout(
        columns="1",
        columns__mobile="1",
        gap="8px",
    ):
        with tgb.part(class_name="chart-bottom-spacing"):
            tgb.chart(figure="{temporal_quality_chart}")

        with tgb.part(class_name="chart-bottom-spacing"):
            tgb.chart(figure="{temporal_errors_chart}")
