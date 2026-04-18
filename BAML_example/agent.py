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
