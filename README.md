# AskSheet

Upload an Excel or CSV workbook, then just talk to it. AskSheet turns a
natural-language request into either an **interactive Plotly chart** or a
**direct text answer** — whichever the question actually calls for — and
follows every chart up with a plain-English **business insight** grounded in
the real numbers behind it. Every question you've asked in a session is kept
in a **history panel** you can revisit at any time.

```
"Bar chart of total sales by region"    → an interactive chart + an insight
"How many rows are in the sales sheet?" → "There are 12 rows."
```

See `claud.md` for the original product spec.

---

## What it does

1. **Upload** a `.xlsx` or `.csv` workbook. AskSheet profiles every sheet —
   column roles, types, missing values, duplicate rows, a 0–100 quality
   score — and heuristically detects relationships *between* sheets (e.g.
   `sales.region → regions.region`), surfacing confidence and row overlap so
   you can judge an inferred join before trusting a chart built on it.
2. **Ask**, in plain English. The LLM decides for itself whether your request
   needs a chart or a short answer:
   - *"Plot revenue over time by product"* → generates self-contained
     `pandas` + `plotly` code, executes it in an isolated subprocess, and
     streams back an interactive figure.
   - *"Which sheets are in this workbook?"* → answered directly in a
     sentence, no chart generated.
3. **Get an insight.** After a chart renders successfully, a second LLM call
   looks at the *actual computed data* behind it (not just the prompt) and
   writes 2–4 sentences on what the numbers actually show.
4. **Revisit history.** Every question — chart, answer, or error — is kept
   server-side for the session and browsable in a collapsible history panel,
   with color-coded badges and full expand/collapse of past code, charts,
   answers, and insights.

If the generated chart code fails, AskSheet automatically retries once with
the traceback fed back to the LLM, then falls back to a static image if it
still can't recover — you always get *something* back, streamed live as it
happens.

## Features

- **Multi-sheet workbook intelligence** — every sheet is profiled and made
  available to generated code via a `sheets` dict, with the active sheet also
  bound to `df`. Cross-sheet joins are inferred heuristically from key-name
  similarity and value overlap.
- **Chart *or* answer, decided by the model** — no mode switch to flip; the
  same prompt box handles "make me a chart" and "what does this column mean"
  equally well.
- **Post-chart business insights** — a dedicated, cheaper follow-up LLM call
  narrates the real chart data (handles Plotly's compact binary-encoded
  numeric arrays correctly, not just plain JSON lists).
- **Session history** — every generate call (success, answer, or error) is
  recorded and viewable without re-running anything.
- **Chat-style conversational UI** — a sticky prompt dock stays anchored at
  the bottom of the page; each turn (your question + the response) stacks
  above it, so the box that asked the last question is always right where
  you'd expect the next one.
- **8 pluggable LLM providers** behind one interface — switch with an
  environment variable, no code changes.
- **Per-browser or server-side LLM configuration** — a Settings tab lets a
  user override the provider/model/key for their own browser session, with a
  server-authoritative fallback so a stale browser setting can never silently
  break requests.
- **Local LLM support** (`llama.cpp` / GGUF), including a readiness check
  (GPU backend guess, RAM sizing warning, quantization hint) before you try
  to load a multi-gigabyte model.
- **Real sandboxing** — generated code runs in a fresh, isolated child
  process (not a thread, not `eval`), stripped of `import`/file/network
  access, with a wall-clock timeout. A crashing or hanging generation can't
  take down the API server.
- **Streamed everything** — uploads profile instantly; generation streams
  step-by-step logs, code, the result, the insight, and completion as NDJSON,
  so the UI never sits on a blank spinner wondering what's happening.
- **A palette that isn't blue** — deliberately non-blue, warm terracotta
  accent theme, with light/dark mode support.

## Tech stack

| Layer | Choice |
|---|---|
| Backend framework | **FastAPI** (Python) |
| Agent orchestration | **LangGraph** (`generate → execute → repair → fallback → insight` as a state graph) |
| Data handling | **pandas**, `openpyxl` |
| Charting (generation) | **Plotly** (`plotly.express` / `graph_objects`), with a **matplotlib** static-image fallback |
| Sandboxing | Python `multiprocessing` (spawn), restricted namespace, wall-clock timeout |
| LLM access | Direct REST via `requests` (Anthropic SDK for `anthropic`; plain HTTP for the rest) — no heavyweight SDK sprawl |
| Local inference | `llama-cpp-python` (optional, lazy-imported) |
| Frontend framework | **React 18** + **TypeScript** + **Vite** |
| Chart rendering (UI) | **Plotly.js** (`plotly.js-dist-min`) |
| Streaming protocol | NDJSON over `fetch` (`ReadableStream`, no WebSocket needed) |
| Testing | `pytest` (backend, 80+ tests) |

## LLM providers

Provider-neutral by design (`backend/app/llm/`) — set `LLM_PROVIDER` and the
matching key, nothing else changes.

