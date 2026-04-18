from pydantic_ai import Agent, DeferredToolRequests, DeferredToolResults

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


def build_agent() -> Agent:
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
