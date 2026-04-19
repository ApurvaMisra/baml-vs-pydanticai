# BAML vs PydanticAI — Deep Research Agent

Side-by-side implementations of the same research-assistant agent — one in
[BAML](https://boundaryml.com), one in [PydanticAI](https://ai.pydantic.dev) —
sharing the same tools, data, and contract.

**Demonstrates:**
- Structured output with citations
- Tool calling (web search via SerpAPI, internal DB via SQLite)
- Human-in-the-loop approval for internal DB access
- Durable execution via Temporal (optional)

See [`comparison/COMPARISON.md`](comparison/COMPARISON.md) for the detailed
feature-by-feature comparison, and
[`docs/superpowers/specs/2026-04-18-baml-vs-pydanticai-deep-research-design.md`](docs/superpowers/specs/2026-04-18-baml-vs-pydanticai-deep-research-design.md)
for the design.

## Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) for dependency management
- [Temporal CLI](https://docs.temporal.io/cli) (only for `--temporal` runs)
- OpenAI API key
- SerpAPI key (free tier works)

## Setup

```bash
# 1. Install dependencies
uv venv
uv pip install -e ".[dev]"

# 2. Configure keys
cp .env.example .env
# edit .env — set OPENAI_API_KEY and SERPAPI_API_KEY

# 3. Seed the internal documents database
uv run python -m data.seed_db
# → Seeded research.db with 20 documents.

# 4. Generate the BAML client (must run after any change to baml_src/)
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

# Temporal mode (Temporal dev server must be running)
uv run python -m pydantic_example.run --temporal "What are our Q1 product launch results?"
```

In both cases, when the agent proposes to query the internal database, you will
be prompted to approve. Approve to see internal data in the answer; deny to
observe fallback behavior.

## Running the tests

```bash
# Python tests (both implementations, with mocked LLM)
uv run pytest

# BAML playground tests (runs against live OpenAI)
cd BAML_example && uv run baml-cli test
```

## Repo map

```
shared/               # tool implementations used by both agents
data/                 # SQLite seed script and fixtures
BAML_example/         # BAML implementation
  baml_src/           #   .baml source files (types, clients, agent, tests)
  baml_client/        #   generated Python client (gitignored)
pydantic_example/     # PydanticAI implementation
comparison/           # side-by-side comparison doc
tests/                # Python tests for both
docs/superpowers/     # design spec and implementation plan
```
