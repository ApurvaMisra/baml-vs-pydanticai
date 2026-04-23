import time
from dataclasses import dataclass
from typing import Callable

from BAML_example.baml_client.sync_client import b as default_client
from shared.tools import query_internal_db, search_web
from shared.trace import banner, separator, trace

MAX_TURNS = 6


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
    banner("BAML agent — run")
    trace("agent", f"question: {user_question!r}")
    trace("agent", f"MAX_TURNS={MAX_TURNS}")

    messages = [{"role": "user", "content": user_question}]
    tool_results: list[dict] = []
    run_start = time.perf_counter()

    for turn in range(1, MAX_TURNS + 1):
        separator(f"turn {turn}")
        trace("model", "calling gpt-5.2 ...")
        action = client.Chat(messages=messages, tool_results=tool_results)
        trace("model", f"chose action: {action.action_type}")

        if action.action_type == "search_web":
            trace("tool", f"search_web(query={action.query!r})")
            t0 = time.perf_counter()
            hits = search_web(action.query)
            dt = time.perf_counter() - t0
            trace("tool", f"  -> {len(hits)} results ({dt:.2f}s)")
            tool_results.append({
                "tool_name": "search_web",
                "input": action.query,
                "output": "\n".join(f"{h.title} ({h.url}): {h.snippet}" for h in hits),
            })

        elif action.action_type == "query_internal_db":
            proposal = f"topic={action.topic!r} — {action.rationale}"
            approved = approver(proposal)
            trace("hitl", f"{'APPROVED' if approved else 'DENIED'}: query_internal_db(topic={action.topic!r})")
            if not approved:
                tool_results.append({
                    "tool_name": "query_internal_db",
                    "input": action.topic,
                    "output": "DENIED by human reviewer",
                })
                continue
            trace("tool", f"query_internal_db(topic={action.topic!r})  [human-approved]")
            t0 = time.perf_counter()
            docs = query_internal_db(topic=action.topic)
            dt = time.perf_counter() - t0
            trace("tool", f"  -> {len(docs)} documents ({dt:.2f}s)")
            tool_results.append({
                "tool_name": "query_internal_db",
                "input": action.topic,
                "output": "\n".join(f"{d.id}: {d.title} — {d.body}" for d in docs),
            })

        elif action.action_type == "think":
            trace("think", action.thought[:120] + ("..." if len(action.thought) > 120 else ""))
            messages.append({"role": "assistant", "content": f"(thinking) {action.thought}"})

        elif action.action_type == "reply_to_user":
            elapsed = time.perf_counter() - run_start
            trace("agent", f"done in {elapsed:.2f}s across {turn} turn(s)")
            trace("agent", f"final: confidence={action.confidence}, {len(action.citations)} citation(s)")
            banner("BAML agent — done")
            return AgentResult(
                answer=action.answer,
                citations=action.citations,
                confidence=action.confidence,
            )

    trace("agent", "hit MAX_TURNS without a final answer")
    banner("BAML agent — done (no answer)")
    return AgentResult(
        answer="(hit max turns without a final answer)",
        citations=[],
        confidence="low",
    )
