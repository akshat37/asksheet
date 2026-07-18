AskSheet

AskSheet turns an uploaded Excel or CSV file and a natural-language request into a Python visualization. Plotly results remain interactive with hover values, series highlighting, zoom, pan, legend filtering, and fullscreen viewing; static fallbacks retain image zoom and pan controls.

Documentation


Application and agent flow — architecture, workbook lifecycle, visualization recovery, local LLM routing, streaming agents, diagrams, and the NDJSON event contract.
Agent pipeline and end-to-end execution — every runtime/LangGraph node, its purpose, input/output, implementation file, streaming logs, and complete UI-to-LLM flow diagrams.
Local LLM performance — GPU backend checks, llama.cpp tuning, warning interpretation, and recommended model sizing.


Workbook analysis

Excel uploads are analyzed as complete workbooks rather than as a single first sheet. AskSheet:


profiles every sheet, column role, missing value, duplicate row, and quality score;
infers one-to-one, one-to-many, many-to-one, and many-to-many relationships from key semantics and overlapping values;
recommends sheet-specific and cross-sheet charts with editable prompts;
lets users switch the active preview sheet without uploading again; and
exposes every sheet to generated Python through the sheets dictionary while keeping the selected sheet available as df.


Relationship detection is heuristic. The UI shows confidence and overlap so users can review the inferred join before generating a chart.

LLM configuration

The AI layer is provider-neutral. It supports:

LLM_PROVIDERDefault modelAPI key variablegeminigemini-3-flashGEMINI_API_KEYopenai / gptgpt-4.1-miniOPENAI_API_KEYanthropic / claudeclaude-sonnet-4-6ANTHROPIC_API_KEYgroqllama-3.3-70b-versatileGROQ_API_KEYdeepseekdeepseek-v4-flashDEEPSEEK_API_KEYdify / diffyaiDify app configurationDIFY_API_KEYopenai_compatibleRequiredLLM_API_KEYlocalLocal model ID or pathOptional

diffyai is accepted as an alias for Dify AI. Dify must be a chat application exposed through its Service API. For self-hosted Dify, set LLM_BASE_URL to its /v1 API root.

Copy .env.example to .env, select a provider, and set its key. You can override the model and endpoint with LLM_MODEL and LLM_BASE_URL. The Settings tab can instead provide per-browser values; choose Server configuration to use only environment variables.

Server configuration is authoritative when a browser-selected provider has no browser API key and that provider is not configured on the server. This avoids stale browser settings accidentally overriding LLM_PROVIDER.
