# BAML vs PydanticAI — Deep-Research Agent Comparison

**Date:** 2026-04-18
**Purpose:** Presentation artifact comparing BAML and PydanticAI by building the same deep-research agent in both, including human-in-the-loop (HITL) and durable execution with Temporal.
**Audience:** Engineers evaluating agent frameworks for production use.

---

## 1. Goal

Build the same research-assistant agent twice — once in BAML, once in PydanticAI — so we can compare the two frameworks honestly across eight dimensions. Both agents share the same tool implementations, the same external contract, and the same durable-execution story via Temporal. What differs is the code that orchestrates the agent loop, defines types and prompts, and handles HITL.

The repo is the primary artifact. The slide deck cherry-picks code snippets and a written comparison document from the repo.

## 2. Use case

A research assistant that answers user questions by combining web search with gated access to an internal document store.

### Tools / actions

| Action | Description | HITL? |
|---|---|---|
| `search_web(query)` | SerpAPI call, returns `[{title, url, snippet}]` | No |
| `query_internal_db(topic)` | Query local SQLite `research.db` for internal docs | **Yes — requires human approval** |
| `think(thought)` | Explicit chain-of-thought step | No |
| `reply_to_user(answer, citations, confidence)` | Terminal action returning structured final answer | No |

### Loop behavior

Agent picks one action per turn based on conversation state and prior tool results, up to `MAX_TURNS` (default: 10) or until `reply_to_user` is chosen. Matches the pattern already used in the author's existing BAML `deepresearch` project.

### Structured output

Final reply:

```
FinalAnswer {
  answer: str
  citations: list[Citation]   # each has source_type (web|internal_db), url_or_doc_id, snippet
  confidence: Literal["high", "medium", "low"]
}
```

### Streaming

Final-answer tokens stream as generated. Both frameworks support this; implementations will expose it.

### Durable execution

The HITL pause on `query_internal_db` must survive process restarts — a human may take minutes, hours, or days to approve. This is where Temporal earns its keep. Both implementations provide a `--temporal` flag to run the agent as a Temporal workflow.

## 3. Comparison dimensions (slide deck structure)

Each dimension gets a deck section with side-by-side code snippets from both frameworks.

1. **Schema & type definition** — `.baml` DSL classes vs Pydantic models.
2. **Prompt authoring** — BAML `prompt #"..."#` template blocks vs PydanticAI `system_prompt` + Python strings.
3. **Tool / function calling** — BAML action-routing pattern (typed union + dispatch) vs PydanticAI `@agent.tool` decorators.
4. **Structured output & parsing resilience** — BAML SAP (Rust, <10ms, partial-JSON-tolerant) vs Pydantic validation + PydanticAI retries.
5. **Streaming** — BAML partial types and stream state vs PydanticAI `agent.run_stream()`.
6. **Testing & prompt iteration DX** — BAML inline `test` blocks + VSCode playground (rendered prompts, token counts, raw output) vs PydanticAI `TestModel` / `FunctionModel` in pytest.
7. **Human-in-the-loop** — BAML: explicit branch in the agent loop you write. PydanticAI: `requires_approval=True` on the tool decorator, deferred-tool resolution API.
8. **Durable execution & observability** — BAML manually wrapped in Temporal (activities call generated BAML client) + BAML tracing vs PydanticAI `pydantic_ai.durable_exec.temporal.TemporalAgent` + Logfire.

**Closing summary slide:** multi-language codegen (BAML wins), Python-ecosystem depth (PydanticAI wins), learning curve, and guidance on when to pick which.

## 4. Repo structure

```
agent_framework/
├── README.md                   # setup: .env, temporal dev server, sqlite seed, run commands
├── .env.example                # OPENAI_API_KEY, SERPAPI_API_KEY
├── pyproject.toml              # shared deps + extras: [baml], [pydantic]
├── data/
│   ├── seed_db.py              # creates research.db from fixtures
│   └── fixtures/
│       └── internal_docs.json  # ~20 fake internal research notes
├── shared/
│   ├── tools.py                # search_web (SerpAPI), query_internal_db (SQLite)
│   └── types.py                # shared constants and light types
│
├── BAML_example/
│   ├── baml_src/
│   │   ├── clients.baml        # OpenAI client config
│   │   ├── types.baml          # Action union, Citation, FinalAnswer
│   │   ├── agent.baml          # Chat function, prompt template
│   │   └── tests.baml          # inline test blocks for each action path
│   ├── baml_client/            # generated (gitignored except readme stub)
│   ├── agent.py                # loop: b.Chat() → dispatch → HITL gate → repeat
│   ├── temporal_workflow.py    # Temporal workflow wrapping the loop
│   └── run.py                  # CLI: plain or --temporal
│
├── pydantic_example/
│   ├── agent.py                # Agent() + @agent.tool + deferred tool for HITL
│   ├── models.py               # Pydantic output schemas
│   ├── temporal_workflow.py    # pydantic_ai.durable_exec.temporal wrapper
│   └── run.py                  # CLI: plain or --temporal
│
├── comparison/
│   ├── COMPARISON.md           # canonical written side-by-side
│   └── snippets/               # extracted snippets referenced from deck
│
└── tests/
    ├── test_shared_tools.py
    ├── test_baml_agent.py      # integration test of the Python agent loop with a mocked BAML client
    └── test_pydantic_agent.py  # TestModel / FunctionModel

# BAML function-level tests live in baml_src/tests.baml and run via `baml-cli test` (also runnable in the playground).
```

