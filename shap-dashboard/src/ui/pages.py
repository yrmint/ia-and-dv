import taipy.gui.builder as tgb
from src.ui.callbacks import on_card_change

with tgb.Page() as main_page:
    with tgb.layout(columns="1 auto", class_name="dashboard-header"):
        with tgb.layout(columns="auto auto", class_name="dashboard-title-group"):
            tgb.text("# Объяснение решений ML-модели SOC", mode="md")
            tgb.text("Команда: 10 · Карточек: {metric_total}", class_name="text-secondary")
        with tgb.layout(columns="auto auto", class_name="title-buttons-group"):
            tgb.toggle(theme=True, class_name="relative nolabel theme-toggle")

    with tgb.part(class_name="kpi-row"), tgb.layout(columns="1 1 1 1 1"):
        with tgb.part(class_name="kpi-card"):
            tgb.text("**Recall**", mode="md", class_name="kpi-label")
            tgb.text("{metric_recall}", class_name="metric-value")
        with tgb.part(class_name="kpi-card metric-danger-card"):
            tgb.text("**Пропущено (FN)**", mode="md", class_name="kpi-label")
            tgb.text("{metric_fn}", class_name="metric-value")
        with tgb.part(class_name="kpi-card"):
            tgb.text("**Precision**", mode="md", class_name="kpi-label")
            tgb.text("{metric_precision}", class_name="metric-value")
        with tgb.part(class_name="kpi-card metric-warning-card"):
            tgb.text("**Ложные срабатывания (FP)**", mode="md", class_name="kpi-label")
            tgb.text("{metric_fp}", class_name="metric-value")
        with tgb.part(class_name="kpi-card"):
            tgb.text("**F1**", mode="md", class_name="kpi-label")
            tgb.text("{metric_f1}", class_name="metric-value")


    tgb.text("## Объяснение отдельной карточки", mode="md")
    with tgb.layout(columns="1", class_name="chart-bottom-spacing"):
        tgb.text("Выберите карточку", mode="md")
        tgb.selector(
            value="{selected_card}",
            lov="{card_options}",
            dropdown=True,
            width="100%",
            on_change=on_card_change,
        )
    with tgb.layout(columns="1", class_name="chart-bottom-spacing"):
        tgb.chart(figure="{card_chart}")


    tgb.text("## Что влияет на решение модели в целом?", mode="md")
    with tgb.layout(columns="1", class_name="chart-bottom-spacing"):
        tgb.chart(figure="{global_chart}")
        tgb.text(
            "Среднее |SHAP| показывает силу влияния признака, но не направление "
            "и не причинно-следственную связь.",
            class_name="text-secondary",
        )

    tgb.text("## Сравнение групп карточек", mode="md")
    with tgb.layout(columns="1", class_name="chart-bottom-spacing"):
        tgb.chart(figure="{outcome_chart}")
        tgb.text(
            "Положительный вклад сдвигает решение в сторону класса «инцидент», "
            "отрицательный — в сторону класса «не инцидент». Сравнение групп показывает "
            "направление влияния, но при двух карточках в каждой группе не является "
            "статистически устойчивым обобщением.",
            class_name="text-secondary",
        )
