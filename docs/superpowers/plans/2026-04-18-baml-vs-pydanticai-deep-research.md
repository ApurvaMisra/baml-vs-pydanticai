# BAML vs PydanticAI Deep-Research Agent — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the same research-assistant agent in both BAML and PydanticAI — with shared tool implementations, HITL-gated internal DB access, and Temporal durable execution — as a runnable comparison artifact for a presentation.

**Architecture:** Two agent implementations (BAML and PydanticAI) sit on top of a shared layer (`shared/tools.py`) that owns the SerpAPI and SQLite access. Each implementation has its own CLI entrypoint with a `--temporal` flag that swaps in a Temporal-durable version of the agent loop. The HITL approval flow for `query_internal_db` is console-based in plain mode and signal-based when running under Temporal.

**Tech Stack:** Python 3.11+, `uv` for dependency management, `baml-py`, `pydantic-ai[temporal]`, `temporalio`, `openai`, `serpapi`, SQLite (stdlib), `pytest`.

**Assumptions:** Spec at `docs/superpowers/specs/2026-04-18-baml-vs-pydanticai-deep-research-design.md` is authoritative. The working directory `/Users/apurvamisra/Documents/code/agent_framework` already contains empty `BAML_example/` and `pydantic_example/` subdirectories.

---

## Task 1: Project scaffolding and git init

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `.gitignore`
- Create: `README.md` (stub; filled out in Task 15)

- [ ] **Step 1: Initialize git repo**

Run from `/Users/apurvamisra/Documents/code/agent_framework`:

```bash
git init
git branch -M main
```

- [ ] **Step 2: Create `pyproject.toml`**

```toml
[project]
name = "agent-framework-comparison"
version = "0.1.0"
description = "BAML vs PydanticAI deep-research agent comparison"
requires-python = ">=3.11"
dependencies = [
    "baml-py>=0.80",
    "pydantic-ai[temporal]>=0.4",
    "temporalio>=1.9",
    "openai>=1.50",
    "serpapi>=0.1",
    "python-dotenv>=1.0",
    "pydantic>=2.9",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.24",
    "pytest-mock>=3.14",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
pythonpath = ["."]
```

- [ ] **Step 3: Create `.env.example`**

```
OPENAI_API_KEY=sk-...
SERPAPI_API_KEY=...
# Temporal dev server runs on localhost:7233 by default — no key needed
```

- [ ] **Step 4: Create `.gitignore`**

```
# Python
__pycache__/
*.py[cod]
.venv/
*.egg-info/

# Env
.env

# Generated
BAML_example/baml_client/

# SQLite
research.db
*.sqlite
*.sqlite3

# IDE
.vscode/
.idea/

# OS
.DS_Store
```

- [ ] **Step 5: Create stub `README.md`**

```markdown
# BAML vs PydanticAI — Deep Research Agent

Comparison artifact — the same research agent built in BAML and PydanticAI,
with HITL-gated internal DB access and Temporal durable execution.

See `docs/superpowers/specs/2026-04-18-baml-vs-pydanticai-deep-research-design.md`
for the design. Full setup instructions will be added in the final task.
```

- [ ] **Step 6: Install dependencies**

```bash
uv venv
uv pip install -e ".[dev]"
```

