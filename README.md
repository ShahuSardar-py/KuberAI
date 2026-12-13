# KuberAI

**A Bloomberg-terminal-style finance dashboard for small businesses — run by AI agents.**

Most small businesses and MSMEs track cash, spend, invoices and bills across a mess of
spreadsheets, bank statements and a bookkeeper's memory. KuberAI puts all of it on one
live screen — styled like the dense, data-rich terminals used on trading desks — and
keeps that screen current using a team of AI agents instead of manual dashboard-building.

The agents don't just answer questions. They act on the data: when a new kind of expense
shows up in your books, the dashboard agent adds a chart for it on its own. Ask "why did
cloud spend jump?" and a specialist agent built for spend analysis answers using your
actual numbers, not a generic chatbot guess.

## Why a "Bloomberg terminal" for MSMEs?

Bloomberg terminals pack enormous amounts of financial data into one dense, fast,
keyboard-driven screen for professional traders — no scrolling through five separate
apps to see what's happening with your money right now. KuberAI brings that same idea
to a small business owner: one screen for cash, spend, receivables and records, built
for speed and density rather than slideshow-style dashboards, with a command bar
(`Ctrl+K`) to just ask for what you need instead of hunting through menus.

## What's in here today

- **Live dashboard** — cash position, burn rate, runway, spend by category, receivables
  aging, and alerts, all on one screen. Light theme by default, with a dark "terminal
  mode" for power users.
- **Multi-agent backend** — a supervisor agent routes each question to the right
  specialist (cashflow, spend, records, or dashboard-building), built on LangGraph.
- **CSV/XLSX ingestion** — download a ready-made template, upload any spreadsheet export
  and have its columns auto-mapped to KuberAI's format, fix anything that doesn't
  validate right in the preview table, then bring it into the platform.
- **Any LLM, swappable** — all model calls go through [LiteLLM](https://www.litellm.ai/),
  so the AI backing KuberAI can be a local open-source model or a hosted one, picked per
  task, without changing any code.

This is an early-stage, actively evolving project — more of the agent-driven,
self-extending behavior is still being built.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| AI agents | LangGraph (multi-agent orchestration) |
| LLM access | LiteLLM (works with any model/provider) |
| Database | PostgreSQL |
| Infra | Docker Compose |

## Getting started

Requires [Docker Desktop](https://www.docker.com/products/docker-desktop/) and a local
or hosted LLM you can point LiteLLM at (the default setup expects
[Ollama](https://ollama.com/) running on your machine).

```bash
git clone <this-repo>
cd KuberAI
cp .env.example .env      # fill in your LLM settings — see the file for options
docker compose up -d --build
```

Then open:

- **Dashboard:** http://localhost:3000
- **API docs:** http://localhost:8000/docs
- **LiteLLM console:** http://localhost:4000/ui

```bash
docker compose logs -f backend   # follow logs
docker compose down              # stop everything (add -v to also wipe the database)
```

### Developing without Docker

```bash
# backend
cd backend && uv sync && uv run pytest

# frontend
cd frontend && npm install && npm run dev
```

## Project layout

```
KuberAI/
├── frontend/      # React dashboard — charts, command bar, ingestion wizard
├── backend/       # FastAPI app, the LangGraph agent system, and the ingestion pipeline
├── infra/         # LiteLLM and Postgres configuration
└── docker-compose.yml
```

## License

Not yet decided.
