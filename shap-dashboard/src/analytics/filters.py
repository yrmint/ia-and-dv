def filter_cards(cards, shap_values, selected_outcomes):
    if not selected_outcomes:
        return cards.copy(), shap_values.copy()

    return (
        cards.loc[
            cards["outcome"].isin(selected_outcomes)
        ].copy(),
        shap_values.loc[
            shap_values["outcome"].isin(selected_outcomes)
        ].copy())