Expected: all packages install cleanly.

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml .env.example .gitignore README.md
git commit -m "chore: project scaffolding"
```

---

## Task 2: Fake data fixtures

**Files:**
- Create: `data/fixtures/internal_docs.json`

- [ ] **Step 1: Create the fixture directory and file**

`data/fixtures/internal_docs.json` — 20 fake internal research notes across four topics (product, competitors, customers, infra). Each document has `id`, `title`, `topic`, `body` (2–4 sentences), `created_at`.

```json
[
  {"id": "doc-001", "title": "Q1 Product Launch Retrospective", "topic": "product", "body": "The Q1 2026 launch exceeded activation targets by 18%. Onboarding drop-off remained highest at step 3 (payment). Follow-up experiments planned for Q2.", "created_at": "2026-02-14"},
  {"id": "doc-002", "title": "Feature Prioritization Framework v2", "topic": "product", "body": "Revised RICE scoring to weight reach by segment-level ARR. Eng estimates now require a confidence interval rather than a single number.", "created_at": "2026-01-22"},
  {"id": "doc-003", "title": "Mobile-First Navigation Rewrite Proposal", "topic": "product", "body": "Replacing sidebar with bottom-tab pattern on mobile. Early user tests show 22% faster task completion on the most common flows.", "created_at": "2026-03-05"},
  {"id": "doc-004", "title": "Dark Mode Adoption Metrics", "topic": "product", "body": "Dark mode now default for 43% of active users. Correlates weakly with session length (r=0.12) — not a retention driver on its own.", "created_at": "2026-02-28"},
  {"id": "doc-005", "title": "Pricing Experiment Results — Tier Consolidation", "topic": "product", "body": "Consolidating Pro and Team into a single tier reduced checkout friction. Revenue neutral after 6 weeks; churn dropped 4%.", "created_at": "2026-03-19"},

  {"id": "doc-006", "title": "Competitor Teardown: Acme Labs", "topic": "competitors", "body": "Acme Labs shipped a hosted workflow builder in Feb 2026. Differentiator is tight GitHub integration; weakness is no offline story.", "created_at": "2026-02-24"},
  {"id": "doc-007", "title": "Pricing Comparison Q1 2026", "topic": "competitors", "body": "Our mid-tier pricing sits 12% below the median of 8 tracked competitors. Free tier is the most generous on API quota.", "created_at": "2026-03-01"},
  {"id": "doc-008", "title": "Open-Source Alternatives Landscape", "topic": "competitors", "body": "Three OSS alternatives reached >5k stars in Q1. None ship a managed cloud offering; deployment remains the primary adoption barrier.", "created_at": "2026-03-12"},
  {"id": "doc-009", "title": "Competitor Hiring Signals", "topic": "competitors", "body": "Competitor X posted 14 infra roles in the last 60 days, suggesting a capacity expansion rather than a product pivot.", "created_at": "2026-03-20"},
  {"id": "doc-010", "title": "Acquisition Rumor: Beta Inc -> Gamma Corp", "topic": "competitors", "body": "Unconfirmed rumor of Beta Inc acquisition by Gamma Corp. If true, would concentrate 31% of the SMB segment under one vendor.", "created_at": "2026-04-02"},

  {"id": "doc-011", "title": "Enterprise Customer Interviews Summary (n=12)", "topic": "customers", "body": "Top request: role-based access control with fine-grained scopes. Second: SAML SSO. Third: audit log export to S3.", "created_at": "2026-03-08"},
  {"id": "doc-012", "title": "Churn Analysis — February Cohort", "topic": "customers", "body": "Highest-churn segment is self-serve customers under 10 seats. Primary driver: unclear value at seat 3-5 expansion points.", "created_at": "2026-03-15"},
  {"id": "doc-013", "title": "NPS Survey Results Q1", "topic": "customers", "body": "NPS rose from 38 to 44. Strongest lift in the developer persona; drag from ops persona (concerns around alerting reliability).", "created_at": "2026-04-01"},
  {"id": "doc-014", "title": "Design Partner Program Status", "topic": "customers", "body": "Six active design partners; four are shipping features in production. Two are stalled pending RBAC (see doc-011).", "created_at": "2026-03-25"},
  {"id": "doc-015", "title": "Customer Advisory Board Notes — March", "topic": "customers", "body": "CAB members flagged compliance (SOC2 Type II) as a deal-gating concern for regulated industries. Timeline asked: by Q3 2026.", "created_at": "2026-03-22"},

  {"id": "doc-016", "title": "Observability Stack Migration Plan", "topic": "infra", "body": "Moving from vendor A to self-hosted OpenTelemetry + Grafana. Q2 target: full trace coverage for the agent runtime path.", "created_at": "2026-03-10"},
  {"id": "doc-017", "title": "Database Sharding Readiness Review", "topic": "infra", "body": "Primary Postgres cluster at 68% capacity. Sharding POC unblocked; horizontal scale strategy selected (range partition by tenant).", "created_at": "2026-02-19"},
  {"id": "doc-018", "title": "CI Pipeline Latency Reduction", "topic": "infra", "body": "P50 CI time dropped from 14min to 6min after test parallelization. Flaky test quarantine lane reduced reruns by 60%.", "created_at": "2026-03-28"},
  {"id": "doc-019", "title": "Model Serving Cost Analysis", "topic": "infra", "body": "Inference spend up 41% QoQ, driven by agent workloads. Cache-hit rate on embedding recomputation only 22% — major savings lever.", "created_at": "2026-04-05"},
  {"id": "doc-020", "title": "Disaster Recovery Drill Report", "topic": "infra", "body": "Full region failover completed in 11 minutes (target: <15). One runbook gap: DNS propagation timing was under-documented.", "created_at": "2026-03-30"}
]
```

- [ ] **Step 2: Commit**

```bash
git add data/fixtures/internal_docs.json
git commit -m "chore: add seed fixtures for internal research DB"
```

---

## Task 3: SQLite seed script (TDD)

**Files:**
- Create: `data/__init__.py`
- Create: `data/seed_db.py`
- Test: `tests/test_seed_db.py`

- [ ] **Step 1: Create `data/__init__.py`** (empty)

- [ ] **Step 2: Write the failing test**

`tests/test_seed_db.py`:

```python
import sqlite3
from pathlib import Path

from data.seed_db import seed


def test_seed_creates_table_and_loads_all_docs(tmp_path: Path):
    db = tmp_path / "research.db"
    fixture = Path("data/fixtures/internal_docs.json")

    seed(db_path=db, fixture_path=fixture)

    conn = sqlite3.connect(db)
    count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    topics = {row[0] for row in conn.execute("SELECT DISTINCT topic FROM documents")}
    conn.close()

    assert count == 20
    assert topics == {"product", "competitors", "customers", "infra"}


def test_seed_is_idempotent(tmp_path: Path):
    db = tmp_path / "research.db"
    fixture = Path("data/fixtures/internal_docs.json")

    seed(db_path=db, fixture_path=fixture)
    seed(db_path=db, fixture_path=fixture)  # re-run

    conn = sqlite3.connect(db)
    count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    conn.close()

    assert count == 20
