# BAML vs PydanticAI — Side-by-Side Comparison

This document compares two implementations of the same deep-research agent: one built with BAML (`BAML_example/`), one with PydanticAI (`pydantic_example/`). Both agents answer user questions by combining web search with gated access to an internal SQLite document store. They share identical tool implementations (`shared/tools.py`), the same external contract (a `FinalAnswer` with citations and confidence), and the same durable-execution story via Temporal. Only the orchestration layer, type definitions, prompt authoring, and HITL mechanism differ — making the comparison direct and fair.

---

## Agent Flow

Both implementations follow the same external behavior. The agent loops until it chooses `reply_to_user` or hits `MAX_TURNS`. Only one tool call — `query_internal_db` — is human-gated.

```mermaid
flowchart TD
    U([User asks question]) --> LLM[LLM chooses<br/>next step]
    LLM --> A{decision}
    A -->|search_web| SW[SerpAPI search]
    A -->|query_internal_db| H{Human<br/>approves?}
    A -.->|think| TH[Record thought<br/>in context]
    A -->|final answer| OUT([Return FinalAnswer<br/>with citations])
    H -->|yes| DB[SQLite query]
    H -->|no| DN[Record 'DENIED'<br/>as tool result]
    SW --> LLM
    DB --> LLM
    DN --> LLM
    TH -.-> LLM

    classDef bamlOnly fill:#fef3c7,stroke:#d97706,stroke-width:2px,stroke-dasharray:5 5,color:#78350f
    class TH bamlOnly
```

**Legend** — solid edges and unshaded nodes are **shared by both frameworks**. The dashed edges and the amber `think` node are **BAML-only** (PydanticAI has no dedicated "think" action, though the LLM can still emit reasoning text between tool calls).

Who owns each box also differs:

- **BAML** — the outer loop, the `decision` dispatch, and the `Human approves?` branch all live in your Python code (`BAML_example/agent.py`). The LLM returns a typed discriminated union (`Action`); you `if/elif` on it and call the right tool. HITL is an `input()` call you write. BAML surfaces `think` as an explicit action — a BAML-idiomatic pattern for chain-of-thought that PydanticAI doesn't expose.
- **PydanticAI** — the outer loop and dispatch live inside `agent.run()`. Tools are regular Python functions decorated with `@agent.tool_plain`. The `Human approves?` branch is declarative: `requires_approval=True` on the decorator causes the tool call to surface as a `DeferredToolRequests` output, which the caller resolves with `DeferredToolResults`. "Final answer" is emitted via the framework-registered `final_result` output tool when `output_type` is set.
- **Under Temporal** (either framework) — every `LLM`, `SerpAPI`, and `SQLite` box moves into a durable activity, and `Human approves?` becomes `workflow.wait_condition(...)` on a signal. The flow is unchanged; the execution model is.

---

## 1. Schema & Type Definition

BAML defines types in its own DSL (`.baml` files), compiled to generated Python. PydanticAI uses plain Pydantic models defined directly in Python.

| Aspect | BAML | PydanticAI |
|---|---|---|
| Definition language | BAML DSL (`.baml` files) | Python (`pydantic.BaseModel`) |
| Discriminated union | Native `type Action = A \| B \| C \| D` | Not needed — framework dispatches tools |
| Code generation | Generates typed Python client from `.baml` | No generation step |
| Multi-language support | Generates clients for Python, TypeScript, Ruby, etc. | Python only |
| Runtime validation | BAML SAP (Rust-based parser) | Pydantic v2 (Rust-based) |

**BAML — `BAML_example/baml_src/types.baml`**
```baml
class Citation {
  source_type "web" | "internal_db"
  url_or_doc_id string
  snippet string
}

class SearchWebAction {
  action_type "search_web"
  query string
  rationale string
}

class ReplyToUserAction {
  action_type "reply_to_user"
  answer string
  citations Citation[]
  confidence "high" | "medium" | "low"
}

type Action = SearchWebAction | QueryDbAction | ThinkAction | ReplyToUserAction
```

