from config import APP_TITLE
from src.data.loader import load_data
from src.ui.pages import main_page
from src.ui.themes import DARK_THEME, LIGHT_THEME
from taipy.gui import Gui

filters_open = False

cards, shap_values, feature_columns = load_data()
print(cards.head())
print(shap_values.head())
print(feature_columns)

gui = Gui(page=main_page, css_file="src/ui/styles.css")
gui.run(
    title=APP_TITLE,
    use_reloader=False,
    port=5003,
    light_theme=LIGHT_THEME,
    dark_theme=DARK_THEME,
)