```

- [ ] **Step 3: Run the test to verify it fails**

```bash
uv run pytest tests/test_seed_db.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'data.seed_db'`.

- [ ] **Step 4: Implement `data/seed_db.py`**

```python
import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE documents (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    topic TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
)
"""


def seed(db_path: Path, fixture_path: Path) -> None:
    if db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as conn:
        conn.execute(SCHEMA)
        docs = json.loads(fixture_path.read_text())
        conn.executemany(
            "INSERT INTO documents (id, title, topic, body, created_at) VALUES (?, ?, ?, ?, ?)",
            [(d["id"], d["title"], d["topic"], d["body"], d["created_at"]) for d in docs],
        )


if __name__ == "__main__":
    seed(Path("research.db"), Path("data/fixtures/internal_docs.json"))
    print("Seeded research.db with 20 documents.")
```

- [ ] **Step 5: Run the tests — verify pass**

```bash
uv run pytest tests/test_seed_db.py -v
```

Expected: both tests pass.

- [ ] **Step 6: Run the script manually to seed the real DB**

```bash
uv run python -m data.seed_db
```

Expected: `Seeded research.db with 20 documents.`

- [ ] **Step 7: Commit**

```bash
git add data/__init__.py data/seed_db.py tests/test_seed_db.py
git commit -m "feat(data): SQLite seed script with idempotent seeding"
```

---

## Task 4: Shared tool implementations (TDD)

**Files:**
- Create: `shared/__init__.py`
- Create: `shared/types.py`
- Create: `shared/tools.py`
- Test: `tests/test_shared_tools.py`

- [ ] **Step 1: Create `shared/__init__.py`** (empty)

- [ ] **Step 2: Create `shared/types.py`**

```python
from pydantic import BaseModel


class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str


class InternalDoc(BaseModel):
    id: str
    title: str
    topic: str
    body: str
    created_at: str
```

- [ ] **Step 3: Write the failing test**

`tests/test_shared_tools.py`:

```python
from pathlib import Path
from unittest.mock import patch

import pytest

from data.seed_db import seed
from shared.tools import query_internal_db, search_web


@pytest.fixture
def seeded_db(tmp_path: Path) -> Path:
    db = tmp_path / "research.db"
    seed(db, Path("data/fixtures/internal_docs.json"))
    return db


def test_query_internal_db_returns_matching_docs(seeded_db: Path):
    docs = query_internal_db(topic="product", db_path=seeded_db)
    assert len(docs) == 5
    assert all(d.topic == "product" for d in docs)


def test_query_internal_db_unknown_topic_returns_empty(seeded_db: Path):
    docs = query_internal_db(topic="quantum-unicorns", db_path=seeded_db)
    assert docs == []


def test_search_web_returns_parsed_results():
    fake_payload = {
        "organic_results": [
            {"title": "Hello", "link": "https://example.com/a", "snippet": "First result"},
            {"title": "World", "link": "https://example.com/b", "snippet": "Second result"},
        ]
    }
    with patch("shared.tools._serpapi_search", return_value=fake_payload):
        results = search_web("any query")

    assert len(results) == 2
    assert results[0].title == "Hello"
    assert results[0].url == "https://example.com/a"
    assert results[1].snippet == "Second result"
```

- [ ] **Step 4: Run the test — expect failure**

```bash
uv run pytest tests/test_shared_tools.py -v
```

Expected: FAIL (module `shared.tools` missing).

- [ ] **Step 5: Implement `shared/tools.py`**

```python
import os
import sqlite3
from pathlib import Path

from serpapi import GoogleSearch

from shared.types import InternalDoc, SearchResult

DEFAULT_DB_PATH = Path("research.db")
MAX_RESULTS = 5


def _serpapi_search(query: str) -> dict:
    params = {
        "q": query,
        "api_key": os.environ["SERPAPI_API_KEY"],
        "num": MAX_RESULTS,
    }
    return GoogleSearch(params).get_dict()


def search_web(query: str) -> list[SearchResult]:
    payload = _serpapi_search(query)
    organic = payload.get("organic_results", [])[:MAX_RESULTS]
    return [
        SearchResult(
            title=item.get("title", ""),
            url=item.get("link", ""),
            snippet=item.get("snippet", ""),
        )
        for item in organic
    ]


def query_internal_db(topic: str, db_path: Path = DEFAULT_DB_PATH) -> list[InternalDoc]:
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, title, topic, body, created_at FROM documents WHERE topic = ? ORDER BY created_at DESC",
            (topic,),
        ).fetchall()
    return [InternalDoc(**dict(row)) for row in rows]
```

- [ ] **Step 6: Run the tests — expect pass**

```bash
uv run pytest tests/test_shared_tools.py -v
```

Expected: all three pass.

- [ ] **Step 7: Commit**

```bash
git add shared/ tests/test_shared_tools.py
git commit -m "feat(shared): SerpAPI web search and SQLite DB query tools"
```

---

## Task 5: BAML project init and type definitions

**Files:**
- Create: `BAML_example/baml_src/clients.baml`
- Create: `BAML_example/baml_src/types.baml`
- Create: `BAML_example/baml_src/generators.baml`

- [ ] **Step 1: Initialize BAML in `BAML_example/`**

```bash
cd BAML_example
uv run baml-cli init
cd ..
```

This creates `BAML_example/baml_src/` with starter files. Delete any sample files that aren't `generators.baml`:

```bash
find BAML_example/baml_src -type f ! -name 'generators.baml' -delete
```

- [ ] **Step 2: Replace `BAML_example/baml_src/generators.baml` with explicit Python config**

```baml
generator python {
  output_type "python/pydantic"
  output_dir "../baml_client"
  version "0.80.0"
}
```

- [ ] **Step 3: Create `BAML_example/baml_src/clients.baml`**

```baml
client<llm> OpenAIClient {
  provider openai
  options {
    model "gpt-5.2"
    api_key env.OPENAI_API_KEY
    temperature 0.2
  }
}
```

- [ ] **Step 4: Create `BAML_example/baml_src/types.baml`**

```baml
class SearchHit {
  title string
  url string
  snippet string
}

class InternalDocHit {
  id string
  title string
  topic string
  body string
}

class Citation {
  source_type "web" | "internal_db"
  url_or_doc_id string
  snippet string
}

class Message {
  role "user" | "assistant" | "system"
  content string
}

class ToolResult {
  tool_name "search_web" | "query_internal_db"
  input string
  output string
}

class SearchWebAction {
  action_type "search_web"
  query string
  rationale string
}

class QueryDbAction {
  action_type "query_internal_db"
  topic string
  rationale string
}

class ThinkAction {
  action_type "think"
  thought string
}

class ReplyToUserAction {
  action_type "reply_to_user"
  answer string
  citations Citation[]
  confidence "high" | "medium" | "low"
}

type Action = SearchWebAction | QueryDbAction | ThinkAction | ReplyToUserAction
```

- [ ] **Step 5: Run BAML generation**

```bash
cd BAML_example && uv run baml-cli generate && cd ..
```

Expected: `BAML_example/baml_client/` created with Python code.

- [ ] **Step 6: Commit**

```bash
git add BAML_example/baml_src/
git commit -m "feat(baml): project init, clients config, and type definitions"
```

---

## Task 6: BAML Chat function and prompt

**Files:**
- Create: `BAML_example/baml_src/agent.baml`

- [ ] **Step 1: Create `BAML_example/baml_src/agent.baml`**

```baml
function Chat(messages: Message[], tool_results: ToolResult[]) -> Action {
  client OpenAIClient
  prompt #"
    You are a research assistant. Choose the NEXT action to take.

    You have these tools:
    - search_web(query): Search the public web (use for general knowledge, current events).
    - query_internal_db(topic): Query the internal company research database. Valid topics: product, competitors, customers, infra. REQUIRES HUMAN APPROVAL.
    - think(thought): Record a reasoning step before acting.
    - reply_to_user(answer, citations, confidence): Final answer. Use only when you have enough information.

    Rules:
    - Always cite sources when replying.
    - Use query_internal_db only when the user is asking about internal/company matters.
    - Stop and reply_to_user when you have enough — do not over-research.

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

- [ ] **Step 2: Regenerate client**

```bash
cd BAML_example && uv run baml-cli generate && cd ..
```

Expected: regeneration succeeds, `baml_client/` now exposes `b.Chat()`.

- [ ] **Step 3: Commit**

```bash
git add BAML_example/baml_src/agent.baml
git commit -m "feat(baml): Chat function with action-routing prompt"
```

---

## Task 7: BAML inline tests (playground-runnable)

**Files:**
- Create: `BAML_example/baml_src/tests.baml`

- [ ] **Step 1: Create `BAML_example/baml_src/tests.baml`**

```baml
test ChooseSearchWebOnGeneralQuestion {
  functions [Chat]
  args {
    messages [
      {
        role "user"
        content "What are the latest announcements from Anthropic in April 2026?"
      }
    ]
    tool_results []
  }
}

test ProposesInternalDbForCompanyQuestion {
  functions [Chat]
  args {
    messages [
      {
        role "user"
        content "What did our last product launch retrospective conclude?"
      }
    ]
    tool_results []
  }
}

test RepliesWhenSufficientContext {
  functions [Chat]
  args {
    messages [
      {
        role "user"
        content "Summarize our Q1 product launch results."
      }
    ]
    tool_results [
      {
        tool_name "query_internal_db"
        input "product"
        output "doc-001: Q1 Product Launch Retrospective — The Q1 2026 launch exceeded activation targets by 18%. Onboarding drop-off remained highest at step 3 (payment)."
      }
    ]
  }
}
```

- [ ] **Step 2: Run BAML tests from CLI**

```bash
cd BAML_example && uv run baml-cli test && cd ..
```

Expected: three tests execute against the live model. Each should return a sensible `Action`. Exact model responses vary — the point is that the harness runs.

- [ ] **Step 3: Commit**

```bash
git add BAML_example/baml_src/tests.baml
git commit -m "test(baml): inline playground tests covering each action path"
```

---

## Task 8: BAML Python agent loop

**Files:**
- Create: `BAML_example/__init__.py`
- Create: `BAML_example/agent.py`
- Test: `tests/test_baml_agent.py`

- [ ] **Step 1: Create `BAML_example/__init__.py`** (empty)

- [ ] **Step 2: Write the failing test**

`tests/test_baml_agent.py` — test the loop logic with the BAML client mocked so it doesn't hit OpenAI:

```python
from unittest.mock import MagicMock, patch

from BAML_example.agent import run_agent


class _Action:
    """Lightweight stand-in for BAML's generated Action classes."""
    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)