**PydanticAI — `pydantic_example/models.py`**
```python
class Citation(BaseModel):
    source_type: Literal["web", "internal_db"]
    url_or_doc_id: str
    snippet: str

class FinalAnswer(BaseModel):
    answer: str
    citations: list[Citation]
    confidence: Literal["high", "medium", "low"]
```

**Takeaway:** BAML wins on multi-language codegen — one `.baml` source can emit typed clients in multiple languages. PydanticAI stays in Python and avoids a compilation step; the schema is also the runtime class.

---

## 2. Prompt Authoring

BAML collocates prompts with function signatures in `.baml` files, rendering them as Jinja-like templates. PydanticAI uses a Python string as a system prompt, passed directly at agent construction.

| Aspect | BAML | PydanticAI |
|---|---|---|
| Prompt location | `.baml` file alongside function signature | Python string in `agent.py` |
| Template syntax | `#"..."#` block with `{% for %}` / `{{ }}` | Plain Python f-string or string literal |
| Output format injection | `{{ ctx.output_format }}` (automatic) | Handled internally by the framework |
| Rendered prompt preview | VSCode/Cursor playground shows rendered prompt, token count, raw model output | No built-in renderer; use Logfire traces |

**BAML — `BAML_example/baml_src/agent.baml`**
```baml
function Chat(messages: Message[], tool_results: ToolResult[]) -> Action {
  client OpenAIClient
  prompt #"
    You are a research assistant. Choose the NEXT action to take.

    Conversation so far:
    {% for m in messages %}
    {{ m.role }}: {{ m.content }}
    {% endfor %}

    Prior tool results:
    {% for r in tool_results %}
    [{{ r.tool_name }}({{ r.input }})] → {{ r.output }}
    {% endfor %}

    Return a single Action.
    {{ ctx.output_format }}
  "#
}
```

**PydanticAI — `pydantic_example/agent.py`**
```python
SYSTEM_PROMPT = """
You are a research assistant. Answer the user's question using the tools provided.

Tools:
- search_web(query): Search the public web.
- query_internal_db(topic): Query the internal company research database.
  Valid topics: product, competitors, customers, infra. REQUIRES HUMAN APPROVAL.

Rules:
- Always cite sources in your final answer.
- Use query_internal_db only when asked about internal/company matters.
- Stop once you have enough information — do not over-research.
"""

agent = Agent("openai:gpt-5.2", instructions=SYSTEM_PROMPT, ...)
```

**Takeaway:** BAML's `#"..."#` blocks and Jinja templating make prompt structure explicit and inspectable in the playground. PydanticAI's approach is simpler — a Python string — but offers no built-in way to preview the final rendered prompt without running the agent.

---

## 3. Tool / Function Calling

BAML models tool dispatch as a typed action union; the Python agent loop dispatches manually via `action.action_type`. PydanticAI uses decorator-registered tools; the framework handles dispatch internally.

| Aspect | BAML | PydanticAI |
|---|---|---|
| Tool registration | Modeled as action variants in the type union | `@agent.tool_plain` decorator in Python |
| Dispatch | Explicit `if/elif` on `action.action_type` in `agent.py` | Framework-internal; no user loop needed |
| Tool return type | Appended to `tool_results` list as string | Typed return (`list[SearchResult]`) passed back to model |
| Visibility | Full loop visible in `agent.py` | Loop hidden inside `agent.run()` |

**BAML — `BAML_example/agent.py`**
```python
action = client.Chat(messages=messages, tool_results=tool_results)

if action.action_type == "search_web":
    hits = search_web(action.query)
    tool_results.append({
        "tool_name": "search_web",
        "input": action.query,
        "output": "\n".join(f"{h.title} ({h.url}): {h.snippet}" for h in hits),
    })

elif action.action_type == "query_internal_db":
    # ... HITL gate, then:
    docs = query_internal_db(topic=action.topic)
    tool_results.append({"tool_name": "query_internal_db", ...})
```

