def toggle_filters(state):
    state.filters_open = not state.filters_open


def refresh_dashboard(state):
    state.filters_open = False


def reset_filters(state):
    state.filters_open = False