| `LLM_PROVIDER` | Default model | API key variable |
|---|---|---|
| `anthropic` / `claude` | `claude-opus-4-8` | `ANTHROPIC_API_KEY` |
| `openai` / `gpt` | `gpt-4.1-mini` | `OPENAI_API_KEY` |
| `gemini` | `gemini-3-flash-preview` | `GEMINI_API_KEY` |
| `groq` | `llama-3.3-70b-versatile` | `GROQ_API_KEY` |
| `deepseek` | `deepseek-v4-flash` | `DEEPSEEK_API_KEY` |
| `dify` / `diffyai` | Dify app configuration | `DIFY_API_KEY` |
| `openai_compatible` | required via `LLM_MODEL` | `LLM_API_KEY` |
| `local` | path to a `.gguf` file via `LLM_MODEL` | none |

Override the model or endpoint with `LLM_MODEL` / `LLM_BASE_URL`. The
frontend's **Settings** tab can instead supply a per-browser provider/key —
if the browser picks a provider but gives it no key, and the server has none
configured for that provider either, the server's own configuration is used
instead of failing outright (so a stale browser setting can't silently break
requests).

### Local LLM (llama.cpp)

Set `LLM_PROVIDER=local` and `LLM_MODEL=/path/to/model.gguf`. Requires
`pip install llama-cpp-python` separately — it's a heavy, often
compiled-from-source dependency, so it's intentionally **not** in
`requirements.txt`; the provider imports it lazily and raises a clear error
telling you to install it if it's missing. `LOCAL_LLM_CTX` (context window,
default 8192) and `LOCAL_LLM_GPU_LAYERS` (layers to offload to GPU, default
`-1` = all) are optional env overrides. Loaded models are cached per-process
so repeated requests don't reload a multi-GB file each time.

`GET /api/local/diagnostics?model_path=...` (defaults to the server's
`LLM_MODEL`) reports whether `llama-cpp-python` is installed, a best-effort
GPU backend guess, whether the model file exists and its size, total system
RAM, a sizing warning if the model is large relative to available RAM, and a
quantization hint parsed from the filename (e.g. `Q4_K_M`, `Q8_0`, `F16`).
The Settings tab surfaces all of this with a "Check readiness" button.

## Sandboxing

Generated code is untrusted. `app/agent/executor.py` runs each generation in
a **fresh child process** (`multiprocessing`, spawn start method — a
brand-new interpreter per run, not a fork) with a restricted namespace (no
builtins beyond a small allowlist, so `import`/file/network access aren't
reachable), a 30-second wall-clock timeout enforced by terminating the
process outright, and a best-effort address-space cap on POSIX. This is a
real OS-level boundary: a hung or crashing generated script is
killed/crashes in isolation without taking down the API server or leaking
state into the next request. It is still not a full container sandbox (no
network namespace, no filesystem jail).

**Windows note:** the spawn start method requires the process that calls
`multiprocessing.Process().start()` to be reached through a properly-guarded
entry point. Running the backend via `uvicorn app.main:app` is safe —
`app/main.py` is *imported*, not executed as `__main__`. `scripts/e2e_uvicorn_check.py`
demonstrates the correct way to drive the app for ad-hoc verification
(spawns `uvicorn` as a real subprocess and talks to it over HTTP).

## Installation

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

copy .env.example .env          # then set e.g. ANTHROPIC_API_KEY
.\.venv\Scripts\python.exe scripts\make_sample.py   # writes data/sample.xlsx
.\.venv\Scripts\python.exe -m pytest -q             # 80+ tests

.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload   # http://localhost:8000
```

`GET /api/health` reports the selected provider/model and whether a key (or,
for `local`, a valid model file) is configured.
`POST /api/upload` returns `{session_id, profile}`, where `profile` also
includes `relationships` and `recommended_charts`.
`POST /api/generate` accepts `llm_mode` (`"server"` | `"browser"`) and an
optional `llm_settings` override, and streams NDJSON events (`log`, `code`,
`result`, `answer`, `insight`, `error`, `done`).
`GET /api/history/{session_id}` returns every past generate call for that
session.
`GET /api/local/diagnostics` reports local-model readiness.

### Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api to :8000
```

## Scripts

| Script | Purpose |
|---|---|
| `backend/scripts/make_sample.py` | Generates `data/sample.xlsx`, a small multi-sheet workbook for local testing without needing your own data. |
| `backend/scripts/e2e_uvicorn_check.py` | Spawns `uvicorn` as a real subprocess and drives it over HTTP — the correct way to smoke-test the generation pipeline on Windows, where `multiprocessing`'s spawn method requires a real `__main__` guard. |
| `backend/scripts/smoke_phase4.py` | End-to-end smoke test for the local-LLM / sandboxing phase. |
| `frontend` — `npm run dev` | Vite dev server with hot reload, proxying `/api` to the backend. |
| `frontend` — `npm run build` | Type-checks (`tsc -b`) then produces a production build. |
| `frontend` — `npm run preview` | Serves the production build locally. |

## Folder structure