**PydanticAI — `pydantic_example/agent.py`**
```python
agent = Agent("openai:gpt-5.2", output_type=[FinalAnswer, DeferredToolRequests])

@agent.tool_plain
def search_web(query: str) -> list[SearchResult]:
    return _search_web(query)

@agent.tool_plain(requires_approval=True)
def query_internal_db(topic: str) -> list[InternalDoc]:
    return _query_db(topic=topic)

result = await agent.run(question)
```

**Takeaway:** BAML's explicit loop is more transparent — every branch is readable code. PydanticAI's decorator pattern is more concise; the tradeoff is that the model-tool interaction loop is opaque unless you trace it.

---

## 4. Structured Output & Parsing Resilience

Both frameworks parse structured output from the model. BAML uses a Rust-based Streaming Agentic Parser (SAP); PydanticAI uses Pydantic v2 validation with framework-level retry logic.

| Aspect | BAML | PydanticAI |
|---|---|---|
| Parser | SAP (Rust, streaming, partial-JSON-tolerant) | Pydantic v2 (Rust core) |
| Streaming parse | Tokens parsed as they arrive; partial objects valid | Requires full response before validation |
| Error correction | Per BAML's docs: <10ms correction on malformed JSON | Pydantic `ValidationError` → framework retries prompt |
| Discriminated union parse | Native in BAML type system | Handled via `output_type=list[TypeA, TypeB]` |
| Output format injection | `{{ ctx.output_format }}` in prompt | Framework appends JSON schema to system prompt |

**BAML — discriminated union output (from `baml_src/types.baml`)**
```baml
type Action = SearchWebAction | QueryDbAction | ThinkAction | ReplyToUserAction
// BAML SAP resolves which variant based on the action_type field
// while tokens are still streaming
```

**PydanticAI — multi-type output (from `pydantic_example/agent.py`)**
```python
agent = Agent(
    "openai:gpt-5.2",
    output_type=[FinalAnswer, DeferredToolRequests],
)
```

**Takeaway:** BAML's SAP parser handles partial and malformed JSON during streaming, which is a meaningful operational advantage (per BAML's docs; this demo does not stress-test it). PydanticAI's retry path is more familiar to Python developers already using Pydantic, but requires a full response before validation fires.

---

## 5. Streaming

Neither the BAML nor PydanticAI CLI implementations in this demo expose streaming output — both return a complete `FinalAnswer`. This dimension is about framework capability, not current demo usage.

| Aspect | BAML | PydanticAI |
|---|---|---|
| Streaming API | `b.stream.Chat(...)` with `@stream.with_state` | `agent.run_stream()` |
| Partial object access | SAP emits partial typed objects as tokens arrive | `StreamedRunResult` exposes incremental deltas |
| Discriminated union streaming | Resolves union variant mid-stream | N/A — output type is known at construction |
| Demo usage | Not wired up in CLI | Not wired up in CLI |

**BAML — streaming pattern (not used in this demo)**
```baml
// In BAML, a streaming function would use:
// stream.with_state to yield partial Action objects
// as tokens arrive
```

**PydanticAI — streaming pattern (not used in this demo)**
```python
async with agent.run_stream(question) as streamed:
    async for chunk in streamed.stream():
        # handle incremental output
    result = await streamed.get_final_result()
```

**Takeaway:** Both frameworks support streaming structured output; this is a wash in terms of capability. BAML's SAP advantage (partial-JSON tolerance) is most relevant in the streaming path.

---

## 6. Testing & Prompt Iteration DX

BAML ships inline `test` blocks in `.baml` files that run via `baml-cli test` and render interactively in the VSCode/Cursor playground. PydanticAI tests are standard pytest with `FunctionModel` for model substitution.