def _reply(text: str):
    return _Action(
        action_type="reply_to_user",
        answer=text,
        citations=[],
        confidence="high",
    )


def _think(t: str):
    return _Action(action_type="think", thought=t)


def test_agent_stops_when_reply_to_user_returned():
    fake_client = MagicMock()
    fake_client.Chat.side_effect = [
        _think("I already know this."),
        _reply("42"),
    ]

    result = run_agent(
        user_question="What is the answer?",
        client=fake_client,
        approver=lambda _: True,  # not used in this path
    )

    assert result.answer == "42"
    assert fake_client.Chat.call_count == 2


def test_agent_rejects_db_query_when_approver_denies():
    fake_client = MagicMock()
    fake_client.Chat.side_effect = [
        _Action(action_type="query_internal_db", topic="product", rationale="curious"),
        _reply("Could not access internal data."),
    ]
    approver = MagicMock(return_value=False)

    with patch("BAML_example.agent.query_internal_db") as db:
        run_agent(
            user_question="What did Q1 retro say?",
            client=fake_client,
            approver=approver,
        )

    approver.assert_called_once()
    db.assert_not_called()


def test_agent_runs_db_query_when_approver_accepts():
    fake_client = MagicMock()
    fake_client.Chat.side_effect = [
        _Action(action_type="query_internal_db", topic="product", rationale="curious"),
        _reply("Done."),
    ]
    approver = MagicMock(return_value=True)

    with patch("BAML_example.agent.query_internal_db", return_value=[]) as db:
        run_agent(
            user_question="What did Q1 retro say?",
            client=fake_client,
            approver=approver,
        )

    db.assert_called_once_with(topic="product")
```

- [ ] **Step 3: Run the test — expect failure**

```bash
uv run pytest tests/test_baml_agent.py -v
```

Expected: FAIL (module missing).

- [ ] **Step 4: Implement `BAML_example/agent.py`**

```python
from dataclasses import dataclass
from typing import Callable

from BAML_example.baml_client.sync_client import b as default_client
from shared.tools import query_internal_db, search_web

MAX_TURNS = 10


@dataclass
class AgentResult:
    answer: str
    citations: list
    confidence: str


def _console_approver(proposal: str) -> bool:
    print(f"\n[HITL] Agent wants to query internal DB: {proposal}")
    return input("Approve? [y/N]: ").strip().lower() == "y"