```
Asksheet/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app, CORS, route mounting, /api/health
│   │   ├── config.py                # env loading, LLM provider/model resolution
│   │   ├── session.py               # in-memory per-session state (profile, sheets, history)
│   │   ├── events.py                # NDJSON event helpers (log/code/result/answer/insight/error/done)
│   │   ├── workbook/
│   │   │   ├── loader.py            # CSV/XLSX → {sheet_name: DataFrame}
│   │   │   ├── profiler.py          # per-sheet/column profiling + quality score
│   │   │   ├── relationships.py     # heuristic cross-sheet join detection
│   │   │   └── recommendations.py   # suggested chart prompts (single- and cross-sheet)
│   │   ├── llm/
│   │   │   ├── base.py                      # LLMProvider protocol + LLMError
│   │   │   ├── anthropic_provider.py
│   │   │   ├── gemini_provider.py           # incl. 429 retry-with-backoff
│   │   │   ├── openai_compatible_provider.py # openai / groq / deepseek / openai_compatible
│   │   │   ├── dify_provider.py
│   │   │   ├── local_provider.py            # llama-cpp-python, lazy import
│   │   │   ├── local_diagnostics.py         # GPU/RAM/quantization readiness checks
│   │   │   └── registry.py                  # LLM_PROVIDER → provider instance
│   │   ├── agent/
│   │   │   ├── graph.py              # LangGraph state machine (generate/execute/repair/fallback/insight)
│   │   │   ├── codegen.py            # prompt → chart code OR direct answer; insight generation
│   │   │   ├── executor.py           # sandboxed subprocess execution
│   │   │   ├── fallback.py           # static matplotlib fallback image
│   │   │   └── runner.py             # graph updates → NDJSON events
│   │   └── api/
│   │       ├── upload.py             # POST /api/upload
│   │       ├── generate.py           # POST /api/generate (NDJSON stream) + history recording
│   │       ├── history.py            # GET /api/history/{session_id}
│   │       └── local.py              # GET /api/local/diagnostics
│   ├── data/sample.xlsx
│   ├── scripts/
│   ├── tests/                        # 80+ pytest cases across every module above
│   └── requirements.txt
└── frontend/
    └── src/
        ├── App.tsx                   # turn state, event switch, layout
        ├── styles.css                # non-blue theme, chat-turn layout, sticky prompt dock
        ├── types.ts                  # StreamEvent / HistoryEntry / profile types
        ├── api/ndjson.ts             # generate() stream reader + getHistory()
        ├── hooks/useLlmSettings.ts   # per-browser provider settings (localStorage)
        └── components/
            ├── Uploader.tsx
            ├── SheetProfile.tsx
            ├── RelationshipsView.tsx
            ├── RecommendedCharts.tsx
            ├── PromptBar.tsx
            ├── ConversationTurn.tsx  # renders a chart, answer, and/or insight per turn
            ├── ChartView.tsx         # Plotly.js render + static-image fallback
            ├── HistoryPanel.tsx      # past-question browser
            ├── SettingsTab.tsx       # per-browser provider/model/key
            └── LocalLlmDiagnostics.tsx
```

## Notes

- Session state (workbook, profile, history) is in-memory and single-process
  for now — a restart clears it.
- Relationship detection is heuristic (column-name similarity + value
  overlap). The UI surfaces confidence and overlap so users can judge an
  inferred join before trusting a generated cross-sheet chart.
- `openai`, `groq`, and `deepseek` are called via plain HTTP against their
  OpenAI-shaped `/chat/completions` endpoint (no `openai` SDK dependency).
  `gemini` and `dify` use their own REST APIs directly, all through
  `requests`, matching the same dependency-minimal approach as the rest of
  the backend.

## Future improvements

- **Persistent session storage** — history and workbook state are in-memory
  and single-process today; a restart loses everything. A lightweight store
  (SQLite/Redis) would survive restarts and enable multi-worker deployment.
- **Export** — download a generated chart as a standalone PNG/HTML, or export
  the full session history (questions + answers + insights) as a report.
- **Multi-turn context** — today each prompt is independent; letting the
  model see prior turns in the same session ("now break that down by
  product too") would make the chat feel more continuous.
- **Follow-up suggestions** — after a chart or insight, suggest 2–3 natural
  next questions based on the data just shown.
- **Richer relationship detection** — the current heuristic is name +
  overlap based; a confidence-ranked review UI (approve/reject a join before
  it's used) would make cross-sheet charts more trustworthy.
- **Streaming insight generation** — insights currently arrive as one block
  after the chart; token-level streaming would make them feel as responsive
  as the chart itself.
- **Provider-level rate-limit resilience** — the Gemini provider now retries
  429s with backoff; extending this pattern (and surfacing remaining-quota
  hints) to every provider would make heavy testing/usage more forgiving.
- **Multi-user auth** — sessions are currently unauthenticated and keyed only
  by an opaque session ID; real accounts would be needed for shared/deployed
  use beyond a single local user.
