import taipy.gui.builder as tgb
from src.ui.callbacks import on_card_change, refresh_dashboard

with tgb.Page() as main_page:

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

    # SHAP explanation metrics

    with tgb.part(class_name="kpi-row"):

        with tgb.layout(columns="1 1 1"):

            with tgb.part(class_name="kpi-card"):

                tgb.text(
                    "**Выбрано карточек**",
                    mode="md",
                    class_name="kpi-label",
                )

                tgb.text(
                    "{metric_selected}",
                    class_name="metric-value",
                )

                tgb.text(
                    "{metric_coverage_detail}",
                    class_name="shap-kpi-detail",
                )

            with tgb.part(class_name="kpi-card"):

                tgb.text(
                    "**Вклад топ-3 признаков**",
                    mode="md",
                    class_name="kpi-label",
                )

                tgb.text(
                    "{metric_top3_share}",
                    class_name="metric-value",
                )

                tgb.text(
                    "{metric_top_feature}",
                    class_name="shap-kpi-detail",
                )

            with tgb.part(class_name="kpi-card"):

                tgb.text(
                    "**Проверка реконструкции**",
                    mode="md",
                    class_name="kpi-label",
                )

                tgb.text(
                    "{metric_reconstruction}",
                    class_name="metric-value",
                )

                tgb.text(
                    "{metric_reconstruction_detail}",
                    class_name="shap-kpi-detail",
                )

        with tgb.layout(
            columns="1 1",
            class_name="shap-contrast-row",
        ):

            with tgb.part(
                class_name="kpi-card shap-fp-card",
            ):

                tgb.text(
                    "**Различие FP / TP**",
                    mode="md",
                    class_name="kpi-label",
                )

                tgb.text(
                    "{metric_fp_tp}",
                    class_name="metric-value shap-kpi-feature",
                )

                tgb.text(
                    "{metric_fp_tp_detail}",
                    class_name="shap-kpi-detail",
                )

            with tgb.part(
                class_name="kpi-card shap-fn-card",
            ):

                tgb.text(
                    "**Различие FN / TN**",
                    mode="md",
                    class_name="kpi-label",
                )

                tgb.text(
                    "{metric_fn_tn}",
                    class_name="metric-value shap-kpi-feature",
                )

                tgb.text(
                    "{metric_fn_tn_detail}",
                    class_name="shap-kpi-detail",
                )

        tgb.text(
            "Сравнение групп показывает максимальное абсолютное "
            "различие средних SHAP-вкладов; знак Δ соответствует "
            "разности первой и второй группы. "
            "Учебная выборка не является репрезентативной. "
            "Различия не доказывают причинность.",
            class_name="shap-kpi-note",
        )

        tgb.text(
            "Реконструкция: sigmoid(base + сумма SHAP). "
            "Допустимая абсолютная ошибка: 10⁻⁶. "
            "Совпадение подтверждает численную согласованность, "
            "но не правильность прогноза.",
            class_name="shap-kpi-note",
        )

        tgb.text(
            "Метрики \"Различие FP / TP\" и "
            "\"Различие FN / TN\" при изменении типа результата "
            "не пересчитываются.",
            class_name="shap-kpi-note",
        )

    # Local explanation

    tgb.text(
        "## Объяснение отдельной карточки",
        mode="md",
    )

    with tgb.layout(
        columns="1",
        class_name="chart-bottom-spacing",
    ):

        tgb.text(
            "Выберите карточку",
            mode="md",
        )

        tgb.selector(
            value="{selected_card}",
            lov="{card_options}",
            dropdown=True,
            width="100%",
            on_change=on_card_change,
        )

    with tgb.layout(
        columns="1",
        class_name="chart-bottom-spacing",
    ):
        tgb.chart(
            figure="{card_chart}",
        )

    # Global feature importance

    tgb.text(
        "## Что влияет на решение модели в целом?",
        mode="md",
    )

    with tgb.layout(
        columns="1",
        class_name="chart-bottom-spacing",
    ):

        tgb.chart(
            figure="{global_chart}",
        )

        tgb.text(
            "Среднее |SHAP| показывает силу влияния признака, "
            "но не направление и не причинно-следственную связь.",
            class_name="text-secondary",
        )

    # Outcome group comparison

    tgb.text(
        "## Сравнение групп карточек",
        mode="md",
    )

    with tgb.layout(
        columns="1",
        class_name="chart-bottom-spacing",
    ):

        tgb.chart(
            figure="{outcome_chart}",
        )

        tgb.text(
            "Положительный вклад сдвигает решение "
            "в сторону класса «инцидент», "
            "отрицательный — в сторону класса «не инцидент». "
            "Сравнение групп показывает направление влияния, "
            "но при двух карточках в каждой группе не является "
            "статистически устойчивым обобщением.",
            class_name="text-secondary",
        )
