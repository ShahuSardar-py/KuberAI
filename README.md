# KuberAI

A Bloomberg-terminal-style, agentic finance dashboard for small firms and MSMEs
(starting with software/IT firms). Cashflow, spend and records live in one dashboard
that a multi-agent system keeps extending: for example, it adds a chart when a new
spend category appears.

## Layout

```
KuberAI/
├── .env.example              # copy to .env
├── docker-compose.yml        # postgres + litellm + backend
├── infra/
│   ├── litellm_config.yaml   # LiteLLM model aliases -> Ollama qwen2.5:7b
│   └── postgres/init.sql     # creates the `kuberai` DB
├── frontend/                 # Vite + React + TS terminal dashboard
│   ├── Dockerfile
│   └── src/
│       ├── styles/tokens.css #   design system: light + "terminal mode" dark
│       ├── theme/            #   theme provider (persisted, system-aware)
│       ├── components/       #   TopBar, TickerBar, CommandBar (⌘K), Panel, KpiTile
│       ├── charts/           #   custom SVG: AreaChart, CategoryBars
│       ├── panels/           #   RecordsTable
│       ├── lib/              #   api.ts (-> backend), format.ts (INR, tabular)
│       └── data/mock.ts      #   placeholder figures until the data stage
└── backend/
    ├── Dockerfile
    ├── pyproject.toml        # uv project
    ├── kuberai/
    │   ├── config.py         # settings (KUBER_* env vars)
    │   ├── main.py           # FastAPI app
    │   ├── cli.py            # `kuberai ping | chat | serve`
    │   ├── llm/              # the only place LLMs are called (LiteLLM)
    │   │   ├── models.py     #   role -> model resolution (analyst / fast)
    │   │   └── client.py     #   get_chat_model() for LangGraph, acomplete() raw
    │   ├── agents/           # LangGraph multi-agent system
    │   │   ├── state.py      #   shared graph state
    │   │   ├── supervisor.py #   routes to specialists / FINISH
    │   │   ├── graph.py      #   build_graph()
    │   │   └── specialists/  #   cashflow, spend, records, dashboard
    │   ├── dashboard/        # widget spec schema (agent <-> UI contract)
    │   ├── tools/            # agent tools (later)
    │   ├── db/               # persistence (later)
    │   └── api/routes/       # /health, /api/llm/ping, /api/chat
    └── tests/
```

## Quick start (Docker)

Needs Docker Desktop and Ollama on the host (`ollama pull qwen2.5:7b`).

```bash
cp .env.example .env              # set LITELLM_MASTER_KEY = KUBER_LITELLM_PROXY_KEY
docker compose up -d --build      # postgres :5432, litellm :4000, backend :8000, frontend :3000
docker compose logs -f backend    # follow logs
docker compose down               # stop (add -v to wipe the DB)
```

- **Dashboard UI: http://localhost:3000**
- KuberAI API docs: http://localhost:8000/docs
- LiteLLM console: http://localhost:4000/ui (login `admin` / `LITELLM_MASTER_KEY`)

Backend code is mounted into the container and auto-reloads on save.

## Local dev without Docker (tests, CLI)

```bash
cd backend && uv sync
uv run pytest                     # offline tests, no LLM needed
uv run kuberai ping               # uses the litellm container on :4000
uv run kuberai chat "What's our burn rate?"
```

## LLM access (LiteLLM)

Agents never name a model. They ask for a **role** (`analyst` or `fast`), and config
maps each role to a LiteLLM model string, so switching providers only means changing `.env`.

- **Direct mode** (default): `KUBER_MODEL_ANALYST=anthropic/claude-sonnet-5-5` etc.
  LiteLLM calls the provider itself, using `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / ...
- **Proxy mode** (current setup): the `litellm` container serves the aliases `kuber-analyst`
  and `kuber-fast` (see `infra/litellm_config.yaml`, currently both backed by local Ollama
  `qwen2.5:7b`). To change models, edit that file and run `docker compose restart litellm`.

## The UI

A Bloomberg-terminal-style dashboard: a ticker summary strip, dense panels on a flat
12-column grid, mono tabular figures, and a ⌘K / Ctrl+K command bar that sends questions
through the agent graph (`/api/chat`). Light is the default; the ◐ button toggles dark
"terminal mode".

**Colour rules (kept deliberately strict so finance data stays legible):**
- **Emerald accent** — chrome only: actions, selection, focus, the command bar. Never on data.
- **Green / red** — signed data only (gains/losses, deltas, anomalies), always with a
  `+/-` sign or `▲/▼` arrow, so meaning never rests on colour alone. This keeps the accent
  and the gain-green from ever being confused — they never appear on the same kind of element.
- **Chart series** use a separate categorical palette (blue/orange/violet/magenta/yellow),
  validated for colour-blind separation, with no green, red, or emerald.

Panels show placeholder data (`src/data/mock.ts`) until the data stage; the command bar and
the live backend/LLM status line are already wired to the running backend.

## Frontend dev without Docker

```bash
cd frontend && npm install
npm run dev        # http://localhost:3000, proxies /api to the backend on :8000
npm run build      # type-check + production build
```

## Agent graph

```
START -> supervisor --> cashflow  --+
            ^       --> spend     --+
            |       --> records   --+
            |       --> dashboard --+
            +-----------------------+      supervisor -> FINISH -> END
```

To add a specialist, write a `Specialist` in `agents/specialists/` and add it to
`SPECIALISTS`. The supervisor picks it up automatically.