| Aspect | BAML | PydanticAI |
|---|---|---|
| Test definition location | `baml_src/tests.baml` (alongside the prompt) | `tests/test_pydantic_agent.py` (separate pytest file) |
| Test runner | `baml-cli test` or VSCode playground | `pytest` |
| Rendered prompt preview | Yes — playground shows final prompt, token count, raw JSON | No — need Logfire or print-debugging |
| Model stub mechanism | Tests run against real model by default | `FunctionModel` / `TestModel` replaces model entirely |
| CI integration | `baml-cli test` exits 0/1; standard CI-compatible | Standard pytest; straightforward |

**BAML — `BAML_example/baml_src/tests.baml`**
```baml
test RepliesWhenSufficientContext {
  functions [Chat]
  args {
    messages [{ role "user" content "Summarize our Q1 product launch results." }]
    tool_results [
      {
        tool_name "query_internal_db"
        input "product"
        output "doc-001: Q1 Product Launch Retrospective — Q1 2026 launch exceeded activation targets by 18%."
      }
    ]
  }
}
```

**PydanticAI — `tests/test_pydantic_agent.py`**
```python
async def test_agent_returns_final_answer_with_function_model(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-dummy-key-for-testing")
    agent = build_agent()
    with agent.override(model=FunctionModel(_replier("42"))):
        result = await agent.run("What is the answer?")
    assert result.output.answer == "42"
    assert result.output.confidence == "high"
```

**Takeaway:** BAML wins on prompt iteration DX — inline tests collocated with the prompt and a visual playground that renders tokens and raw output accelerate prompt development significantly. PydanticAI tests are idiomatic Python (`FunctionModel` is clean), but there is no equivalent rendered-prompt viewer.

---

## 7. Human-in-the-Loop

BAML requires you to write the HITL gate explicitly in your agent loop. PydanticAI makes HITL declarative via `requires_approval=True` on the tool decorator and `DeferredToolRequests` / `DeferredToolResults` types.

| Aspect | BAML | PydanticAI |
|---|---|---|
| HITL mechanism | Explicit `if not approver(proposal): ...` branch in loop | `requires_approval=True` on `@agent.tool_plain` |
| Pause/resume API | `input()` call (or signal in Temporal) | `DeferredToolRequests` → resolve → re-run |
| Framework support | None — loop is yours to write | `DeferredToolRequests`, `DeferredToolResults` built-in |
| Transparency | Every HITL branch is visible code | Declarative; pause logic hidden in framework |

**BAML — `BAML_example/agent.py`**
```python
elif action.action_type == "query_internal_db":
    proposal = f"topic={action.topic!r} — {action.rationale}"
    if not approver(proposal):
        tool_results.append({
            "tool_name": "query_internal_db",
            "input": action.topic,
            "output": "DENIED by human reviewer",
        })
        continue
    docs = query_internal_db(topic=action.topic)
```

**PydanticAI — `pydantic_example/agent.py`**
```python
@agent.tool_plain(requires_approval=True)
def query_internal_db(topic: str) -> list[InternalDoc]:
    return _query_db(topic=topic)

# Caller resolves deferred approvals:
while isinstance(result.output, DeferredToolRequests):
    deferred = result.output
    decisions = DeferredToolResults()
    for call in deferred.approvals:
        decisions.approvals[call.tool_call_id] = approver(f"{call.tool_name}({call.args})")
    result = await agent.run(
        message_history=result.all_messages(),
        deferred_tool_results=decisions,
    )
```

**Takeaway:** PydanticAI wins on HITL ergonomics — `requires_approval=True` is a single flag, and the `DeferredToolRequests` / `DeferredToolResults` API is purpose-built for the pause-approve-resume pattern. BAML's approach is more explicit but requires you to implement and maintain the HITL logic yourself.

---

## 8. Durable Execution & Observability

Both implementations wrap the agent in a Temporal workflow for durable execution. BAML requires manual activity wrapping; PydanticAI provides `TemporalAgent` that auto-splits model calls and tool calls into activities.