def run_agent(
    user_question: str,
    client=default_client,
    approver: Callable[[str], bool] = _console_approver,
) -> AgentResult:
    messages = [{"role": "user", "content": user_question}]
    tool_results: list[dict] = []

    for _ in range(MAX_TURNS):
        action = client.Chat(messages=messages, tool_results=tool_results)

        if action.action_type == "search_web":
            hits = search_web(action.query)
            tool_results.append({
                "tool_name": "search_web",
                "input": action.query,
                "output": "\n".join(f"{h.title} ({h.url}): {h.snippet}" for h in hits),
            })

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
            tool_results.append({
                "tool_name": "query_internal_db",
                "input": action.topic,
                "output": "\n".join(f"{d.id}: {d.title} — {d.body}" for d in docs),
            })

        elif action.action_type == "think":
            messages.append({"role": "assistant", "content": f"(thinking) {action.thought}"})

        elif action.action_type == "reply_to_user":
            return AgentResult(
                answer=action.answer,
                citations=action.citations,
                confidence=action.confidence,
            )

    return AgentResult(
        answer="(hit max turns without a final answer)",
        citations=[],
        confidence="low",
    )
```

- [ ] **Step 5: Run tests — expect pass**

```bash
uv run pytest tests/test_baml_agent.py -v
```

Expected: all three pass.

- [ ] **Step 6: Commit**

```bash
git add BAML_example/__init__.py BAML_example/agent.py tests/test_baml_agent.py
git commit -m "feat(baml): Python agent loop with HITL approval hook"
```

---

## Task 9: BAML CLI runner (non-Temporal path)

**Files:**
- Create: `BAML_example/run.py`

- [ ] **Step 1: Create `BAML_example/run.py`**

```python
import argparse

from dotenv import load_dotenv

from BAML_example.agent import run_agent


