from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
SHAP_PATH = DATA_DIR / "shap_cards.csv"
CARDS_PATH = DATA_DIR / "cards_practice.csv"

APP_TITLE = "SHAP-объяснение для SOC"

TEAM_ID = 10
DEFAULT_CARD_ID = 524061

SHAP_META_COLUMNS = {"EntityId", "y_true", "proba", "outcome", "base"}