| Aspect | BAML | PydanticAI |
|---|---|---|
| Temporal integration | Manual — each `b.Chat()` and tool call wrapped as `@activity.defn` | `TemporalAgent(agent)` wraps automatically |
| Workflow class | Custom `@workflow.defn` with explicit activity calls | Subclass `PydanticAIWorkflow`; framework handles activities |
| HITL signal/query | Manual `@workflow.signal` / `@workflow.query` | Same — both use Temporal signals (identical pattern) |
| Activity boilerplate | High — one `@activity.defn` per LLM call + per tool | Low — `TemporalAgent` registers activities automatically |
| Observability | BAML built-in tracing (structured logs per LLM call) | Logfire (OpenTelemetry); not wired to dashboard in this demo |

**BAML — `BAML_example/temporal_workflow.py`** (manual activity wrapping)
```python
@activity.defn
async def chat_activity(messages: list[dict], tool_results: list[dict]) -> dict:
    action = baml_client.Chat(messages=messages, tool_results=tool_results)
    return action.model_dump() if hasattr(action, "model_dump") else dict(action)

@activity.defn
async def search_web_activity(query: str) -> str:
    hits = search_web(query)
    return "\n".join(f"{h.title} ({h.url}): {h.snippet}" for h in hits)

@workflow.defn
class ResearchWorkflow:
    @workflow.signal
    def approve_db_query(self, approved: bool) -> None:
        self._approval = approved

    @workflow.run
    async def run(self, question: str) -> dict:
        action = await workflow.execute_activity(chat_activity, ...)
        # ... explicit dispatch and activity calls for each step
```

**PydanticAI — `pydantic_example/temporal_workflow.py`** (framework-managed activities)
```python
@workflow.defn
class ResearchWorkflow(PydanticAIWorkflow):
    @workflow.signal
    def resolve_approval(self, approved: bool) -> None:
        self._approval = approved

    @workflow.run
    async def run(self, question: str) -> dict:
        agent = _get_temporal_agent()   # TemporalAgent(build_agent())
        result = await agent.run(question)
        # ... deferred approval loop same as plain agent
```

```python
# Worker registration: no activity list needed
async with Worker(client, task_queue=TASK_QUEUE, workflows=[ResearchWorkflow]):
    ...
```

**Takeaway:** PydanticAI wins on Temporal integration — `TemporalAgent` eliminates the activity-wrapping boilerplate that BAML requires you to write and maintain. BAML's manual wrapping is more explicit but adds significant setup code. On observability: BAML has built-in structured tracing per LLM call; PydanticAI integrates with Logfire (OpenTelemetry). Neither is connected to a monitoring dashboard in this demo.

---

## When to Pick Which

**Pick BAML when:**
- You need to generate typed LLM clients in multiple languages (TypeScript frontend + Python backend from one `.baml` source).
- Prompt engineering iteration speed matters — the VSCode/Cursor playground with inline tests, rendered prompts, and token counts accelerates prompt development.
- You want the agent loop to be fully explicit and readable in your codebase; no framework magic.
- Streaming partial-object tolerance (SAP) is operationally important for your use case.

**Pick PydanticAI when:**
- Your stack is Python-only and you want idiomatic, minimal boilerplate.
- HITL is a core requirement — `requires_approval=True` and the `DeferredToolRequests` API are purpose-built for this pattern.
- You are running on Temporal — `TemporalAgent` eliminates substantial activity-wrapping code.
- You want Logfire / OpenTelemetry observability as a first-class integration.
- MCP (Model Context Protocol) tool sources are in scope — PydanticAI supports MCP natively; BAML does not.

**It's a wash on:**
- Streaming structured output (both frameworks support it; neither demo exposes it via CLI).
- Pydantic v2 / Rust-based validation performance (both use Rust-backed validators).
- Temporal HITL signal/query pattern (both use identical `@workflow.signal` + `wait_condition`).
- Overall agent output quality — shared tools, shared prompt intent, same underlying model.