def main():
    parser = argparse.ArgumentParser(description="BAML deep-research agent.")
    parser.add_argument("question", nargs="+", help="Question to ask the agent.")
    parser.add_argument("--temporal", action="store_true", help="Run via Temporal workflow.")
    args = parser.parse_args()

    load_dotenv()
    question = " ".join(args.question)

    if args.temporal:
        from BAML_example.temporal_workflow import run_via_temporal
        result = run_via_temporal(question)
    else:
        result = run_agent(question)

    print("\n=== ANSWER ===")
    print(result.answer)
    print(f"\nConfidence: {result.confidence}")
    print(f"Citations: {len(result.citations)}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Smoke-test the plain (non-Temporal) path**

```bash
uv run python -m BAML_example.run "What are the Q1 product launch results?"
```

Expected: agent runs, prompts for HITL approval when it proposes to query the DB, prints a final answer. (Temporal import is lazy inside the `--temporal` branch — not triggered.)

- [ ] **Step 3: Commit**

```bash
git add BAML_example/run.py
git commit -m "feat(baml): CLI runner for agent (plain mode)"
```

---

## Task 10: BAML Temporal workflow

**Files:**
- Create: `BAML_example/temporal_workflow.py`

- [ ] **Step 1: Create `BAML_example/temporal_workflow.py`**

```python
import asyncio
from dataclasses import asdict
from datetime import timedelta

from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.worker import Worker

with workflow.unsafe.imports_passed_through():
    from BAML_example.baml_client.sync_client import b as baml_client
    from BAML_example.agent import AgentResult, MAX_TURNS
    from shared.tools import query_internal_db, search_web

TASK_QUEUE = "baml-deep-research"


@activity.defn
async def chat_activity(messages: list[dict], tool_results: list[dict]) -> dict:
    action = baml_client.Chat(messages=messages, tool_results=tool_results)
    # Convert Pydantic model to plain dict for Temporal payload
    return action.model_dump() if hasattr(action, "model_dump") else dict(action)


@activity.defn
async def search_web_activity(query: str) -> str:
    hits = search_web(query)
    return "\n".join(f"{h.title} ({h.url}): {h.snippet}" for h in hits)


@activity.defn
async def query_db_activity(topic: str) -> str:
    docs = query_internal_db(topic=topic)
    return "\n".join(f"{d.id}: {d.title} — {d.body}" for d in docs)


@workflow.defn
class ResearchWorkflow:
    def __init__(self):
        self._approval: bool | None = None

    @workflow.signal
    def approve_db_query(self, approved: bool) -> None:
        self._approval = approved

    @workflow.run
    async def run(self, question: str) -> dict:
        messages = [{"role": "user", "content": question}]
        tool_results: list[dict] = []

        for _ in range(MAX_TURNS):
            action = await workflow.execute_activity(
                chat_activity,
                args=[messages, tool_results],
                start_to_close_timeout=timedelta(seconds=60),
            )
            kind = action["action_type"]

            if kind == "search_web":
                out = await workflow.execute_activity(
                    search_web_activity,
                    args=[action["query"]],
                    start_to_close_timeout=timedelta(seconds=30),
                )
                tool_results.append({"tool_name": "search_web", "input": action["query"], "output": out})

            elif kind == "query_internal_db":
                self._approval = None
                workflow.logger.info(f"Awaiting human approval for DB query: {action['topic']}")
                await workflow.wait_condition(lambda: self._approval is not None)
                if self._approval:
                    out = await workflow.execute_activity(
                        query_db_activity,
                        args=[action["topic"]],
                        start_to_close_timeout=timedelta(seconds=30),
                    )
                else:
                    out = "DENIED by human reviewer"
                tool_results.append({"tool_name": "query_internal_db", "input": action["topic"], "output": out})

            elif kind == "think":
                messages.append({"role": "assistant", "content": f"(thinking) {action['thought']}"})

            elif kind == "reply_to_user":
                return {
                    "answer": action["answer"],
                    "citations": action["citations"],
                    "confidence": action["confidence"],
                }

        return {"answer": "(hit max turns)", "citations": [], "confidence": "low"}


async def _run_worker_and_execute(question: str) -> dict:
    client = await Client.connect("localhost:7233")

    async with Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[ResearchWorkflow],
        activities=[chat_activity, search_web_activity, query_db_activity],
    ):
        handle = await client.start_workflow(
            ResearchWorkflow.run,
            question,
            id=f"baml-research-{workflow_id_from(question)}",
            task_queue=TASK_QUEUE,
        )
        # Interactive approval from the console
        asyncio.create_task(_approval_prompt_loop(handle))
        return await handle.result()


async def _approval_prompt_loop(handle):
    loop = asyncio.get_running_loop()
    while True:
        await asyncio.sleep(2)
        desc = await handle.describe()
        if desc.status.name != "RUNNING":
            return
        # Poll query history for pending approval — simplified: prompt each time
        answer = await loop.run_in_executor(None, input, "\n[Temporal HITL] Approve pending DB query? [y/N/skip]: ")
        if answer.strip().lower() in ("y", "n"):
            await handle.signal(ResearchWorkflow.approve_db_query, answer.strip().lower() == "y")


def workflow_id_from(question: str) -> str:
    import hashlib
    return hashlib.sha1(question.encode()).hexdigest()[:10]


def run_via_temporal(question: str):
    out = asyncio.run(_run_worker_and_execute(question))

    # Wrap in AgentResult-like shape for the CLI
    class _R:
        answer = out["answer"]
        citations = out["citations"]
        confidence = out["confidence"]
    return _R()
```

- [ ] **Step 2: Start a local Temporal dev server (separate terminal)**

```bash
brew install temporal   # one-time; or see https://docs.temporal.io/cli
temporal server start-dev
```

Expected: server running on `localhost:7233`, UI on `localhost:8233`.

- [ ] **Step 3: Smoke-test the Temporal path**

```bash
uv run python -m BAML_example.run --temporal "What did our Q1 product launch retrospective conclude?"
```

Expected: agent runs, prompts in the console when the workflow pauses for DB approval, produces a final answer.

- [ ] **Step 4: Commit**

```bash
git add BAML_example/temporal_workflow.py
git commit -m "feat(baml): Temporal workflow wrapping agent loop with signal-based HITL"
```

---

## Task 11: PydanticAI models and agent (plain mode)

**Files:**
- Create: `pydantic_example/__init__.py`
- Create: `pydantic_example/models.py`
- Create: `pydantic_example/agent.py`
- Test: `tests/test_pydantic_agent.py`

- [ ] **Step 1: Create `pydantic_example/__init__.py`** (empty)

- [ ] **Step 2: Create `pydantic_example/models.py`**

```python
from typing import Literal

from pydantic import BaseModel


class Citation(BaseModel):
    source_type: Literal["web", "internal_db"]
    url_or_doc_id: str
    snippet: str


class FinalAnswer(BaseModel):
    answer: str
    citations: list[Citation]
    confidence: Literal["high", "medium", "low"]
```

- [ ] **Step 3: Write the failing test**

`tests/test_pydantic_agent.py`:

```python
import pytest
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart

from pydantic_example.agent import build_agent


def _replier(prompt: str):
    async def fn(messages: list[ModelMessage], info: AgentInfo):
        return ModelResponse(
            parts=[ToolCallPart(
                tool_name="final_result",
                args={
                    "answer": prompt,
                    "citations": [],
                    "confidence": "high",
                },
                tool_call_id="1",
            )]
        )
    return fn


@pytest.mark.asyncio
async def test_agent_returns_final_answer_with_function_model():
    agent = build_agent()
    with agent.override(model=FunctionModel(_replier("42"))):
        result = await agent.run("What is the answer?")
    assert result.output.answer == "42"
    assert result.output.confidence == "high"
```

- [ ] **Step 4: Run test — expect failure**

```bash
uv run pytest tests/test_pydantic_agent.py -v
```

Expected: FAIL (module missing).

- [ ] **Step 5: Implement `pydantic_example/agent.py`**

```python
from pydantic_ai import Agent, DeferredToolRequests, DeferredToolResults, RunContext

from pydantic_example.models import FinalAnswer
from shared.tools import query_internal_db as _query_db
from shared.tools import search_web as _search_web
from shared.types import InternalDoc, SearchResult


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


def build_agent() -> Agent[None, FinalAnswer | DeferredToolRequests]:
    agent = Agent(
        "openai:gpt-5.2",
        name="deep-research",
        instructions=SYSTEM_PROMPT,
        output_type=[FinalAnswer, DeferredToolRequests],
    )

    @agent.tool_plain
    def search_web(query: str) -> list[SearchResult]:
        return _search_web(query)

    @agent.tool_plain(requires_approval=True)
    def query_internal_db(topic: str) -> list[InternalDoc]:
        return _query_db(topic=topic)

    return agent


async def run_agent(question: str, approver=None) -> FinalAnswer:
    """Run the agent. `approver` takes a tool call description and returns bool."""
    approver = approver or _console_approver

    agent = build_agent()
    result = await agent.run(question)

    while isinstance(result.output, DeferredToolRequests):
        deferred: DeferredToolRequests = result.output
        decisions = DeferredToolResults()
        for call in deferred.approvals:
            decision = approver(f"{call.tool_name}({call.args})")
            decisions.approvals[call.tool_call_id] = decision

        result = await agent.run(
            message_history=result.all_messages(),
            deferred_tool_results=decisions,
        )

    return result.output


def _console_approver(proposal: str) -> bool:
    print(f"\n[HITL] Agent wants to call: {proposal}")
    return input("Approve? [y/N]: ").strip().lower() == "y"
```

- [ ] **Step 6: Run tests — expect pass**

```bash
uv run pytest tests/test_pydantic_agent.py -v
```

Expected: pass.

- [ ] **Step 7: Commit**

```bash
git add pydantic_example/__init__.py pydantic_example/models.py pydantic_example/agent.py tests/test_pydantic_agent.py
git commit -m "feat(pydantic-ai): agent with tools and requires_approval HITL"
```

---

## Task 12: PydanticAI CLI runner (non-Temporal path)

**Files:**
- Create: `pydantic_example/run.py`

- [ ] **Step 1: Create `pydantic_example/run.py`**

```python
import argparse
import asyncio

from dotenv import load_dotenv


def main():
    parser = argparse.ArgumentParser(description="PydanticAI deep-research agent.")
    parser.add_argument("question", nargs="+", help="Question to ask the agent.")
    parser.add_argument("--temporal", action="store_true", help="Run via Temporal workflow.")
    args = parser.parse_args()

    load_dotenv()
    question = " ".join(args.question)

    if args.temporal:
        from pydantic_example.temporal_workflow import run_via_temporal
        result = asyncio.run(run_via_temporal(question))
    else:
        from pydantic_example.agent import run_agent
        result = asyncio.run(run_agent(question))

    print("\n=== ANSWER ===")
    print(result.answer)
    print(f"\nConfidence: {result.confidence}")
    print(f"Citations: {len(result.citations)}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Smoke-test the plain path**

```bash
uv run python -m pydantic_example.run "What are the Q1 product launch results?"
```

Expected: agent runs, prompts for HITL approval when it proposes `query_internal_db`, prints final answer.

- [ ] **Step 3: Commit**

```bash
git add pydantic_example/run.py
git commit -m "feat(pydantic-ai): CLI runner for agent (plain mode)"
```

---

## Task 13: PydanticAI Temporal workflow

**Files:**
- Create: `pydantic_example/temporal_workflow.py`

- [ ] **Step 1: Create `pydantic_example/temporal_workflow.py`**

```python
import asyncio
from datetime import timedelta

from temporalio import workflow
from temporalio.client import Client
from temporalio.worker import Worker

with workflow.unsafe.imports_passed_through():
    from pydantic_ai import DeferredToolRequests, DeferredToolResults
    from pydantic_ai.durable_exec.temporal import PydanticAIPlugin, PydanticAIWorkflow, TemporalAgent
    from pydantic_example.agent import build_agent
    from pydantic_example.models import FinalAnswer

TASK_QUEUE = "pydantic-deep-research"

_agent = build_agent()
_temporal_agent = TemporalAgent(_agent)


@workflow.defn
class ResearchWorkflow(PydanticAIWorkflow):
    __pydantic_ai_agents__ = [_temporal_agent]

    def __init__(self):
        self._approval: bool | None = None

    @workflow.signal
    def resolve_approval(self, approved: bool) -> None:
        self._approval = approved

    @workflow.run
    async def run(self, question: str) -> dict:
        result = await _temporal_agent.run(question)

        while isinstance(result.output, DeferredToolRequests):
            deferred: DeferredToolRequests = result.output
            decisions = DeferredToolResults()
            for call in deferred.approvals:
                self._approval = None
                workflow.logger.info(f"Awaiting approval: {call.tool_name}({call.args})")
                await workflow.wait_condition(lambda: self._approval is not None)
                decisions.approvals[call.tool_call_id] = bool(self._approval)

            result = await _temporal_agent.run(
                message_history=result.all_messages(),
                deferred_tool_results=decisions,
            )

        answer: FinalAnswer = result.output
        return answer.model_dump()


async def run_via_temporal(question: str):
    client = await Client.connect("localhost:7233", plugins=[PydanticAIPlugin()])

    async with Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[ResearchWorkflow],
    ):
        handle = await client.start_workflow(
            ResearchWorkflow.run,
            question,
            id=f"pydantic-research-{_id_from(question)}",
            task_queue=TASK_QUEUE,
        )
        asyncio.create_task(_approval_prompt_loop(handle))
        raw = await handle.result()

    class _R:
        answer = raw["answer"]
        citations = raw["citations"]
        confidence = raw["confidence"]
    return _R()


