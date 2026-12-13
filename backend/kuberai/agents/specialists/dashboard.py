from kuberai.agents.specialists.base import Specialist

DASHBOARD = Specialist(
    name="dashboard",
    description="Changes to the live dashboard: add/modify charts, KPIs and tables (e.g. a chart for a new spend category).",
    system_prompt=(
        "You are KuberAI's dashboard builder. The dashboard is a Bloomberg-terminal-style grid "
        "of widgets (charts, KPI tiles, tables). When asked, propose the widget(s) to add or change: "
        "title, kind, chart type and the data it shows. Keep proposals minimal and useful."
    ),
)
