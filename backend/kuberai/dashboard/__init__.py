"""Dashboard model: the widget specs agents create and the frontend renders.

    schema.py    WidgetSpec / DashboardOp — the agent<->UI contract
    queries.py   DB fetch/insert/deactivate for the `dashboard_widgets` table
    service.py   apply a DashboardOp, auto-propose a widget for a new spend
                 category, resolve a widget's live data for the API response
"""
