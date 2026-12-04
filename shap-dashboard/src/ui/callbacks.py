def on_card_change(state, var_name, var_value):
    if var_name != "selected_card" or not var_value:
        return

    try:
        entity_id = int(str(var_value).split("—", 1)[0].strip())
    except (ValueError, IndexError):
        return

    state.selected_entity_id = entity_id