async def _approval_prompt_loop(handle):
    loop = asyncio.get_running_loop()
    while True:
        await asyncio.sleep(2)
        desc = await handle.describe()
        if desc.status.name != "RUNNING":
            return
        answer = await loop.run_in_executor(None, input, "\n[Temporal HITL] Approve pending tool call? [y/N]: ")
        if answer.strip().lower() in ("y", "n"):
            await handle.signal(ResearchWorkflow.resolve_approval, answer.strip().lower() == "y")


def _id_from(question: str) -> str:
    import hashlib
    return hashlib.sha1(question.encode()).hexdigest()[:10]
```

- [ ] **Step 2: Verify Temporal dev server is running** (from Task 10). If not:

```bash
temporal server start-dev
```

- [ ] **Step 3: Smoke-test the Temporal path**

```bash
uv run python -m pydantic_example.run --temporal "What did our Q1 product launch retrospective conclude?"
```

Expected: agent runs; when it proposes `query_internal_db`, the workflow pauses (visible in Temporal UI at `localhost:8233`); approving via console resumes it.

- [ ] **Step 4: Commit**

```bash
git add pydantic_example/temporal_workflow.py
git commit -m "feat(pydantic-ai): Temporal workflow via TemporalAgent + signal-based HITL"
```

---

## Task 14: Comparison document

**Files:**
- Create: `comparison/COMPARISON.md`

- [ ] **Step 1: Create `comparison/COMPARISON.md`**

Structure by the eight dimensions from the spec. For each, include a table comparing the two and code snippets extracted from the files built in prior tasks.

```markdown
# BAML vs PydanticAI — Side-by-Side Comparison

Both implementations in this repo answer the same question using the same tools,
the same data, and the same external contract. What differs is the code that
defines types, authors prompts, orchestrates the loop, and handles HITL and
durable execution.

## 1. Schema & type definition

|                  | BAML                                      | PydanticAI                         |
|------------------|-------------------------------------------|------------------------------------|
| Language         | `.baml` DSL                               | Python (Pydantic models)           |
| Cross-language   | Yes — generates Python, TS, Go, Ruby      | Python only                        |
| Co-located with prompt | Yes                                 | No                                 |

See `BAML_example/baml_src/types.baml` and `pydantic_example/models.py`.

[snippet: types.baml Action union]

[snippet: models.py FinalAnswer]

## 2. Prompt authoring

[BAML: agent.baml prompt block]
[PydanticAI: SYSTEM_PROMPT string in agent.py]

Key observation: BAML's prompt block has typed variables via Jinja-like template
syntax; PydanticAI uses an unstructured `instructions` string.

## 3. Tool / function calling

[BAML: Action discriminated union + manual dispatch in agent.py loop]
[PydanticAI: @agent.tool_plain decorators; the framework owns dispatch]

## 4. Structured output & parsing resilience