### Key structural decisions

- **`shared/tools.py`** — real tool implementations live exactly once. Both agents call the same `search_web` and `query_internal_db` functions, so the comparison is honest: only agent orchestration differs.
- **Two `temporal_workflow.py` files** — both demos runnable with or without Temporal via `--temporal` flag. Audience can see the pause/resume story live when the HITL approval is pending.
- **`comparison/COMPARISON.md`** — canonical written comparison; slides cherry-pick from it.

## 5. Implementation architecture

### BAML

**`baml_src/types.baml`**
- `enum ActionType { SearchWeb, QueryInternalDb, Think, ReplyToUser }`
- Discriminated `Action` union: `SearchWebAction | QueryDbAction | ThinkAction | ReplyAction`, each with its own typed fields (e.g., `QueryDbAction { query string, rationale string }`).
- `class Citation`, `class FinalAnswer`.

**`baml_src/agent.baml`**
- One function: `function Chat(messages: Message[], tool_results: ToolResult[]?) -> Action` — returns the *next action*, not the final answer. Final answer is wrapped in `ReplyToUser`.
- Prompt template pulls in the conversation, prior tool results, and instructs the model to pick one action.

**`baml_src/tests.baml`**
- Inline `test` blocks covering each action path (search, HITL gate proposing a DB query, final answer). Runnable in the VSCode/Cursor playground — a screenshot goes in the deck.

**`agent.py`** — the agent loop:
```
while not done and turn < MAX_TURNS:
    action = b.Chat(messages, tool_results)
    match action:
        SearchWeb        → shared.search_web, append result
        QueryInternalDb  → HITL: print proposal, wait for approve/reject/edit,
                           then shared.query_internal_db
        Think            → append thought, continue
        ReplyToUser      → done, return FinalAnswer
```

The HITL branch is an explicit `input()` call (or queue read when running under Temporal). The framework does not help; that is the point — the explicitness is what the deck shows.

**`temporal_workflow.py`** — wraps the loop as a Temporal workflow. Each `b.Chat()` call and each tool call becomes an activity. The HITL pause uses `workflow.wait_condition` on a signal; a human sends a signal to approve.

### PydanticAI

**`models.py`** — `FinalAnswer`, `Citation` — same shape as BAML's types. No action union needed; the framework handles dispatch.

**`agent.py`**
```python
agent = Agent(
    "openai:gpt-4o",
    output_type=FinalAnswer,
    system_prompt=...,
)

@agent.tool
def search_web(ctx, query: str) -> list[SearchResult]: ...

@agent.tool(requires_approval=True)   # HITL built-in
def query_internal_db(ctx, topic: str) -> list[InternalDoc]: ...
```

No explicit loop. `agent.run()` handles the tool-calling loop internally. HITL is declarative: framework pauses, surfaces a `DeferredToolCall`, caller resolves it, `agent.run()` continues with the resolution.

**`temporal_workflow.py`** — uses `pydantic_ai.durable_exec.temporal.TemporalAgent(agent)`. The library automatically splits model requests and tool calls into activities.

### What the contrast reveals

- **BAML** — you own the loop. More code, but everything is explicit and visible. Easier to drop into any language.
- **PydanticAI** — the framework owns the loop. Less code; HITL is a decorator flag; Temporal integration is one class wrap. Python-only.
- Same external behavior. Very different code shape. That is the story.

## 6. Data / fixtures

`data/fixtures/internal_docs.json` contains ~20 fake internal research notes covering a few coherent topics (e.g., internal product launch plans, competitor analyses, customer research). Enough diversity that realistic queries return non-empty results; small enough to read in full.

`data/seed_db.py` reads the fixture and populates `research.db` (SQLite) with a `documents` table: `id, title, topic, body, created_at`. Idempotent — re-running drops and re-creates.

README includes the exact commands to install deps, set env vars, seed the DB, and run either agent with or without Temporal.

## 7. Out of scope

- `fetch_url` action (considered and cut — does not add a unique comparison dimension).
- Multi-user / concurrent agent runs.
- Authentication, rate limiting, production monitoring.
- Frontend / UI. CLI only.
- Model providers beyond OpenAI. Both frameworks support more; the comparison story does not depend on demonstrating them.

## 8. Success criteria

- Running the BAML agent and the PydanticAI agent on the same question produces comparable answers with valid citations and correct confidence levels.
- `query_internal_db` demonstrably pauses for human approval in both agents. When `--temporal` is used, the pause survives a process restart in both.
- BAML playground tests run and render prompts inline (verified via screenshot in the deck).
- PydanticAI tests pass in pytest using `TestModel` / `FunctionModel`.
- `comparison/COMPARISON.md` covers all eight dimensions with code snippets from this repo.
- README allows a fresh clone to be running end-to-end within ~10 minutes (excluding API-key signup).
