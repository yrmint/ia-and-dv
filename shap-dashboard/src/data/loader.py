import pandas as pd

from config import CARDS_PATH, SHAP_PATH, SHAP_META_COLUMNS, TEAM_ID


def load_data(
        cards_path=CARDS_PATH,
        shap_path=SHAP_PATH,
        team_id=TEAM_ID,
):
    """Load team cards and their SHAP explanations, joined by EntityId."""
    cards_all = pd.read_csv(cards_path, sep=";")
    shap_all = pd.read_csv(shap_path, sep=";")

    required_cards = {"team", "EntityId", "y_true", "proba", "outcome"}
    required_shap = {"EntityId", "y_true", "proba", "outcome", "base"}
    missing_cards = required_cards - set(cards_all.columns)
    missing_shap = required_shap - set(shap_all.columns)
    if missing_cards:
        raise ValueError(f"В cards_practice.csv отсутствуют колонки: {sorted(missing_cards)}")
    if missing_shap:
        raise ValueError(f"В shap_cards.csv отсутствуют колонки: {sorted(missing_shap)}")

    cards = cards_all.loc[cards_all["team"].eq(team_id)].copy()
    if cards.empty:
        raise ValueError(f"Для team={team_id} карточки не найдены.")

    shap_values = shap_all.loc[shap_all["EntityId"].isin(cards["EntityId"])].copy()
    feature_columns = [
        column for column in shap_all.columns
        if column not in SHAP_META_COLUMNS
    ]

    merged_ids = set(cards["EntityId"])
    shap_ids = set(shap_values["EntityId"])
    missing_ids = merged_ids - shap_ids
    if missing_ids:
        raise ValueError(f"Нет SHAP-объяснений для EntityId: {sorted(missing_ids)}")

    cards = cards.merge(
        shap_values[["EntityId", "base"]],
        on="EntityId",
        how="left",
        validate="one_to_one",
    )
    cards["created"] = pd.to_datetime(cards["created"], errors="coerce", utc=True)
    shap_values[feature_columns] = shap_values[feature_columns].apply(
        pd.to_numeric, errors="coerce"
    ).fillna(0.0)

    cards = cards.sort_values("rank_in_team").reset_index(drop=True)
    shap_values = shap_values.reset_index(drop=True)
    return cards, shap_values, feature_columns
