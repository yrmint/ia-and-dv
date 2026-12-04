import taipy.gui.builder as tgb
from src.ui.callbacks import refresh_dashboard, reset_filters, toggle_filters

with tgb.Page() as main_page:
    with tgb.layout(columns="1 auto", class_name="dashboard-header"):
        with tgb.layout(columns="auto auto", class_name="dashboard-title-group"):
            tgb.text("# SHAP-объяснение для SOC", mode="md")

        with tgb.layout(columns="auto auto", class_name="title-buttons-group"):
            tgb.button("Фильтры", on_action=toggle_filters, class_name="relative nolabel")
            tgb.toggle(theme=True, class_name="relative nolabel theme-toggle")

    # sliding out filters panel
    with tgb.pane(open="{filters_open}"):  # noqa: SIM117
        with tgb.layout(columns="1", class_name="filters-content", gap="16px"):
            tgb.text("## Фильтры", mode="md")

            with tgb.layout("1 1", gap="10px"):
                tgb.button(
                    "Применить",
                    on_action=refresh_dashboard,
                )
                tgb.button(
                    "Сбросить",
                    on_action=reset_filters,
                )