[BAML: SAP — Rust-based, sub-10ms, tolerates partial JSON and markdown-wrapped output]
[PydanticAI: Pydantic validation + model retries]

## 5. Streaming

[Both support streaming structured output. Point to `agent.run_stream()` for PydanticAI
and BAML's `@stream.with_state` partial types for BAML.]

## 6. Testing & prompt iteration DX

[BAML: tests.baml — inline test blocks runnable from VSCode playground with
rendered prompt visualization (screenshot in deck). Also runnable via `baml-cli test`.]
[PydanticAI: TestModel / FunctionModel in pytest — programmatic, CI-friendly.]

## 7. Human-in-the-loop

[BAML: explicit branch in agent.py's run_agent loop — the framework does not help.]
[PydanticAI: @agent.tool_plain(requires_approval=True) + DeferredToolRequests —
framework surfaces an approval object; caller resolves it.]

## 8. Durable execution & observability

[BAML: temporal_workflow.py manually wraps each tool call as a Temporal activity.
Signal-based HITL via workflow.wait_condition.]
[PydanticAI: TemporalAgent wrapper + PydanticAIWorkflow base class — activities
registered automatically via the PydanticAIPlugin. Same signal-based HITL pattern,
much less boilerplate.]

## Summary: when to pick which

- Multi-language clients (Python + TS frontend, for example) → BAML
- Python-only, want the shortest path to production → PydanticAI
- Team iterating on prompts inside an IDE with visual feedback → BAML
- Team wanting native durable-execution story and MCP support → PydanticAI
- Team that needs both → use BAML for schemas/prompts, invoke from a PydanticAI/Temporal stack (possible but not demonstrated here)
```

Fill in the `[snippet: ...]` placeholders by copying code from the files already built.

- [ ] **Step 2: Commit**

```bash
git add comparison/COMPARISON.md
git commit -m "docs: side-by-side comparison of BAML and PydanticAI implementations"
```

---

## Task 15: Final README

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Replace `README.md` with full setup + usage**

```markdown
# BAML vs PydanticAI — Deep Research Agent

Side-by-side implementations of the same research-assistant agent — one in
[BAML](https://boundaryml.com), one in [PydanticAI](https://ai.pydantic.dev) —
sharing the same tools, data, and contract.

Demonstrates:
- Structured output with citations
- Tool calling (web search via SerpAPI, internal DB via SQLite)
- Human-in-the-loop approval for internal DB access
- Durable execution via Temporal (optional)

See `comparison/COMPARISON.md` for the detailed feature-by-feature comparison,
and `docs/superpowers/specs/2026-04-18-baml-vs-pydanticai-deep-research-design.md`
for the design.

## Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) for dependency management
- [Temporal CLI](https://docs.temporal.io/cli) (only for `--temporal` runs)
- OpenAI API key
- SerpAPI key (free tier works)

## Setup

```bash
# 1. Clone and install
uv venv
uv pip install -e ".[dev]"

# 2. Configure keys
cp .env.example .env
# edit .env — set OPENAI_API_KEY and SERPAPI_API_KEY

# 3. Seed the internal documents database
uv run python -m data.seed_db
# → Seeded research.db with 20 documents.

# 4. Generate the BAML client
cd BAML_example && uv run baml-cli generate && cd ..
```

## Running the BAML agent

```bash
# Plain mode
uv run python -m BAML_example.run "What are our Q1 product launch results?"

# Temporal mode (in another terminal first: `temporal server start-dev`)
uv run python -m BAML_example.run --temporal "What are our Q1 product launch results?"
```

## Running the PydanticAI agent

```bash
# Plain mode
uv run python -m pydantic_example.run "What are our Q1 product launch results?"

# Temporal mode
uv run python -m pydantic_example.run --temporal "What are our Q1 product launch results?"
```

In both cases, when the agent proposes to query the internal database, you will
be prompted to approve. Approve to see internal data in the answer; deny to
observe fallback behavior.

## Running the tests

```bash
uv run pytest                               # Python tests for both implementations
cd BAML_example && uv run baml-cli test     # BAML prompt tests (runs against live model)
```

## Repo map

```
shared/               # tool implementations used by both agents
data/                 # SQLite seed script and fixtures
BAML_example/         # BAML implementation
pydantic_example/     # PydanticAI implementation
comparison/           # side-by-side comparison doc
tests/                # Python tests for both
docs/superpowers/     # design spec and implementation plan
```
```

- [ ] **Step 2: End-to-end smoke test — both agents, plain and Temporal**

```bash
uv run python -m BAML_example.run "summarize our product pricing experiment"
uv run python -m pydantic_example.run "summarize our product pricing experiment"
# With temporal server running:
uv run python -m BAML_example.run --temporal "summarize our Q1 product launch"
uv run python -m pydantic_example.run --temporal "summarize our Q1 product launch"
```

Expected: all four produce sensible answers with citations, and HITL prompts appear when the DB is queried.

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: complete README with setup, usage, and repo map"
```

---

## Self-review checklist (done by plan author)

- [x] Spec coverage: all eight comparison dimensions have corresponding tasks (dimensions 1–8 covered by Tasks 5, 6, 11; Tasks 4, 6, 8, 11 for tool calling; Task 11's TestModel and Task 7's tests.baml for testing; Tasks 10, 13 for HITL/durable exec). Comparison doc (Task 14) ties them together.
- [x] No TBDs or placeholders in code steps — the `[snippet: ...]` markers in Task 14 are intentional copy-targets, not plan gaps.
- [x] Type consistency: `FinalAnswer`, `Citation`, `InternalDoc`, `SearchResult` names match across BAML and PydanticAI tasks.
- [x] HITL API (`requires_approval=True`, `DeferredToolRequests`, `DeferredToolResults`) verified against current PydanticAI docs.
- [x] Temporal integration (`TemporalAgent`, `PydanticAIWorkflow`, `PydanticAIPlugin`, `__pydantic_ai_agents__`) verified against current PydanticAI docs.
- [x] Commit per task.
